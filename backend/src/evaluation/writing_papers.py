"""
The writing evaluation, by the papers (2026-12-07): how faithful a draft the
writing flow writes is to its own sources, measured as FActScore (Min et al.,
EMNLP 2023) and ALCE (Gao et al., EMNLP 2023) measure generated text, with
MiniCheck (Tang et al., EMNLP 2024) as the judge.

The protocol, written before the first draft of the sample, is
`data/evaluation/experiments/writing/protocol.md`; read it before changing
anything here. Four steps, each its own command, run from `backend/`:

    uv run python -m src.evaluation.writing_papers drafts     # the app writes them
    uv run python -m src.evaluation.writing_papers score      # FActScore, ALCE
    uv run python -m src.evaluation.writing_papers handcheck  # 20 sentences, blind
    uv run python -m src.evaluation.writing_papers agreement  # the author vs MiniCheck

`drafts` asks the running backend (`--api`, the Docker one by default) to
write, as the app writes: `POST /drafts`, Groq first. It never takes a draft
another model wrote: the local fallback (when Groq's free plan is spent) is
another writer, so the step stops and says so, and a later run resumes where
it stopped. `score` reads the drafts back through the same API and asks
`inference/` (`INFERENCE_URL`) for every score.

What the sentences are, and how a citation is read, is the app's own code
(`draft_fact_check.cited_sentences`, `draft_checks.uncited_sentences`,
`ClaimExtractor`): the evaluation and the app's check cannot disagree on what
a sentence is.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
import time
from pathlib import Path

import httpx

from src.evaluation.stats import bootstrap_mean, rounded
from src.processors.nlp.claims import ClaimExtractor
from src.processors.nlp.language import LanguageDetector
from src.services.inference_client import InferenceClient
from src.services.writer.draft_checks import LENTICULAR, uncited_sentences
from src.services.writer.draft_fact_check import cited_sentences

ROOT = Path(__file__).resolve().parents[2] / "data" / "evaluation" / "experiments" / "writing"

WRITER = "openai/gpt-oss-120b"
SAMPLE = 20
THRESHOLD = 0.5            # MiniCheck's authors', untuned here
RESAMPLES = 10_000
SEED = 0
PAIRS_PER_REQUEST = 2      # as the app's draft check sends them (draft_fact_check.py)
HAND_SENTENCES = 20
TOP_SOURCES = 3          # passages per fact, as FActScore retrieves them
HAND_PER_DRAFT = 2


# ----------------------------------------------------------------------
# The sample and the drafts
# ----------------------------------------------------------------------


def reader_articles(api: str) -> list[dict]:
    """Every article the reader publishes (Positive edition), all pages."""

    items: list[dict] = []
    offset = 0

    while True:
        page = httpx.get(f"{api}/reader/articles", params={"limit": 50, "offset": offset}, timeout=30).json()
        items.extend(page["items"])
        offset += len(page["items"])
        if not page["items"] or offset >= page["total"]:
            return items


def sample(articles: list[dict], size: int = SAMPLE) -> list[dict]:
    """The first `size` by the SHA-256 of the reader id, with a claim checked."""

    def checked(article: dict) -> int:
        verdict = article.get("verdict") or {}
        return int(verdict.get("claimsChecked") or 0) if isinstance(verdict, dict) else 0

    ordered = sorted(articles, key=lambda a: hashlib.sha256(a["id"].encode()).hexdigest())

    return [a for a in ordered if checked(a) > 0][:size]


def write_drafts(api: str, key: str | None, poll: float = 10.0, limit_minutes: float = 20.0) -> dict:

    ROOT.mkdir(parents=True, exist_ok=True)
    record_path = ROOT / "drafts.json"
    record = json.loads(record_path.read_text()) if record_path.exists() else {"writer": WRITER, "drafts": []}
    done = {d["articleId"] for d in record["drafts"] if d.get("status") in ("written", "failed")}

    headers = {"X-API-Key": key} if key else {}
    chosen = sample(reader_articles(api))
    record["sample"] = [{"articleId": a["id"], "language": a.get("language"), "verdict": (a.get("verdict") or {}).get("overall")} for a in chosen]

    def save() -> None:
        record_path.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")

    save()

    for article in chosen:

        if article["id"] in done:
            continue

        language = article.get("language") if article.get("language") in ("en", "es") else "es"
        started = time.time()
        answer = httpx.post(f"{api}/drafts", json={"articleId": article["id"], "language": language},
                            headers=headers, timeout=60)
        answer.raise_for_status()
        draft_id = answer.json()["id"]
        print(f"{article['id']}: draft {draft_id} ({language})", flush=True)

        while True:
            time.sleep(poll)
            draft = httpx.get(f"{api}/drafts/{draft_id}", headers=headers, timeout=60).json()
            if not draft.get("busy"):
                break
            if time.time() - started > limit_minutes * 60:
                break

        entry = {"articleId": article["id"], "draftId": draft_id, "language": language,
                 "model": draft.get("model"), "error": draft.get("error"),
                 "seconds": round(time.time() - started, 1)}

        if draft.get("busy"):
            entry["status"] = "failed"
            entry["error"] = f"still {draft['busy']} after {limit_minutes} minutes"
        elif "rate limit" in (draft.get("error") or ""):
            # Groq's free plan was spent and the fallback could not answer
            # (7 Dec, the fourth draft: "retry after 1499 s"). Not the
            # writer's failure: recorded, not counted, retried by the next
            # run; and this one stops, since every later draft would meet
            # the same cap.
            entry["status"] = "capped"
            record["drafts"].append(entry)
            save()
            print(f"  capped: {entry['error'][:200]}. Stopped.", flush=True)
            return record
        elif draft.get("error") or not (draft.get("content") or {}).get("body"):
            entry["status"] = "failed"
        elif draft.get("model") != WRITER:
            # The local fallback wrote it: another writer. Not counted, and
            # the run stops rather than fill the sample with another model.
            entry["status"] = "other-writer"
            record["drafts"].append(entry)
            save()
            print(f"  written by {draft.get('model')}, not {WRITER}: Groq is capped or refused. Stopped.", flush=True)
            return record
        else:
            entry["status"] = "written"

        record["drafts"].append(entry)
        save()
        print(f"  {entry['status']} by {entry['model']} in {entry['seconds']} s", flush=True)

    return record


# ----------------------------------------------------------------------
# Scoring
# ----------------------------------------------------------------------


def first_text(draft: dict) -> str:
    """The draft's text as the model wrote it, before any review or edit."""

    for revision in draft.get("revisions") or []:
        if revision.get("reason") == "generated":
            body = (revision.get("content") or {}).get("body")
            if body:
                return body

    return (draft.get("content") or {}).get("body") or ""


