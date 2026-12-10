"""
Does the AI choose like the author once it has seen the author's choices?

Asked by the author on 2026-12-07: test whether the AI would select what
they selected, compare it again after training it on their choices, and
make their judgements a good evaluation set. The rule, written before any
run on the test rounds, and the frozen set are in
data/evaluation/experiments/selection-taught/ (protocol.md, split.json).
It is step 2 to 4 of docs/decisions/selection.md, "Iterating on what
people decide": one change to the AI's choice, taught from rounds already
decided, judged on rounds it never learnt from.

    cd backend
    uv run python -m src.evaluation.selection_taught fetch --backend http://127.0.0.1:8000
    uv run python -m src.evaluation.selection_taught run --system A1
    uv run python -m src.evaluation.selection_taught run --system A2
    INFERENCE_URL=http://<inference>:8001 uv run python -m src.evaluation.selection_taught laya
    uv run python -m src.evaluation.selection_taught report

The systems (protocol.md):

- A0 the ranking's order, as the author saw the list;
- A1 the app's AI selection as it is (`ai_selector.py`, gpt-oss-120b on Groq);
- A2 A1 shown the train rounds' chosen and not-for-us stories, with the
  reasons the author gave (in context: the model's weights do not change);
- A3 Laya `worth_offering`, fine-tuned in October on Claude's labels;
- A4 a logistic regression over A1's score and the ranking's, fitted on train.

Nothing here writes to the lake: the taught runs stay in this folder, so
the app's record of what its own AI chose stays the app's.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import time
from collections import Counter, OrderedDict, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from src.config.editions import group_names_of
from src.config.settings import settings
from src.evaluation.experiments import auc, table
from src.evaluation.stats import bootstrap_mean, mean, paired_bootstrap_mean, rounded
from src.services.llms import LLMClient, groq_key
from src.services.selection.ai_selector import (
    ANSWER_FORMAT,
    DEFAULT_MIN_SCORE,
    AISelector,
    definition,
    prompt,
)
from src.services.selection.reasons import reasons_for, reject_reasons_for
from src.services.selection.selection_service import kappa

logger = logging.getLogger(__name__)

FOLDER = Path("data/evaluation/experiments/selection-taught")

# The protocol's: one model, the app's. A batch answered by another would
# make the comparison a comparison of models.
MODEL = "openai/gpt-oss-120b"

# As the app's route asks (AISelectionRequest's default); the picks are cut
# to five, two per group outside a trending round, by cap_picks either way.
LIMIT = 20

SEED = 0
RESAMPLES = 10_000

SYSTEMS = ("A0", "A1", "A2", "A3", "A4")

NAMES = {
    "A0": "The ranking's order (what the author saw)",
    "A1": "The AI as it is",
    "A2": "The AI shown the author's train choices",
    "A3": "Laya, fine-tuned on Claude's October labels",
    "A4": "A1 and the ranking, weighed on train",
}

# What the AI's prompt reads of a candidate (ai_selector.prompt) and what
# cap_picks reads (its groups). Nothing else is kept: a round's candidate
# also carries the screen's whole reading, which no system here is given.
PROMPT_KEYS = ("url", "title", "summary", "language", "source", "sourceName", "groups", "repost")

EXAMPLES_INTRO = """\
How this publication's editor has chosen before, from lists like the one you are given. Use \
these as examples of their judgement, beside the definition above, and score the new articles \
as this editor would. None of these articles is in the list you are given."""


# ----------------------------------------------------------------------
# The set: every shown candidate of the split's rounds, with its label
# ----------------------------------------------------------------------


def load_split(folder: Path = FOLDER) -> dict:

    return json.loads((folder / "split.json").read_text(encoding="utf-8"))


def split_of(split: dict) -> dict[str, str]:
    """Round id -> the split it is frozen in."""

    return {meta["id"]: name for name, rounds in split["splits"].items() for meta in rounds}


