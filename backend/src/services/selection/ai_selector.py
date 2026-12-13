"""
The AI half of the selection step: an LLM scores each candidate's
positive impact from its title and feed summary, before any page is
fetched.

Why an LLM here and not the positive-impact score (admission's gate until
2026-12-10, when it was removed for repeating this choice):
that score counts upbeat words. Measured on 2026-10-05's ten articles,
it ranked a football match report (0.34) and an arson story (0.43) above
an analysis of Chinese industry leaving fossil fuels (0.28). What the
publication means by positive impact is a judgement about what changed
and for whom, which is what DEFINITION asks the model for.

Why it costs little: one call per BATCH candidates, not one per article,
over a title and a few sentences each. A candidate it picks still goes
through the whole pipeline - the duplicate check and the fact-check - so
this ranks what to spend analyses on; it does not replace any check.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from logging import getLogger

from src.config.settings import settings
from src.config.editions import group_names_of
from src.services.concurrency import bounded_map
from src.services.llms import LLMClient

logger = getLogger(__name__)

# Candidates per LLM call. A small local model loses track of a long
# numbered list - it skips items or scores the wrong number - so the list
# is cut into short ones, each answered on its own. Short enough that one
# answer fits AI_SELECTION_TIMEOUT on a CPU: 13 took 72s on a GPU.
BATCH = 10

# Scores are 0-10; a pick needs at least this many unless the caller
# asks otherwise. 6 is "clearly a positive-impact story", reasoned, not
# fitted: the selection rounds record every score, so it can be fitted
# against the editor's own picks later.
DEFAULT_MIN_SCORE = 6.0

SUMMARY_CHARS = 300

# What the AI proposes is a short list, not a queue (2026-11-10, asked for):
# at most this many picks, and, unless the round is a trending one, at most
# AI_PICKS_PER_TOPIC from any one topic group. A trending round has the
# trend itself to spread the picks, so only the total applies.
AI_PICKS_MAX = 5
AI_PICKS_PER_TOPIC = 2


def cap_picks(picks: list, candidates: list[dict], trending: bool = False) -> list:
    """
    `picks` (best first) cut to AI_PICKS_MAX, and to AI_PICKS_PER_TOPIC per
    topic group outside a trending round. A candidate's topic is the first
    of its `groups` (those the round asked for); one with none counts as
    its own topic "?".
    """

    topic_of = {c["url"]: ((c.get("groups") or ["?"])[0]) for c in candidates}
    taken: dict[str, int] = {}
    kept = []

    for pick in picks:

        topic = topic_of.get(pick.url, "?")

        if not trending and taken.get(topic, 0) >= AI_PICKS_PER_TOPIC:
            continue

        taken[topic] = taken.get(topic, 0) + 1
        kept.append(pick)

        if len(kept) >= AI_PICKS_MAX:
            break

    return kept

REASON_CHARS = 200

DEFINITION = """\
You choose stories for Inspiring News, a publication of positive-impact journalism.

Score each article from 0 to 10 for positive impact. High: it reports a real change that \
improves things for people or the planet beyond the people in the story - progress, a \
solution that works, a recovery, a discovery with a use - backed by something checkable \
(a study, data, an official source). Low: sports results, celebrity and lifestyle \
interviews, entertainment, personal advice, opinion, crime, conflict and disasters \
(however well written), and anything outside the chosen topics.

Judge only from the title and summary given; do not assume what they do not say. \
Write each reason in English, in at most twelve words, whatever the article's language."""

# The Devastating edition's question (docs/decisions/editions.md). Still a
# story backed by something checkable: the edition's articles are about
# real people and are fact-checked like any other. A story people really
# argue over - who is to blame, what should be done - scores higher, since
# the writer lays the sides out; outrage with nothing behind it does not.
DEVASTATING_DEFINITION = """\
You choose stories for Devastating News, a publication of the news that is really bad for humanity.

Score each article from 0 to 10 for devastating impact. High: it reports real harm to many \
people - terrorism, mass killings, war, racism and hate crimes, suicide and overdose crises, \
disasters, famine, corruption, human rights abuses - backed by something checkable (official \
figures, named sources, court records). A little higher when the public genuinely disputes \
it: who is to blame or what should be done. Low: good news, sports, celebrity gossip, \
lifestyle, personal advice, markets, rumours and outrage with nothing checkable behind it, \
and anything outside the chosen topics.

Judge only from the title and summary given; do not assume what they do not say. \
Write each reason in English, in at most twelve words, whatever the article's language."""