class Judge:
    """
    MiniCheck through inference/, two pairs a request, each pair once.

    Every score is appended to scores.jsonl as it comes back, keyed by the
    pair's hash, and read again on the next start: on a loaded processor a
    request can outlast INFERENCE_TIMEOUT (it did, on the first dry run,
    2026-12-07), and a rerun should not ask MiniCheck again for what it has
    already answered. Run with INFERENCE_TIMEOUT=300 beside other work.
    """

    def __init__(self, client: InferenceClient | None = None, store: Path | None = None):
        self.client = client or InferenceClient()
        self.store = store
        self.cache: dict[tuple[str, str], float] = {}
        self.saved: dict[str, float] = {}
        self.model: str | None = None

        if store is not None and store.exists():
            for line in store.read_text().splitlines():
                if line.strip():
                    row = json.loads(line)
                    self.saved[row["pair"]] = row["support"]
                    self.model = row.get("model") or self.model

    @staticmethod
    def _key(pair: tuple[str, str]) -> str:
        return hashlib.sha256(json.dumps(pair, ensure_ascii=False).encode()).hexdigest()

    def scores(self, pairs: list[tuple[str, str]], fallback: str) -> list[float]:

        for pair in dict.fromkeys(pairs):
            if pair not in self.cache and self._key(pair) in self.saved:
                self.cache[pair] = self.saved[self._key(pair)]

        missing = [p for p in dict.fromkeys(pairs) if p not in self.cache]

        for start in range(0, len(missing), PAIRS_PER_REQUEST):
            asked = missing[start:start + PAIRS_PER_REQUEST]
            languages = [(LanguageDetector.detect(doc, fallback=fallback), LanguageDetector.detect(claim, fallback=fallback))
                         for doc, claim in asked]
            answer = self.client.grounding(asked, languages=languages, translate=True)
            answered = answer.get("scores") or []
            if len(answered) != len(asked):
                raise RuntimeError(f"{len(answered)} score(s) for {len(asked)} pairs")
            self.model = answer.get("model") or self.model
            for pair, score in zip(asked, answered):
                self.cache[pair] = float(score.get("support") or 0.0)

            if self.store is not None:
                with self.store.open("a") as out:
                    for pair in asked:
                        out.write(json.dumps({"pair": self._key(pair), "support": self.cache[pair], "model": self.model}) + "\n")

        return [self.cache[p] for p in pairs]


