"""
The article to an image prompt: one LLM call under the fixed rules and the
newsroom's pre-prompt (src/services/photos/preprompt.py).

The model is LLMClient's, so in the API process it is Groq first
(src/services/llms.py): gpt-oss-120b on Groq's free plan, the local model
when Groq cannot answer. The cheapest model that writes a usable prompt
is the point; a prompt is a paragraph, and the article is cut to its
opening so the call stays under the free plan's 8,000 tokens a minute.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timezone

from src.models.photos.photo import PhotoPrompt
from src.services.photos.preprompt import system_prompt

# The opening of the article, not all of it: the story is in its first
# paragraphs, and ~6,000 characters is ~1,500 tokens, which with the rules
# and the brief keeps one call well inside Groq's free minute.
MAX_ARTICLE_CHARS = 6000

# A prompt past this is not one photograph any more, and T5, the text
# encoder of SD 3.5 and FLUX.1 alike, reads 512 tokens (~2,000 characters)
# and drops the rest; their CLIP encoders read only the first 77 tokens.
MAX_PROMPT_CHARS = 2000

MAX_ALT_CHARS = 300


class PromptNotWritten(RuntimeError):
    """The model answered, but not with a prompt this code can use."""


# What a part of the frame is *for*. Asked for "room for a headline", the
# model wrote "space on the right side for a headline" and, told not to,
# "open sky in background for headline space" (gpt-oss-120b, 2026-11-26):
# The image model paints the words it reads: lettering in the sky. The
# purpose goes, the place stays ("open sky in background").
_FOR_LETTERING = re.compile(
    r"\s*,?\s*\b(?:(?:leaving|leave|with|to leave|to hold)\s+)?(?:(?:room|space)\s+)?"
    r"(?:for|as)\s+(?:a\s+|the\s+|an\s+)?(?:headline|title|caption|text|copy)(?:\s+(?:space|area|overlay|placement|room))?\b",
    re.IGNORECASE,
)
_LETTERING_SPACE = re.compile(r"\b(?:copy|headline|title|text|caption)\s+(?:space|area)\b", re.IGNORECASE)


def without_lettering_cues(prompt: str) -> str:
    """The prompt without any words saying a part of the frame is for text."""

    cleaned = _FOR_LETTERING.sub("", prompt)
    cleaned = _LETTERING_SPACE.sub("empty space", cleaned)
    cleaned = re.sub(r"\s+([,.])", r"\1", cleaned)
    cleaned = re.sub(r",\s*,", ",", cleaned)

    return " ".join(cleaned.split()).strip(" ,")


def _text(value, limit: int) -> str:

    return " ".join(str(value or "").split())[:limit]


class PhotoPromptWriter:

    def __init__(self, llm):

        self.llm = llm

    def write(
        self,
        article: str,
        preprompt: str,
        preprompt_id: str,
        title: str = "",
        indications: str = "",
    ) -> PhotoPrompt:
        """
        One prompt for the article's photo. Raises LLMUnavailableError when
        no model could be reached, PromptNotWritten when one answered
        without a usable prompt; either is the session's error.
        """

        read = article.strip()[:MAX_ARTICLE_CHARS]

        parts = []

        if title.strip():
            parts.append(f"HEADLINE: {title.strip()}")

        if indications.strip():
            parts.append(f"THE EDITOR'S INDICATIONS FOR THIS PHOTO (follow them within the rules):\n{indications.strip()}")

        parts.append(f"THE ARTICLE{' (its opening)' if len(article.strip()) > MAX_ARTICLE_CHARS else ''}:\n{read}")

        started = time.perf_counter()

        answer = self.llm.complete_json(system_prompt(preprompt), "\n\n".join(parts))

        seconds = round(time.perf_counter() - started, 2)

        if not isinstance(answer, dict):
            raise PromptNotWritten("The model's answer was not the JSON object asked for. Ask again.")

        prompt = without_lettering_cues(_text(answer.get("prompt"), MAX_PROMPT_CHARS + 1))

        if not prompt:
            raise PromptNotWritten("The model answered without a prompt. Ask again.")

        if len(prompt) > MAX_PROMPT_CHARS:
            # Cut at the last sentence that fits rather than mid-word: T5
            # would drop the tail anyway, and this way the record says so.
            cut = prompt[:MAX_PROMPT_CHARS]
            prompt = cut[: cut.rfind(". ") + 1] or cut

        avoid = answer.get("avoid")

        language = _text(answer.get("language"), 8).lower() or None

        return PhotoPrompt(
            prompt=prompt,
            scene=_text(answer.get("scene"), 600),
            rationale=_text(answer.get("rationale"), 1000),
            avoid=[_text(item, 200) for item in avoid if _text(item, 200)][:10] if isinstance(avoid, list) else [],
            alt=_text(answer.get("alt"), MAX_ALT_CHARS),
            language=language,
            origin="model",
            # The model that answered, read after the call (LLMClient.model).
            model=getattr(self.llm, "model", None),
            preprompt_id=preprompt_id,
            indications=indications.strip(),
            read_chars=len(read),
            seconds=seconds,
            at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