DEVASTATING_TRENDING = """\
These articles explain what is trending right now. Score the story, not its popularity. \
A trend scores high only when the article reports real harm to people backed by something \
checkable. Entertainment, celebrity scandals, sport and memes stay low however viral they are."""

# Said once more for a trending round (docs/decisions/trends.md): what is
# viral is mostly television, sport, celebrity and accidents - on
# 2026-10-26 not one of Spain's and the US's twenty rising searches was good
# news in itself - and popularity must not read as merit.
TRENDING = """\
These articles explain what is trending right now. Score the story, not its popularity. \
A trend scores high only when the article reports a real positive change, or a \
constructive story the article itself supports - a solution, a discovery, people helping \
others. Entertainment, celebrity, sport, scandals, accidents and disasters stay low however \
viral they are."""

ANSWER_FORMAT = """\
Reply with JSON only, one entry per article, using its number:
{"scores": [{"i": 1, "score": 7, "reason": "..."}]}"""


@dataclass
class Scored:

    url: str

    # None when the model was asked and left this candidate out.
    score: float | None

    reason: str | None = None


@dataclass
class AISelection:

    picks: list[Scored]

    scored: list[Scored]

    model: str

    calls: int

    # Batches whose answer had no usable JSON: their candidates are unscored.
    unusable: int = 0

    elapsed_ms: int = 0

    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:

        def row(item: Scored) -> dict:
            return {"url": item.url, "score": item.score, "reason": item.reason}

        return {
            "picks": [row(item) for item in self.picks],
            "scored": [row(item) for item in self.scored],
            "model": self.model,
            "calls": self.calls,
            "unusable": self.unusable,
            "elapsedMs": self.elapsed_ms,
            "notes": self.notes,
        }


class AISelector:

    def __init__(self, llm: LLMClient | None = None):

        # Built on first use, not here: the container constructs the
        # selection service for routes that never call the model.
        self._llm = llm

    @property
    def llm(self) -> LLMClient:

        if self._llm is None:
            self._llm = LLMClient(timeout=settings.AI_SELECTION_TIMEOUT)

        return self._llm

    def select(
        self,
        candidates: list[dict],
        groups: list[str],
        limit: int,
        min_score: float = DEFAULT_MIN_SCORE,
        trending: bool = False,
        edition: str = "positive",
    ) -> AISelection:
        """
        Every candidate scored, and the best `limit` of those reaching
        `min_score` picked. Raises LLMUnavailableError when the model
        could not be reached for any batch: a selection made from part of
        the list would look like a judgement on all of it. `trending`: the
        list is a trending round's, and the model is told so (TRENDING).
        `edition` is the round's (src/config/editions.py): which question
        the model is asked, and whose group names it is told.
        """

        started = time.perf_counter()

        batches = [candidates[i:i + BATCH] for i in range(0, len(candidates), BATCH)]

        # Input order is kept (bounded_map), so batch k's answer is
        # matched to batch k's candidates. The LLM permit inside
        # complete_json is what bounds how many calls run at once.
        # The model that answered each batch, read on the batch's own thread
        # right after its call (LLMClient.model): with Groq first
        # (src/services/llms.py) one batch can be Groq's and the next the
        # local model's.
        models: list[str] = []

        def score(batch: list[dict]) -> dict | None:
            answer = self._score_batch(batch, groups, trending, edition)
            models.append(getattr(self.llm, "model", None))
            return answer

        answers = bounded_map(
            score,
            batches,
            max_workers=max(len(batches), 1),
            thread_name_prefix="ai-selection",
        )

        scored: list[Scored] = []
        unusable = 0

        for batch, answer in zip(batches, answers):

            if answer is None:
                unusable += 1

            scored.extend(_match(batch, answer))

        ranked = sorted(
            (item for item in scored if item.score is not None and item.score >= min_score),
            key=lambda item: item.score,
            reverse=True,
        )

        notes = []

        if unusable:
            notes.append(f"{unusable} of {len(batches)} answers had no usable JSON; their candidates are unscored.")

        missing = sum(1 for item in scored if item.score is None)

        if missing:
            notes.append(f"{missing} candidates were not scored.")

        return AISelection(
            picks=cap_picks(ranked, candidates, trending)[:limit],
            scored=scored,
            model=", ".join(sorted({model for model in models if model})) or self.llm.model,
            calls=len(batches),
            unusable=unusable,
            elapsed_ms=round((time.perf_counter() - started) * 1000),
            notes=notes,
        )

    def _score_batch(self, batch: list[dict], groups: list[str], trending: bool = False, edition: str = "positive") -> dict | None:

        system = definition(edition, trending) + "\n\n" + ANSWER_FORMAT

        return self.llm.complete_json(system, prompt(batch, groups, edition))