def candidate_rows(round_: dict, split_name: str, labels: dict[tuple[str, str], dict]) -> list[dict]:
    """
    One row per candidate the round showed, in the list's order: what the
    AI is given, the author's label, the ranking's score, and the app's own
    AI score when its AI ran on the round. Every shown candidate must have
    its row in the judgements' dataset: a missing one would silently count
    as not chosen.
    """

    ai = round_.get("aiSelection") or {}
    done = ai.get("status") == "done"
    scored = {item["url"]: item for item in ai.get("scored") or []} if done else {}
    picked = {pick["url"] for pick in ai.get("picks") or []} if done else set()

    rows = []

    for position, candidate in enumerate(round_.get("candidates") or [], start=1):

        url = candidate["url"]
        row = labels.get((round_["id"], url))

        if row is None:
            raise ValueError(f"Round {round_['id']}: {url} was shown but has no row in the judgements' dataset")

        if row.get("position") not in (None, position):
            raise ValueError(f"Round {round_['id']}: {url} is at {position} in the round, {row['position']} in the dataset")

        given = {key: candidate[key] for key in PROMPT_KEYS if candidate.get(key) is not None}

        # The prompt reads a trend's name only.
        if (candidate.get("trend") or {}).get("name"):
            given["trend"] = {"name": candidate["trend"]["name"]}

        app = scored.get(url)

        rows.append({
            "round": round_["id"],
            "split": split_name,
            "startedAt": round_.get("startedAt"),
            "edition": round_.get("edition") or "positive",
            "lens": round_.get("lens"),
            "roundGroups": round_.get("groups") or [],
            "position": position,
            "label": row["label"],
            "reasons": row.get("reasons") or [],
            "rankScore": (row.get("rank") or {}).get("score"),
            "appAi": None if app is None else {
                "score": app.get("score"),
                "picked": url in picked,
                "model": ai.get("model"),
                "startedAt": ai.get("startedAt"),
            },
            "candidate": given,
        })

    return rows


def fetch(backend: str, folder: Path = FOLDER) -> list[dict]:
    """The split's rounds and labels from a running backend, into candidates.jsonl."""

    import requests

    key = settings.STORAGE_API_KEY.get_secret_value() if settings.STORAGE_API_KEY else None
    headers = {"X-API-Key": key} if key else {}
    base = backend.rstrip("/")

    def get(path: str) -> requests.Response:
        response = requests.get(f"{base}{path}", headers=headers, timeout=60)
        response.raise_for_status()
        return response

    dataset = [json.loads(line) for line in get("/ingest/judgements/dataset?format=jsonl").text.splitlines() if line.strip()]
    labels = {(row["roundId"], row["url"]): row for row in dataset}

    split = load_split(folder)
    rows = []

    for name, rounds in split["splits"].items():
        for meta in rounds:
            rows.extend(candidate_rows(get(f"/ingest/rounds/{meta['id']}").json(), name, labels))

    write_jsonl(folder / "candidates.jsonl", rows)

    return rows


