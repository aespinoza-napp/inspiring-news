"""
Why a person judged a photo the way they did - the buttons under each
photo on /photos (docs/decisions/photos.md, "Verdicts").

Each reason names the part it is about, because the two parts are fixed
in different places: `prompt` - what was asked (the language model and
the pre-prompt; fixed by editing the brief or the prompt), `image` - how
the image model painted it (fixed by another seed, more steps, another
guidance or another model), and
`good` - what worked, so a "use" says why too. The summary counts them
per part, which tells which of the two to change next.
"""

from __future__ import annotations

PHOTO_REASONS: list[dict[str, str]] = [
    {"id": "fits-story", "label": "Fits the story", "part": "good"},
    {"id": "looks-real", "label": "Looks like a real photo", "part": "good"},
    {"id": "good-mood", "label": "Right mood", "part": "good"},
    {"id": "good-framing", "label": "Good framing", "part": "good"},
    {"id": "headline-space", "label": "Room for a headline", "part": "good"},

    {"id": "wrong-subject", "label": "Wrong moment or subject", "part": "prompt"},
    {"id": "wrong-place", "label": "Not the story's place", "part": "prompt"},
    {"id": "misleading", "label": "Misleading for the news", "part": "prompt"},
    {"id": "too-generic", "label": "Generic, stock-photo", "part": "prompt"},
    {"id": "wrong-mood", "label": "Wrong mood", "part": "prompt"},

    {"id": "artifacts", "label": "AI artifacts", "part": "image"},
    {"id": "faces-hands", "label": "Faces or hands wrong", "part": "image"},
    {"id": "text-logos", "label": "Text or logos appeared", "part": "image"},
    {"id": "looks-fake", "label": "Looks rendered, not photographed", "part": "image"},
    {"id": "bad-framing", "label": "Bad framing", "part": "image"},
]

REASON_IDS = {reason["id"] for reason in PHOTO_REASONS}

REASON_PART = {reason["id"]: reason["part"] for reason in PHOTO_REASONS}

VERDICT_LABELS = {"use": "Use it", "almost": "Almost", "reject": "Reject"}