def score_draft(draft: dict, judge: Judge, extractor: ClaimExtractor) -> dict:

    # gpt-oss sometimes cites as 【n】, which the app read as no citation
    # until 7 Dec (draft_checks.LENTICULAR): read as [n] here, the drafts of
    # that day having been written before the fix (protocol.md, deviations).
    written = first_text(draft)
    lenticular = len(LENTICULAR.findall(written))
    body = LENTICULAR.sub(lambda match: f"[{match.group(1)}]", written)
    language = draft.get("language") if draft.get("language") in ("en", "es") else "es"
    sources = draft.get("sources") or []
    excerpts = [(s.get("excerpt") or s.get("title") or "") for s in sources]

    # --- ALCE: each cited sentence against each of its citations ---------
    cited = cited_sentences(body)
    uncited = uncited_sentences(body)

    sentences = []
    for text, numbers in cited:
        valid = [n for n in numbers if 1 <= n <= len(excerpts) and excerpts[n - 1]]
        single = judge.scores([(excerpts[n - 1], text) for n in valid], language) if valid else []
        best = max(single) if single else 0.0
        supported = best > THRESHOLD
        # Joint support is the best single source (MiniCheck scores a long
        # document by its best chunk): a citation is precise when the
        # sentence is supported and it supports it alone (protocol.md).
        precise = [supported and s > THRESHOLD for s in single] + [False] * (len(numbers) - len(valid))
        sentences.append({"text": text, "citations": numbers, "single": [round(s, 4) for s in single],
                          "support": round(best, 4), "supported": supported, "precise": precise})

    citations = sum(len(s["citations"]) for s in sentences)
    precise_count = sum(sum(s["precise"]) for s in sentences)
    supported_count = sum(s["supported"] for s in sentences)
    total_sentences = len(sentences) + len(uncited)

    # --- FActScore: the checkable sentences against every source ---------
    plain_body = "\n".join(line for line in body.split("\n") if not line.lstrip().startswith("#"))
    plain_body = re.sub(r"\[\d+(?:[-–,]\s*\d+)*\]", "", plain_body)
    claims = [c.text for c in extractor.process(plain_body, language=language)]
    facts = []

    # FActScore verifies a fact against the passages a retriever finds for
    # it, not against the whole knowledge source. Here: the TOP_SOURCES
    # sources nearest the fact by embedding (bge-m3, the pipeline's own),
    # since every source against every fact is ~300 MiniCheck pairs a draft,
    # half an hour on this CPU (protocol.md, amendment of 7 Dec).
    usable = [(index, excerpt) for index, excerpt in enumerate(excerpts) if excerpt]
    if claims and usable:
        vectors, _ = judge.client.encode_many([excerpt for _, excerpt in usable] + claims)
        source_vectors, claim_vectors = vectors[:len(usable)], vectors[len(usable):]
    else:
        source_vectors, claim_vectors = [], []

    for claim, vector in zip(claims, claim_vectors):
        nearest = sorted(range(len(usable)), key=lambda i: -sum(a * b for a, b in zip(vector, source_vectors[i])))[:TOP_SOURCES]
        scores = judge.scores([(usable[i][1], claim) for i in nearest], language)
        best = max(scores) if scores else 0.0
        facts.append({"text": claim, "support": round(best, 4), "supported": best > THRESHOLD,
                      "sourcesTried": [usable[i][0] + 1 for i in nearest],
                      "bestSource": (usable[nearest[scores.index(best)]][0] + 1) if scores else None})

    check = draft.get("check") or {}
    app_sentences = check.get("sentences") or []

    return {
        "draftId": draft["id"],
        "articleId": draft.get("sourceArticleId"),
        "language": language,
        "model": draft.get("model"),
        "words": len(body.split()),
        "lenticularCitations": lenticular,
        "sources": len(sources),
        "sentences": total_sentences,
        "citedSentences": len(sentences),
        "uncitedSentences": len(uncited),
        "citations": citations,
        "citationRecall": supported_count / total_sentences if total_sentences else None,
        "citationRecallCited": supported_count / len(sentences) if sentences else None,
        "citationPrecision": precise_count / citations if citations else None,
        "facts": len(facts),
        "factsSupported": sum(f["supported"] for f in facts),
        "factScore": (sum(f["supported"] for f in facts) / len(facts)) if facts else None,
        "appCheck": {"sentences": len(app_sentences),
                     "unsupported": sum(1 for s in app_sentences if not s.get("supported")),
                     "model": check.get("model"), "error": check.get("error")},
        "detail": {"sentences": sentences, "uncited": uncited, "facts": facts},
    }


