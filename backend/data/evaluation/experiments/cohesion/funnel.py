"""Every article sent from a /discover round to analysis, followed through
every later stage with the app's own trace (src/services/trace.py).

Written 2026-12-07 for the thesis's RQ4: whether the joined pipeline holds
together, found rather than assumed. Read-only. Run it where the app's lake
is, the running stack's container (its lake is a named volume):

    docker exec -e PYTHONPATH=/app docker-backend-1 \
        python data/evaluation/experiments/cohesion/funnel.py

        > backend/data/evaluation/experiments/cohesion/funnel.json

It prints one JSON document: the funnel by edition, then one row per article
sent, in the order the rounds sent them (the container's data/evaluation is
mounted read-only, so the file is written from the host). The lake's own
integrity is the other half: `./scripts/check.sh lake`.
"""

import collections
import json

from src.api.routes import get_datalake_repository, get_reader_index, job_store
from src.config.settings import settings
from src.container import get_draft_store
from src.services.job_journal import JobJournal
from src.services.selection.rounds import selection_rounds
from src.services.trace import trace



def sent_articles(rounds: list[dict]) -> dict[str, dict]:
    """Each URL a round queued, with the round that queued it first."""

    sent: dict[str, dict] = {}

    for round_ in rounds:
        queued = round_.get("queued") or {}

        for job in queued.get("jobs") or []:
            url = job.get("url")

            if url and url not in sent:
                sent[url] = {
                    "round": round_.get("id"),
                    "edition": round_.get("edition") or "positive",
                    "selectedBy": queued.get("selectedBy"),
                    "at": queued.get("at"),
                    "queueError": job.get("error"),
                    "startedAt": round_.get("startedAt"),
                }

    return sent


def follow(url: str, info: dict, lake, reader, drafts) -> dict:
    """One article through every stage the trace knows."""

    found = trace(url, lake=lake, jobs=job_store, rounds=None, drafts=drafts, reader=reader)
    runs = found["runs"]
    last = runs[0] if runs else {}
    outcome = last.get("outcome") or {}
    jobs = found["jobs"]

    return {
        "url": url,
        **info,
        "job": bool(jobs),
        "jobStatus": jobs[0]["status"] if jobs else None,
        "jobError": jobs[0]["error"] if jobs else None,
        "runs": len(runs),
        "reached": last.get("reached"),
        "admitted": outcome.get("validationPassed"),
        "rejection": outcome.get("rejectionReasons"),
        "duplicate": outcome.get("isDuplicate"),
        "verdict": outcome.get("verdict"),
        "publishable": outcome.get("publishable"),
        "claimsChecked": outcome.get("claimsChecked"),
        "citedEvidence": outcome.get("citedEvidence"),
        "llm": (last.get("components") or {}).get("llm_model"),
        "reader": bool(found["reader"] and found["reader"].get("published")),
        "drafts": len(found["drafts"]),
        "draftStatus": [draft["status"] for draft in found["drafts"]],
    }


def funnel(rows: list[dict]) -> dict:
    """How many of an edition's articles reached each stage."""

    count = collections.Counter
    by_edition = {}

    for edition in sorted({row["edition"] for row in rows}):
        mine = [row for row in rows if row["edition"] == edition]
        admitted = [row for row in mine if row["admitted"]]

        by_edition[edition] = {
            "sent": len(mine),
            "job": sum(row["job"] for row in mine),
            "jobDone": sum(row["jobStatus"] == "done" for row in mine),
            "exploitation": sum(row["reached"] == "exploitation" for row in mine),
            "admitted": len(admitted),
            "rejected": dict(count(r for row in mine if row["admitted"] is False for r in row["rejection"] or [])),
            "verdicts": dict(count(row["verdict"] for row in admitted)),
            "publishable": sum(bool(row["publishable"]) for row in mine),
            "reader": sum(row["reader"] for row in mine),
            "drafted": sum(row["drafts"] > 0 for row in mine),
        }

    return by_edition


def main() -> None:
    # A script, not the app: the app attaches these at startup.
    selection_rounds.attach(settings.LAKE_PATH / "stats" / "selection")
    job_store.attach_journal(
        JobJournal(settings.LAKE_PATH / "journal"),
        keep_finished=settings.JOB_STORE_KEEP_FINISHED,
    )

    lake = get_datalake_repository()
    reader = get_reader_index()
    drafts = get_draft_store()
    rounds = selection_rounds.list(100_000)

    rows = [follow(url, info, lake, reader, drafts) for url, info in sent_articles(rounds).items()]

    result = {
        "rounds": len(rounds),
        "roundsThatSent": len({row["round"] for row in rows}),
        "sent": len(rows),
        "funnel": funnel(rows),
        "rows": rows,
    }

    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