def definition(edition: str = "positive", trending: bool = False) -> str:
    """What the model is asked to score, for the round's edition and lens."""

    if edition == "devastating":
        return DEVASTATING_DEFINITION + ("\n\n" + DEVASTATING_TRENDING if trending else "")

    return DEFINITION + ("\n\n" + TRENDING if trending else "")


def prompt(batch: list[dict], groups: list[str], edition: str = "positive") -> str:
    """The numbered list the model scores: number, language, title, source, summary."""

    names = group_names_of(edition)
    topics = ", ".join(names.get(group, group) for group in groups) or "any"

    lines = [f"Chosen topics: {topics}.", ""]

    for number, candidate in enumerate(batch, start=1):

        title = candidate.get("title") or candidate.get("url")
        lines.append(f"{number}. [{candidate.get('language') or '?'}] {title} ({candidate.get('sourceName') or candidate.get('source')})")

        summary = (candidate.get("summary") or "").strip()

        if summary:
            lines.append(f"   {summary[:SUMMARY_CHARS]}")

        # A trending round's article says which trend it explains.
        trend = (candidate.get("trend") or {}).get("name")

        if trend:
            lines.append(f"   Trending: {trend}")

        # The outlet republishes others' reporting (src/models/core/
        # source.py, `reposts`): the model is told, so that it too prefers
        # the outlet that did the work when both are in the list.
        if candidate.get("repost"):
            lines.append("   Repost: this outlet republishes what others reported; prefer the original if it is listed.")

    return "\n".join(lines)


def _match(batch: list[dict], answer: dict | None) -> list[Scored]:
    """
    The model's scores matched to the batch by number. Anything it got
    wrong - a number outside the list, a score that is not a number, an
    item scored twice - is left unscored rather than guessed: an
    unscored candidate is not picked, a misattributed one would be.
    """

    by_number: dict[int, tuple[float, str | None]] = {}
    seen_twice: set[int] = set()

    entries = (answer or {}).get("scores")

    for entry in entries if isinstance(entries, list) else []:

        if not isinstance(entry, dict):
            continue

        number = entry.get("i")
        score = entry.get("score")

        if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= len(batch):
            continue

        if isinstance(score, bool) or not isinstance(score, (int, float)):
            continue

        if number in by_number:
            seen_twice.add(number)
            continue

        reason = entry.get("reason")
        reason = str(reason).strip()[:REASON_CHARS] if reason else None

        by_number[number] = (max(0.0, min(float(score), 10.0)), reason)

    scored = []

    for number, candidate in enumerate(batch, start=1):

        if number in by_number and number not in seen_twice:
            score, reason = by_number[number]
            scored.append(Scored(candidate["url"], score, reason))
        else:
            scored.append(Scored(candidate["url"], None))

    return scored
