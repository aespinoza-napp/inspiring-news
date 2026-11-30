"""
Fakes for the photo studio's two outside calls: the LLM (FakeLLMClient,
shared with the fact-checker's tests) and the Modal app (FakePainter here).
FakePainter is held to ModalPainter's signature by
test_photo_studio.py::test_the_fake_painter_takes_what_the_real_one_takes.
"""

from __future__ import annotations

import io

from PIL import Image

from src.services.photos.painter import PaintedImage, PhotoServiceFailed
from src.services.photos.prompt_writer import PhotoPromptWriter
from src.services.photos.store import PhotoStore
from src.services.photos.studio import PhotoStudio
from tests.services.fact_checker.fakes import FakeLLMClient


def jpeg(width: int = 64, height: int = 36, color=(200, 160, 90)) -> bytes:

    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buffer, format="JPEG")

    return buffer.getvalue()


def prompt_answer(**fields) -> dict:

    return {
        "scene": "Volunteers plant oak saplings on a burnt hillside at dawn.",
        "rationale": "The planting is what the article is about.",
        "prompt": "Three volunteers seen from behind plant oak saplings on a burnt hillside at dawn, soft golden light, 35mm documentary photograph.",
        "avoid": ["the mayor's face: a real person"],
        "alt": "Ilustración: voluntarios plantan robles en una ladera quemada.",
        "language": "es",
        **fields,
    }


class FakePainter:

    def __init__(self, configured: bool = True, fail_on: int | None = None):

        self._configured = configured
        self.calls: list[dict] = []
        self._fail_on = fail_on

    def configured(self) -> bool:

        return self._configured

    def paint(
        self,
        prompt: str,
        width: int,
        height: int,
        steps: int,
        guidance: float,
        seed: int,
        gpu: str = "A10",
        model: str = "sd35-large",
    ) -> PaintedImage:

        self.calls.append({
            "prompt": prompt, "width": width, "height": height, "steps": steps,
            "guidance": guidance, "seed": seed, "gpu": gpu, "model": model,
        })

        if self._fail_on is not None and len(self.calls) == self._fail_on:
            raise PhotoServiceFailed("The Modal app answered 500: out of memory")

        return PaintedImage(
            data=jpeg(width // 16, height // 16),
            format="jpeg",
            width=width,
            height=height,
            seed=seed,
            seconds=50.0,
            model=f"{model} (fake)",
            device=f"NVIDIA {gpu}",
            round_trip_seconds=61.5,
        )


def make_studio(tmp_path, llm=None, painter=None) -> PhotoStudio:

    return PhotoStudio(
        store=PhotoStore(tmp_path / "photos"),
        writer=PhotoPromptWriter(llm if llm is not None else FakeLLMClient(prompt_answer())),
        painter=painter if painter is not None else FakePainter(),
    )


def run_inline(studio: PhotoStudio, monkeypatch) -> PhotoStudio:
    """Background work in the caller's thread: the route answers with it done, and no test races a thread."""

    original = studio.store.run_in_background

    monkeypatch.setattr(
        studio.store,
        "run_in_background",
        lambda *args, **kwargs: original(*args, **{**kwargs, "wait": True}),
    )

    return studio
