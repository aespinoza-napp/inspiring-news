#!/usr/bin/env python3
"""
The discovery flow (2026-12-10): the news the pipeline proposes, into the
database, through the modules that find it - topic-group rounds, their
ranking and the AI's choice, as /discover uses them. Run by itself, or as the
last step of ./scripts/update_app.sh, after the published flow
(./scripts/update_site.sh):

    ./scripts/update_news.sh                          # the five groups, 2 each
    ./scripts/update_news.sh --groups health culture --per-group 1
    ./scripts/update_news.sh --dry-run                # only say what it would do

1. **Starts what it needs** (Neo4j, inference/ and the backend), as
   update_app does. It stops nothing.
2. **For each topic group, a round** of what its sources published that the
   database does not hold, best first, as /discover lists it; **the AI
   chooses from it**, as it does there (the backend's model: Groq first,
   then the local one).
3. **Up to --per-group of its picks (2, the most the AI proposes from one
   topic group) are downloaded** from the web, enriched
   (topics, names, embeddings) and written to the lake and the knowledge
   graph. Not fact-checked: a person can still send them to a full check
   from the round on /discover.

What the lake or the graph already holds is never fetched or written again,
so a run takes only what is new; nor is an article a person sent to a full
check meanwhile. The app shows none of it while
MAP_SITE_ONLY=true in backend/.env: the news are kept in the database. Each
run is kept in the backend's data/imports/news/.

It exits 0 only when every round was chosen from and every pick brought in.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

# The backend's topic groups (src/config/topics.py TOPIC_GROUPS), held to
# them by backend/tests/test_update_news_script.py.
GROUPS = ("society", "science", "environment", "culture", "health")

# The most the AI proposes from one topic group (the backend's
# ai_selector.AI_PICKS_PER_TOPIC, the author's rule of 10 Nov), held to it
# by backend/tests/test_update_news_script.py.
DEFAULT_PER_GROUP = 2

# How long the backend may not answer before the run is given up on here;
# the backend carries on with it.
UNANSWERED = 10


def options_of(args) -> dict:
    """The request's body, from the command's options."""

    body = {"groups": list(args.groups or GROUPS), "perGroup": args.per_group}

    if args.min_score is not None:
        body["minScore"] = args.min_score

    if args.scorer != "llm":
        body["scorer"] = args.scorer

    return body


def describe(body: dict) -> str:

    groups = body["groups"]

    return (f"the sources of {len(groups)} topic group{'s' if len(groups) != 1 else ''} ({', '.join(groups)}), "
            f"up to {body['perGroup']} of the AI's picks of each")


def bring_in(base: str, body: dict, call, pause, stop) -> bool:
    """
    Starts the run and follows it, a line an article. Whether it was
    complete. `call`, `pause` and `stop` are update_app's (its Stop as `stop`).
    """

    status, answer = call(base, "POST", "/imports/news", body)

    if status in (404, 405):
        raise stop("The backend running was built before this command. Build it again:\n  "
                   "docker compose --env-file backend/.env -f docker/docker-compose.yml up -d --build --no-deps backend")

    if status != 202:
        reason = answer.get("detail") if isinstance(answer, dict) else None
        raise stop(f"The backend did not start the news ({status or 'no answer'}): {reason or 'no reason given'}")

    shown = unanswered = 0
    stage = None

    while True:

        status, state = call(base, "GET", "/imports/news")

        if status != 200 or not isinstance(state, dict):
            unanswered += 1
            if unanswered >= UNANSWERED:
                raise stop("Lost the backend. What was brought in is kept: run this again for the rest.")
            pause(3)
            continue

        unanswered = 0

        if state.get("stage") != stage and state.get("running"):
            stage = state.get("stage")
            print(f"  {stage}", flush=True)

        for line in (state.get("results") or [])[shown:]:
            shown += 1
            if "error" in line:
                end = f"FAILED: {line['error']}"
            elif line["kind"] == "stored":
                end = "already in the database"
            elif line["kind"] == "analysing":
                end = "left to the full check running for it"
            else:
                end = f"{line['seconds']:.0f} s"
            print(f"    {line['group']:<12} {line['title'][:70]:<70}  {end}", flush=True)

        if not state.get("running"):
            break

        pause(2)

    for round_ in state.get("rounds") or []:
        if round_.get("error"):
            print(f"  {round_['group']}: {round_['error']}")
        elif not round_.get("candidates"):
            print(f"  {round_['group']}: nothing new in its sources.")

    if state.get("error"):
        print(f"  The run stopped: {state['error']}. Run it again for the rest.")
        return False

    summary = state.get("summary")

    if not summary:
        print("  The backend restarted. What was brought in is kept: run this again for the rest.")
        return False

    busy = summary.get("beingAnalysed") or 0
    print(f"  {summary['broughtIn']} brought in, {summary['alreadyStored']} already in the database, "
          + (f"{busy} left to a full check running, " if busy else "")
          + f"{summary['failed']} failed; {summary['roundsFailed']} of {len(state.get('rounds') or [])} rounds failed.")

    return not (summary["failed"] or summary["roundsFailed"])


def add_options(parser: argparse.ArgumentParser) -> None:

    parser.add_argument("--groups", nargs="+", choices=GROUPS, metavar="GROUP",
                        help=f"the topic groups to read, one round each (default all: {' '.join(GROUPS)})")
    parser.add_argument("--per-group", type=int, default=DEFAULT_PER_GROUP, choices=range(1, DEFAULT_PER_GROUP + 1), metavar="N",
                        help=f"how many of the AI's picks of each round are brought in, 1-{DEFAULT_PER_GROUP} "
                             f"(default {DEFAULT_PER_GROUP}: it proposes no more from one topic group)")
    parser.add_argument("--min-score", type=float, default=None, metavar="S",
                        help="0-10, the AI's score a pick needs (default the selection's own, 6)")
    parser.add_argument("--scorer", choices=("llm", "laya"), default="llm",
                        help="who chooses: the language model (default) or Laya, in inference/")


def main(argv=None) -> int:

    import update_app

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_options(parser)
    parser.add_argument("--dry-run", action="store_true", help="only say what it would do")
    parser.add_argument("--backend", default=os.environ.get("BACKEND_URL", update_app.LOCAL), help=f"default {update_app.LOCAL}")
    args = parser.parse_args(argv)

    base = args.backend.rstrip("/")
    body = options_of(args)

    try:
        if args.dry_run:
            print(f"Would read {describe(body)}, and bring them into the lake and the graph. Nothing was changed (--dry-run).")
            return 0

        print("1. The services", flush=True)
        update_app.start_services(base)

        print(f"2. The news: {describe(body)}", flush=True)
        done = bring_in(base, body, update_app.call, update_app.pause, update_app.Stop)

    except update_app.Stop as stop:
        print(f"\nStopped: {stop}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped here. The backend carries on with the run; ./scripts/update_news.sh again for the rest.", file=sys.stderr)
        return 130

    print("Done: the news are in the database." if done else "Finished, NOT complete: see above, then run it again.")

    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