def load_rows(folder: Path = FOLDER) -> list[dict]:

    return [json.loads(line) for line in (folder / "candidates.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]


def by_round(rows: Iterable[dict], split_name: str | None = None) -> "OrderedDict[str, list[dict]]":
    """The rows of one split (or all), grouped by round, oldest round first, each in list order."""

    grouped: OrderedDict[str, list[dict]] = OrderedDict()

    for row in sorted(rows, key=lambda row: (row["startedAt"] or "", row["round"], row["position"])):
        if split_name is None or row["split"] == split_name:
            grouped.setdefault(row["round"], []).append(row)

    return grouped


# ----------------------------------------------------------------------
# A2: the author's train choices, in the prompt
# ----------------------------------------------------------------------


def examples_block(rows: list[dict], split: dict) -> str:
    """
    The train rounds' chosen and not-for-us stories, oldest first, with the
    reasons the author gave. Built from split.json's train rounds only:
    a row of any other round is never read, and a row that calls itself
    train while its round is frozen elsewhere is refused.
    """

    frozen = split_of(split)
    train = {round_id for round_id, name in frozen.items() if name == "train"}

    for row in rows:
        if row["split"] == "train" and row["round"] not in train:
            raise ValueError(f"Round {row['round']} is not a train round in split.json")

    picks = {reason.id: reason.label for reason in reasons_for("positive")}
    refusals = {reason.id: reason.label for reason in reject_reasons_for("positive")}
    groups = group_names_of("positive")

    chosen, refused = [], []

    for round_id, candidates in by_round(row for row in rows if row["round"] in train).items():

        first = candidates[0]
        where = "a trending round" if first["lens"] == "trending" else (
            ", ".join(groups.get(group, group) for group in first["roundGroups"]) + " round"
        )

        for row in candidates:

            given = row["candidate"]
            line = f"- [{given.get('language') or '?'}] {given.get('title') or given['url']} ({given.get('sourceName') or given.get('source')}; {where})"

            if row["label"] == "chosen":
                why = [picks.get(code, code) for code in row["reasons"]]
                chosen.append(line + (f" - {', '.join(why)}" if why else ""))
            elif row["label"] == "not_for_us":
                why = [refusals.get(code, code) for code in row["reasons"]]
                refused.append(line + (f" - {', '.join(why)}" if why else ""))

    if not chosen:
        raise ValueError("No train round has a chosen story: nothing to teach from")

    parts = [EXAMPLES_INTRO, "", "Chosen by the editor:", *chosen]

    if refused:
        parts += ["", 'Marked "not for us" by the editor:', *refused]

    return "\n".join(parts)


class TaughtSelector(AISelector):
    """
    The app's AI selection with the author's examples between the
    definition and the answer's format: the same model, the same list, the
    same scoring and picking; only the system prompt is longer.
    """

    def __init__(self, examples: str, llm: LLMClient | None = None):

        super().__init__(llm)
        self.examples = examples

    def _score_batch(self, batch: list[dict], groups: list[str], trending: bool = False, edition: str = "positive") -> dict | None:

        system = definition(edition, trending) + "\n\n" + self.examples + "\n\n" + ANSWER_FORMAT

        return self.llm.complete_json(system, prompt(batch, groups, edition))


def groq_llm() -> LLMClient:
    """
    gpt-oss-120b on Groq and nothing else. The app asks Groq first and
    falls back to the local model; a client given Groq's endpoint is asked
    as given, so a capped day fails here instead of quietly answering with
    another model. The request is the app's: the model's own reasoning
    setting and token room, temperature 0, JSON.
    """

    key = groq_key()

    if not key:
        raise SystemExit("GROQ_API_KEY is not set in backend/.env: the protocol's model is Groq's.")

    return LLMClient(base_url=settings.GROQ_BASE_URL, api_key=key, model=MODEL, timeout=settings.AI_SELECTION_TIMEOUT)


def told(first: dict) -> dict:
    """What the app's route tells the selector about a round (selection_service.run_ai_selection)."""

    extra = {"trending": True} if first["lens"] == "trending" else {}

    if first["edition"] == "devastating":
        extra["edition"] = "devastating"

    return extra


def run_system(
    system: str,
    rows: list[dict],
    split: dict,
    split_name: str = "test",
    folder: Path = FOLDER,
    selector: AISelector | None = None,
    pause: float = 5.0,
) -> list[Path]:
    """
    A1 or A2 on every round of `split_name` that has no run yet. One run
    per round, kept as it came: a round is never asked twice to choose the
    better answer.
    """

    if system not in ("A1", "A2"):
        raise ValueError("run takes A1 or A2; Laya is `laya`")

    out = folder / "runs" / system
    out.mkdir(parents=True, exist_ok=True)

    extra = {}

    if selector is None:
        if system == "A1":
            selector = AISelector(groq_llm())
        else:
            examples = examples_block(rows, split)
            selector = TaughtSelector(examples, groq_llm())

    if isinstance(selector, TaughtSelector):
        (out / "examples.txt").write_text(selector.examples + "\n", encoding="utf-8")
        extra["examplesSha256"] = hashlib.sha256(selector.examples.encode("utf-8")).hexdigest()

    written = []

    for round_id, candidates in by_round(rows, split_name).items():

        path = out / f"{round_id}.json"

        if path.exists():
            continue

        first = candidates[0]
        started = _now()
        selection = selector.select([row["candidate"] for row in candidates], first["roundGroups"], LIMIT, DEFAULT_MIN_SCORE, **told(first))

        if selection.model != MODEL:
            raise SystemExit(f"Round {round_id} was answered by {selection.model}, not {MODEL}: not kept. Run again later.")

        path.write_text(json.dumps({
            "system": system,
            "round": round_id,
            "startedAt": started,
            **extra,
            **selection.to_dict(),
        }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

        written.append(path)
        logger.info("%s %s: %d picks, %d unscored, %.1f s", system, round_id, len(selection.picks),
                    sum(item.score is None for item in selection.scored), selection.elapsed_ms / 1000)

        time.sleep(pause)

    return written


def run_laya(rows: list[dict], split_name: str = "test", folder: Path = FOLDER, selector=None) -> list[Path]:
    """A3: Laya's `worth_offering` on every Positive round of the split. Needs inference/."""

    from src.services.selection.laya_selector import LayaSelector

    selector = selector or LayaSelector()
    out = folder / "runs" / "A3"
    out.mkdir(parents=True, exist_ok=True)
    written = []

    for round_id, candidates in by_round(rows, split_name).items():

        path = out / f"{round_id}.json"

        if path.exists() or candidates[0]["edition"] == "devastating":
            continue

        started = _now()
        selection = selector.select([row["candidate"] for row in candidates], candidates[0]["roundGroups"], LIMIT, DEFAULT_MIN_SCORE)
        path.write_text(json.dumps({"system": "A3", "round": round_id, "startedAt": started, **selection.to_dict()},
                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        written.append(path)

    return written


# ----------------------------------------------------------------------
# A4: A1's score and the ranking's, weighed on train
# ----------------------------------------------------------------------


def fit_logistic(features: list[list[float]], labels: list[int], l2: float = 1.0, iterations: int = 50) -> dict:
    """
    A logistic regression by Newton's method, on standardised features,
    the weights (not the intercept) pulled toward 0 by `l2`. Small on
    purpose: two features and a few hundred rows.
    """

    import numpy as np

    x = np.array(features, dtype=float)
    y = np.array(labels, dtype=float)
    means = x.mean(axis=0)
    spreads = x.std(axis=0)
    spreads[spreads == 0] = 1.0
    z = np.hstack([(x - means) / spreads, np.ones((len(x), 1))])

    weights = np.zeros(z.shape[1])
    penalty = np.eye(z.shape[1]) * l2
    penalty[-1, -1] = 0.0

    for _ in range(iterations):
        p = 1.0 / (1.0 + np.exp(-(z @ weights)))
        gradient = z.T @ (p - y) + penalty @ weights
        hessian = (z.T * (p * (1 - p))) @ z + penalty
        step = np.linalg.solve(hessian, gradient)
        weights = weights - step
        if np.abs(step).max() < 1e-9:
            break

    return {"means": means.tolist(), "spreads": spreads.tolist(), "weights": weights.tolist(), "l2": l2}


def logistic_score(model: dict, features: list[float]) -> float:

    z = [(value - m) / s for value, m, s in zip(features, model["means"], model["spreads"])] + [1.0]

    return sum(w * v for w, v in zip(model["weights"], z))


def a4_features(ai_score: float | None, rank_score: float | None) -> list[float]:
    """An unscored candidate counts as 0 of 10, as it is never picked."""

    return [(ai_score or 0.0) / 10.0, rank_score or 0.0]


# ----------------------------------------------------------------------
# Measures
# ----------------------------------------------------------------------


def ranked(candidates: list[dict], scores: dict[str, float | None]) -> list[dict]:
    """Best first; an unscored candidate last; ties in the list's order."""

    def key(row):
        score = scores.get(row["candidate"]["url"])
        return (-(score if score is not None else -math.inf), row["position"])

    return sorted(candidates, key=key)


def round_measures(candidates: list[dict], scores: dict[str, float | None], picks: set[str] | None) -> dict:
    """
    One round, one system: the AUC of its score for the author's picks
    against the rest, R-precision, and - when the system picks - precision,
    recall, kappa and how many of its picks the author marked not for us.
    """

    chosen = {row["candidate"]["url"] for row in candidates if row["label"] == "chosen"}
    refused = {row["candidate"]["url"] for row in candidates if row["label"] == "not_for_us"}
    urls = [row["candidate"]["url"] for row in candidates]

    def value(url):
        score = scores.get(url)
        return -1.0 if score is None else score

    measures = {
        "chosen": len(chosen),
        "auc": rounded(auc([value(u) for u in urls if u in chosen], [value(u) for u in urls if u not in chosen])),
        "rPrecision": None,
    }

    if chosen:
        best = ranked(candidates, scores)[: len(chosen)]
        measures["rPrecision"] = rounded(sum(row["candidate"]["url"] in chosen for row in best) / len(chosen))

    if picks is not None:
        both = picks & chosen
        measures.update(
            picks=len(picks),
            both=len(both),
            precision=rounded(len(both) / len(picks)) if picks else None,
            recall=rounded(len(both) / len(chosen)) if chosen else None,
            kappa=kappa(urls, chosen, picks),
            notForUsPicked=len(picks & refused),
        )

    return measures


def ci(values: list[float]) -> dict:

    values = [value for value in values if value is not None]
    bounds = bootstrap_mean(values, seed=SEED, resamples=RESAMPLES)

    return {"mean": rounded(mean(values)), "low": rounded(bounds["low"]), "high": rounded(bounds["high"]), "n": len(values)}


def load_runs(system: str, folder: Path = FOLDER) -> dict[str, dict]:

    out = folder / "runs" / system

    if not out.exists():
        return {}

    return {path.stem: json.loads(path.read_text(encoding="utf-8")) for path in sorted(out.glob("*.json"))}


def system_scores(system: str, candidates: list[dict], runs: dict[str, dict[str, dict]], a4: dict | None) -> tuple[dict, set | None] | None:
    """(url -> score, the system's picks or None) for one round, or None when it has no run there."""

    round_id = candidates[0]["round"]

    if system == "A0":
        return {row["candidate"]["url"]: -float(row["position"]) for row in candidates}, None

    if system == "A4":
        a1 = runs["A1"].get(round_id)
        if a1 is None or a4 is None:
            return None
        given = {item["url"]: item["score"] for item in a1["scored"]}
        return {
            row["candidate"]["url"]: logistic_score(a4, a4_features(given.get(row["candidate"]["url"]), row["rankScore"]))
            for row in candidates
        }, None

    run = runs[system].get(round_id)

    if run is None:
        return None

    return {item["url"]: item["score"] for item in run["scored"]}, {pick["url"] for pick in run["picks"]}


def fit_a4(rows: list[dict]) -> dict | None:
    """A4 on the train rounds: the app's AI score there (its 2 Dec run) and the ranking's."""

    train = [row for row in rows if row["split"] == "train" and row["appAi"] is not None]

    if not train or not any(row["label"] == "chosen" for row in train):
        return None

    model = fit_logistic(
        [a4_features(row["appAi"]["score"], row["rankScore"]) for row in train],
        [int(row["label"] == "chosen") for row in train],
    )
    model["rows"] = len(train)

    return model


def noise(rows: list[dict], a1: dict[str, dict]) -> list[dict]:
    """
    The app's own AI run on a test round (2 Dec, or the route on 7 Dec)
    against A1's run of 7 Dec on the same round: how far one run of the same
    model and prompt moves from the next.
    """

    out = []

    for round_id, candidates in by_round(rows, "test").items():

        run = a1.get(round_id)
        app = {row["candidate"]["url"]: row["appAi"] for row in candidates if row["appAi"] is not None}

        if run is None or not app:
            continue

        mine = {item["url"]: item["score"] for item in run["scored"]}
        both = [url for url in app if app[url]["score"] is not None and mine.get(url) is not None]
        app_picks = {url for url, ai in app.items() if ai["picked"]}
        my_picks = {pick["url"] for pick in run["picks"]}
        first = next(iter(app.values()))

        app_measures = round_measures(candidates, {url: ai["score"] for url, ai in app.items()}, app_picks)
        my_measures = round_measures(candidates, mine, my_picks)

        out.append({
            "round": round_id,
            "appRunAt": first["startedAt"],
            "scored": len(both),
            "meanAbsoluteChange": rounded(mean([abs(app[url]["score"] - mine[url]) for url in both])),
            "sameScore": sum(app[url]["score"] == mine[url] for url in both),
            "picksChanged": len(app_picks ^ my_picks),
            "picks": [len(app_picks), len(my_picks)],
            "aucApp": app_measures["auc"],
            "aucA1": my_measures["auc"],
        })

    return out


def build_report(rows: list[dict], folder: Path = FOLDER) -> dict:

    runs = {system: load_runs(system, folder) for system in ("A1", "A2", "A3")}
    a4 = fit_a4(rows)
    test = by_round(rows, "test")

    per_round = []

    for round_id, candidates in test.items():

        entry = {
            "round": round_id,
            "startedAt": candidates[0]["startedAt"],
            "where": candidates[0]["lens"] or ",".join(candidates[0]["roundGroups"]),
            "shown": len(candidates),
            "chosen": sum(row["label"] == "chosen" for row in candidates),
            "notForUs": sum(row["label"] == "not_for_us" for row in candidates),
            "systems": {},
        }

        for system in SYSTEMS:
            got = system_scores(system, candidates, runs, a4)
            if got is not None:
                entry["systems"][system] = round_measures(candidates, *got)

        per_round.append(entry)

    def column(system: str, measure: str, with_picks_only: bool = False) -> list[float]:
        return [
            entry["systems"][system][measure]
            for entry in per_round
            if system in entry["systems"] and entry["systems"][system].get(measure) is not None
            and (not with_picks_only or entry["chosen"])
        ]

    systems = {}

    for system in SYSTEMS:

        if not any(system in entry["systems"] for entry in per_round):
            continue

        summary = {
            "name": NAMES[system],
            "rounds": sum(system in entry["systems"] for entry in per_round),
            "auc": ci(column(system, "auc")),
            "rPrecision": ci(column(system, "rPrecision")),
        }

        if system in ("A1", "A2", "A3"):
            picks = sum(entry["systems"][system]["picks"] for entry in per_round if system in entry["systems"])
            summary.update(
                precision=ci(column(system, "precision")),
                recall=ci(column(system, "recall")),
                kappa=ci(column(system, "kappa")),
                picks=picks,
                both=sum(entry["systems"][system]["both"] for entry in per_round if system in entry["systems"]),
                notForUsPicked=sum(entry["systems"][system]["notForUsPicked"] for entry in per_round if system in entry["systems"]),
            )

        systems[system] = summary

    # The primary measure: A2 - A1, paired by round.
    paired = [
        (entry["systems"]["A1"]["auc"], entry["systems"]["A2"]["auc"])
        for entry in per_round
        if "A1" in entry["systems"] and "A2" in entry["systems"]
        and entry["systems"]["A1"]["auc"] is not None and entry["systems"]["A2"]["auc"] is not None
    ]

    primary = None

    if paired:
        difference = paired_bootstrap_mean([a for a, _ in paired], [b for _, b in paired], seed=SEED, resamples=RESAMPLES)
        low, high = difference["low"], difference["high"]
        primary = {
            "rounds": len(paired),
            "a1": rounded(mean([a for a, _ in paired])),
            "a2": rounded(mean([b for _, b in paired])),
            "difference": rounded(difference["difference"]),
            "low": rounded(low),
            "high": rounded(high),
            "verdict": "A2 chooses more like the author" if low > 0 else
                       "A2 chooses less like the author" if high < 0 else
                       "no difference shown on this set",
        }

    others = {}

    for other in ("A0", "A3", "A4"):
        pairs = [
            (entry["systems"]["A1"]["auc"], entry["systems"][other]["auc"])
            for entry in per_round
            if "A1" in entry["systems"] and other in entry["systems"]
            and entry["systems"]["A1"]["auc"] is not None and entry["systems"][other]["auc"] is not None
        ]
        if pairs:
            d = paired_bootstrap_mean([a for a, _ in pairs], [b for _, b in pairs], seed=SEED, resamples=RESAMPLES)
            others[other] = {"rounds": len(pairs), "difference": rounded(d["difference"]), "low": rounded(d["low"]), "high": rounded(d["high"])}

    # The train rounds, as seen before the protocol was written.
    train = []

    for round_id, candidates in by_round(rows, "train").items():
        app = {row["candidate"]["url"]: (row["appAi"] or {}).get("score") for row in candidates}
        train.append({
            "A0": round_measures(candidates, {row["candidate"]["url"]: -float(row["position"]) for row in candidates}, None)["auc"],
            "A1": round_measures(candidates, app, None)["auc"],
        })

    devastating = []

    for round_id, candidates in by_round(rows, "devastating").items():
        app = {row["candidate"]["url"]: row["appAi"] for row in candidates if row["appAi"] is not None}
        if not app:
            continue
        measures = round_measures(candidates, {u: a["score"] for u, a in app.items()}, {u for u, a in app.items() if a["picked"]})
        devastating.append({"round": round_id, "where": ",".join(candidates[0]["roundGroups"]), "shown": len(candidates), **measures})

    a2 = runs["A2"]

    return {
        "at": _now(),
        "protocol": "protocol.md",
        "model": MODEL,
        "examplesSha256": next((run.get("examplesSha256") for run in a2.values() if run.get("examplesSha256")), None),
        "primary": primary,
        "againstA1": others,
        "systems": systems,
        "a4": a4,
        "noise": noise(rows, runs["A1"]),
        "train": {"rounds": len(train), "A0": ci([t["A0"] for t in train]), "A1": ci([t["A1"] for t in train])},
        "devastating": devastating,
        "perRound": per_round,
        "set": {
            name: {
                "rounds": len(by_round(rows, name)),
                "shown": sum(1 for row in rows if row["split"] == name),
                "chosen": sum(1 for row in rows if row["split"] == name and row["label"] == "chosen"),
                "notForUs": sum(1 for row in rows if row["split"] == name and row["label"] == "not_for_us"),
            }
            for name in ("train", "test", "devastating")
        },
    }


def report_text(result: dict) -> str:

    def c(value: dict | None) -> str:
        if not value or value.get("mean") is None:
            return "–"
        return f"{value['mean']:.2f} [{value['low']:.2f}, {value['high']:.2f}]"

    lines = [
        "# The AI against the author, before and after it saw the author's choices",
        "",
        f"Run {result['at']}, by the rule in `protocol.md` (written first). Model: `{result['model']}` on Groq.",
        "",
        "## The set",
        "",
        table(
            ["Split", "Rounds", "Candidates", "Chosen", "Not for us"],
            [[name, s["rounds"], s["shown"], s["chosen"], s["notForUs"]] for name, s in result["set"].items()],
        ),
        "",
    ]

    primary = result["primary"]

    lines += ["## The primary measure", ""]

    if primary:
        lines += [
            f"Mean per-round AUC over {primary['rounds']} test rounds with a pick: A1 {primary['a1']:.3f}, "
            f"A2 {primary['a2']:.3f}; **A2 - A1 = {primary['difference']:+.3f} [{primary['low']:+.3f}, {primary['high']:+.3f}]**: "
            f"{primary['verdict']}.",
            "",
        ]
    else:
        lines += ["Not computed: A1 and A2 have no test round in common yet.", ""]

    lines += [
        "## Every system on the test rounds",
        "",
        "AUC: of the system's score, the author's picks against the rest of the round (0.5 a coin). "
        "R-precision: of its best k, k the author's picks, the share they chose. Picks: the app's rule "
        "(6 of 10 or more, at most 2 per group, 5 in a trending round). Means over rounds, 95% bootstrap intervals.",
        "",
        table(
            ["", "System", "Rounds", "AUC", "R-precision", "Precision", "Recall", "Kappa", "Picks", "Of them yours", "Of them not for us"],
            [
                [system, s["name"], s["rounds"], c(s["auc"]), c(s["rPrecision"]), c(s.get("precision")), c(s.get("recall")),
                 c(s.get("kappa")), s.get("picks", "–"), s.get("both", "–"), s.get("notForUsPicked", "–")]
                for system, s in result["systems"].items()
            ],
        ),
        "",
    ]

    if result["againstA1"]:
        lines += [
            "Each against A1, paired by round (mean per-round AUC):",
            "",
            table(["System", "Rounds", "Minus A1 [95%]"],
                  [[s, d["rounds"], f"{d['difference']:+.3f} [{d['low']:+.3f}, {d['high']:+.3f}]"] for s, d in result["againstA1"].items()]),
            "",
        ]

    if result["a4"]:
        a4 = result["a4"]
        lines += [
            f"A4's weights, fitted on {a4['rows']} train candidates (standardised): the AI's score {a4['weights'][0]:+.2f}, "
            f"the ranking's {a4['weights'][1]:+.2f}.",
            "",
        ]

    if result["noise"]:
        lines += [
            "## One run against the next",
            "",
            "The app's own AI on a test round (on 2 Dec, or through its route on 7 Dec) against A1 run again on 7 Dec: "
            "the same model and prompt.",
            "",
            table(
                ["Round", "App's run", "Same score", "Mean change", "Picks changed", "AUC app / A1"],
                [[n["round"], (n["appRunAt"] or "")[:16], f"{n['sameScore']} of {n['scored']}", n["meanAbsoluteChange"],
                  n["picksChanged"], f"{n['aucApp']} / {n['aucA1']}"] for n in result["noise"]],
            ),
            "",
        ]

    lines += [
        "## The train rounds (seen before the protocol)",
        "",
        f"{result['train']['rounds']} rounds: A0 {c(result['train']['A0'])}, A1 (2 Dec run) {c(result['train']['A1'])}.",
        "",
    ]

    if result["devastating"]:
        lines += [
            "## The Devastating rounds (the app's AI as it is)",
            "",
            table(
                ["Round", "Group", "Shown", "Chosen", "AI picks", "Both", "AUC", "Kappa"],
                [[d["round"], d["where"], d["shown"], d["chosen"], d["picks"], d["both"], d["auc"], d["kappa"]] for d in result["devastating"]],
            ),
            "",
        ]

    lines += [
        "## Per round",
        "",
        table(
            ["Round", "Day", "Where", "Shown", "Chosen", "Not for us", *[f"AUC {s}" for s in SYSTEMS], "A1 picks / yours", "A2 picks / yours"],
            [
                [e["round"], (e["startedAt"] or "")[:10], e["where"], e["shown"], e["chosen"], e["notForUs"],
                 *[(e["systems"].get(s) or {}).get("auc", "–") for s in SYSTEMS],
                 *[f"{e['systems'][s]['picks']} / {e['systems'][s]['both']}" if s in e["systems"] else "–" for s in ("A1", "A2")]]
                for e in result["perRound"]
            ],
        ),
        "",
    ]

    return "\n".join(lines)


# ----------------------------------------------------------------------


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _now() -> str:

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main(argv: list[str] | None = None) -> None:

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    fetch_parser = sub.add_parser("fetch", help="the split's rounds and labels from a running backend")
    fetch_parser.add_argument("--backend", default="http://127.0.0.1:8000")

    run_parser = sub.add_parser("run", help="A1 or A2 on the test rounds (Groq)")
    run_parser.add_argument("--system", choices=("A1", "A2"), required=True)
    run_parser.add_argument("--split", default="test", choices=("test", "later"))
    run_parser.add_argument("--pause", type=float, default=5.0)

    laya_parser = sub.add_parser("laya", help="A3 on the test rounds (needs inference/)")
    laya_parser.add_argument("--split", default="test", choices=("test", "later"))

    sub.add_parser("report", help="every measure, into result.json and report.md")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    if args.command == "fetch":
        rows = fetch(args.backend)
        print(f"{len(rows)} candidates in {len(by_round(rows))} rounds -> {FOLDER / 'candidates.jsonl'}")
        print(Counter((row["split"], row["label"]) for row in rows))
        return

    rows = load_rows()

    if args.command == "run":
        written = run_system(args.system, rows, load_split(), args.split, pause=args.pause)
        print(f"{args.system}: {len(written)} rounds run")
    elif args.command == "laya":
        written = run_laya(rows, args.split)
        print(f"A3: {len(written)} rounds run")
    else:
        result = build_report(rows)
        (FOLDER / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        (FOLDER / "report.md").write_text(report_text(result), encoding="utf-8")
        print(report_text(result))


if __name__ == "__main__":
    main()