def summarise(scored: list[dict]) -> dict:

    def interval(name: str) -> dict:
        values = [d[name] for d in scored if d[name] is not None]
        if not values:
            return {"mean": None, "low": None, "high": None, "n": 0}
        ci = bootstrap_mean(values, seed=SEED, resamples=RESAMPLES)
        return {"mean": rounded(sum(values) / len(values)), "low": rounded(ci["low"]),
                "high": rounded(ci["high"]), "n": len(values)}

    pooled = lambda num, den: rounded(sum(d[num] for d in scored) / max(1, sum(d[den] for d in scored)))

    return {
        "drafts": len(scored),
        "languages": {lang: sum(1 for d in scored if d["language"] == lang) for lang in ("en", "es")},
        "factScore": interval("factScore"),
        "factScorePooled": pooled("factsSupported", "facts"),
        "facts": sum(d["facts"] for d in scored),
        "citationRecall": interval("citationRecall"),
        "citationRecallCited": interval("citationRecallCited"),
        "citationPrecision": interval("citationPrecision"),
        "sentences": sum(d["sentences"] for d in scored),
        "uncitedShare": rounded(sum(d["uncitedSentences"] for d in scored) / max(1, sum(d["sentences"] for d in scored))),
        "citationsPerCitedSentence": rounded(sum(d["citations"] for d in scored) / max(1, sum(d["citedSentences"] for d in scored))),
        "wordsMedian": sorted(d["words"] for d in scored)[len(scored) // 2] if scored else None,
        "appCheckUnsupported": sum(d["appCheck"]["unsupported"] for d in scored),
        "appCheckSentences": sum(d["appCheck"]["sentences"] for d in scored),
    }


def score_all(api: str, key: str | None) -> dict:

    record = json.loads((ROOT / "drafts.json").read_text())
    headers = {"X-API-Key": key} if key else {}
    judge = Judge(store=ROOT / "scores.jsonl")
    extractor = ClaimExtractor()
    scored = []

    for entry in record["drafts"]:
        if entry.get("status") != "written":
            continue
        draft = httpx.get(f"{api}/drafts/{entry['draftId']}", headers=headers, timeout=60).json()
        scored.append(score_draft(draft, judge, extractor))
        print(f"{entry['draftId']}: facts {scored[-1]['factScore']}, recall {scored[-1]['citationRecall']}, "
              f"precision {scored[-1]['citationPrecision']}", flush=True)

    result = {"protocol": "protocol.md", "judge": judge.model, "threshold": THRESHOLD,
              "summary": summarise(scored),
              # The writer's failures; a draft refused by Groq's cap or written
              # by the fallback was not the writer's, and is listed apart.
              "failed": [e for e in record["drafts"] if e.get("status") == "failed"],
              "notTheWriters": [e for e in record["drafts"] if e.get("status") in ("capped", "other-writer")],
              "drafts": scored}
    (ROOT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n")
    return result


# ----------------------------------------------------------------------
# The judge, measured: twenty sentences, blind
# ----------------------------------------------------------------------


def hand_check(api: str, key: str | None) -> None:

    result = json.loads((ROOT / "result.json").read_text())
    headers = {"X-API-Key": key} if key else {}
    rng = random.Random(SEED)

    pool = []
    for d in result["drafts"]:
        cited = [s for s in d["detail"]["sentences"] if s["citations"]]
        for s in rng.sample(cited, min(HAND_PER_DRAFT, len(cited))):
            pool.append((d["draftId"], s))

    chosen = rng.sample(pool, min(HAND_SENTENCES, len(pool)))
    rows, key_rows = [], {}

    for number, (draft_id, sentence) in enumerate(chosen, start=1):
        draft = httpx.get(f"{api}/drafts/{draft_id}", headers=headers, timeout=60).json()
        sources = draft.get("sources") or []
        cited_text = "\n\n".join(
            f"[{n}] {sources[n - 1].get('title')}\n{sources[n - 1].get('excerpt')}"
            for n in sentence["citations"] if 1 <= n <= len(sources)
        )
        rows.append({"n": number, "draft": draft_id, "sentence": sentence["text"],
                     "cited_sources": cited_text, "supported (yes/no)": "", "note": ""})
        key_rows[str(number)] = {"draft": draft_id, "support": sentence["support"], "supported": sentence["supported"]}

    with open(ROOT / "hand-check.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    (ROOT / "hand-check-key.json").write_text(json.dumps(key_rows, indent=1) + "\n")
    print(f"{len(rows)} sentences in {ROOT / 'hand-check.csv'}; MiniCheck's scores apart in hand-check-key.json")


def agreement() -> dict:

    key = json.loads((ROOT / "hand-check-key.json").read_text())
    with open(ROOT / "hand-check.csv", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    pairs = []
    for row in rows:
        answer = (row.get("supported (yes/no)") or "").strip().lower()
        if answer in ("yes", "y", "si", "sí", "no", "n"):
            pairs.append((answer in ("yes", "y", "si", "sí"), key[row["n"]]["supported"]))

    if not pairs:
        print("No sentence judged yet.")
        return {}

    agree = [1.0 if a == b else 0.0 for a, b in pairs]
    n = len(pairs)
    po = sum(agree) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    kappa = (po - pe) / (1 - pe) if pe < 1 else None
    ci = bootstrap_mean(agree, seed=SEED, resamples=RESAMPLES)

    out = {"judged": n, "agreement": rounded(po), "low": rounded(ci["low"]), "high": rounded(ci["high"]),
           "kappa": rounded(kappa), "authorSupported": sum(a for a, _ in pairs),
           "miniCheckSupported": sum(b for _, b in pairs),
           "authorYesMiniCheckNo": sum(1 for a, b in pairs if a and not b),
           "authorNoMiniCheckYes": sum(1 for a, b in pairs if b and not a)}
    (ROOT / "agreement.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
    return out


def main(argv: list[str] | None = None) -> int:

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=["drafts", "score", "handcheck", "agreement"])
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--key", default=None, help="STORAGE_API_KEY, when the backend has one")
    args = parser.parse_args(argv)

    if args.step == "drafts":
        write_drafts(args.api, args.key)
    elif args.step == "score":
        print(json.dumps(score_all(args.api, args.key)["summary"], indent=1))
    elif args.step == "handcheck":
        hand_check(args.api, args.key)
    else:
        agreement()

    return 0


if __name__ == "__main__":
    sys.exit(main())
