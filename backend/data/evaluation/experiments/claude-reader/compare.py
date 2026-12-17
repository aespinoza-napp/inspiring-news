"""
The figures of results.md, from the runs' own records:

    python3 data/evaluation/experiments/claude-reader/compare.py     (from backend/)
"""
import json
import random
from collections import Counter
from pathlib import Path

RUNS = Path("data/evaluation/runs")
TRAIN = RUNS / "manual-train"
IDS = RUNS / "manual-train-idscccf0eba" / "claude-headless-sonnet"


def load(folder):
    return {r["id"]: r for r in map(json.loads, (folder / "results.jsonl").open())}


def right(r):
    return r["verdict"] == r["label"]


def interval(values, resamples=10_000):
    rng = random.Random(2026)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n * 100 for _ in range(resamples))
    return f"[{means[int(.025 * resamples)]:+.1f}, {means[int(.975 * resamples) - 1]:+.1f}]"


claude, closed = (load(IDS / key) for key in json.loads((Path(__file__).parent / "runs.json").read_text())["AB"])
others = {
    "llama3.2:3b": load(TRAIN / "llama3.2-3b-bench/1cefe7880828"),
    "gpt-oss-120b": load(TRAIN / "openai-gpt-oss-120b/b5ae87e20ab4"),
    "gpt-oss-20b": load(TRAIN / "openai-gpt-oss-20b/751acd380dde"),
    "qwen3.8-27b": load(TRAIN / "qwen-qwen3.8-27b/ade51b805f03"),
}
ids = list(claude)
altered = [i for i in ids if claude[i]["origin"] == "mutated"]
natural = [i for i in ids if i not in altered]
print(len(ids), "claims:", len(natural), "natural", Counter(claude[i]["label"] for i in natural), len(altered), "altered")

same = sum([e["url"] for e in claude[i]["evidence"]] == [e["url"] for e in others["llama3.2:3b"][i]["evidence"]] for i in ids)
print("same sources in the same order as the 3B:", same, "of", len(ids))

for name, run in {"Claude, stored sources": claude, "Claude, closed book": closed, **others}.items():
    rows = [run[i] for i in ids]
    definite = [r for r in rows if r["verdict"] in ("TRUE", "FALSE")]
    print(f"\n{name}: right {sum(map(right, rows))} of {len(rows)}"
          f" | natural {sum(right(run[i]) for i in natural)}/{len(natural)}"
          f" | altered {sum(right(run[i]) for i in altered)}/{len(altered)}"
          f" | wrong and definite {sum(not right(r) for r in definite)}"
          f" | TRUE claims called FALSE {sum(r['label'] == 'TRUE' and r['verdict'] == 'FALSE' for r in rows)}"
          f" | answers {dict(Counter(r['verdict'] for r in rows))}")
    if run is not claude:
        gaps = [right(claude[i]) - right(run[i]) for i in ids]
        print(f"   Claude with sources minus this: {sum(gaps) / len(gaps) * 100:+.1f} {interval(gaps)}"
              f" | only Claude {gaps.count(1)}, only this {gaps.count(-1)}")

third = json.loads((Path(__file__).parent / "runs.json").read_text()).get("C")
if third and (RUNS / "claude-search-20/llama3.2-3b-bench" / third / "results.jsonl").exists():
    found = load(RUNS / "claude-search-20/llama3.2-3b-bench" / third)
    own = others["llama3.2:3b"]
    by_claude = {r["id"]: r for r in map(json.loads, Path("data/evaluation/experiments/claude-search/claude.jsonl").open())}
    author = [i for i in found if i in natural]
    print(f"\nC, {len(found)} claims, labels {dict(Counter(r['label'] for r in found.values()))}")
    for name, group in (("all", list(found)), ("author's own labels", author)):
        gaps = [right(found[i]) - right(own[i]) for i in group]
        print(f"  {name} ({len(group)}): 3B on its own search {sum(right(own[i]) for i in group)}"
              f" | 3B on the pages Claude found {sum(right(found[i]) for i in group)}"
              f" | Claude, searching and reading (4 Nov) {sum(by_claude[i]['verdict'] == found[i]['label'] for i in group)}"
              f" | always TRUE {sum(found[i]['label'] == 'TRUE' for i in group)}"
              f" | pages minus own search {sum(gaps) / len(gaps) * 100:+.1f} {interval(gaps)}, only pages {gaps.count(1)}, only own {gaps.count(-1)}")
    print("  no page could be read:", [i for i in found if not found[i]["evidence"]], "| answers", dict(Counter(r["verdict"] for r in found.values())))
