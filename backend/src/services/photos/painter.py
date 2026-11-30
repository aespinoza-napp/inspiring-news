"""
The one call to Modal: a prompt and its settings to the image model and the
GPU the person chose, a JPEG back (imagegen/photo_app.py,
docs/decisions/photos.md).

Through Modal's Python client with the account's token (MODAL_TOKEN_ID and
MODAL_TOKEN_SECRET, set in .env_global and copied into backend/.env by
scripts/init_env.sh), looking the deployed `Painter` class up by name: no
web endpoint, no URL, no second token. The GPU is chosen per photo with
`with_options(gpu=...)`, the model with the class's `model` parameter;
each pair is its own pool of containers, scaled to zero.

The call is spawned and waited for with a deadline, and cancelled when the
deadline passes, so a photo nobody waits for any more stops spending.
"""

from __future__ import annotations

import io
import threading
from dataclasses import dataclass

from PIL import Image

APP_NAME = "inspiring-news-photos"

CLASS_NAME = "Painter"

# The GPUs offered, each with its memory and Modal's price per second
# (modal.com/pricing, read 2026-11-26). All hold every model as the app
# loads it (~8-10 GB, quantised where it must be); a larger one is faster,
# not better. Not the T4: it has no bf16, which the models compute in.
GPUS: dict[str, dict] = {
    "L4": {"memoryGb": 24, "usdPerSecond": 0.000222},
    "A10": {"memoryGb": 24, "usdPerSecond": 0.000306},
    "L40S": {"memoryGb": 48, "usdPerSecond": 0.000542},
    "A100-40GB": {"memoryGb": 40, "usdPerSecond": 0.000583},
    "A100-80GB": {"memoryGb": 80, "usdPerSecond": 0.000694},
}

_STABILITY = "Stability AI Community Licence: free, commercial use included, under US$1M revenue a year"

# The models the app can load (photo_app.MODELS), with what each is asked
# by default. SD 3.5: the model cards' steps and guidance; its guidance
# runs a second pass per step, so Large at 28 steps does 56 passes of an
# 8B transformer. FLUX.1 [dev]: 20 steps rather than its card's 28 (~30%
# less), its guidance built in. The two distilled ones (`guidance: None`)
# paint in 4 steps with no guidance pass - the cheapest by far.
MODELS: dict[str, dict] = {
    "sd35-large": {
        "label": "SD 3.5 Large",
        "repo": "stabilityai/stable-diffusion-3.5-large",
        "steps": 28,
        "stepRange": [10, 50],
        "guidance": 3.5,
        "licence": _STABILITY,
        "note": "Stability's best; 28 steps with a guidance pass each - the dearest per photo.",
    },
    "sd35-large-turbo": {
        "label": "SD 3.5 Large Turbo",
        "repo": "stabilityai/stable-diffusion-3.5-large-turbo",
        "steps": 4,
        "stepRange": [1, 8],
        "guidance": None,
        "licence": _STABILITY,
        "note": "Large distilled to 4 steps, no guidance pass: about a fourteenth of Large's GPU time, less detail.",
    },
    "sd35-medium": {
        "label": "SD 3.5 Medium",
        "repo": "stabilityai/stable-diffusion-3.5-medium",
        "steps": 40,
        "stepRange": [10, 50],
        "guidance": 4.5,
        "licence": _STABILITY,
        "note": "2.5B, unquantised: about half of Large's GPU time.",
    },
    "flux-dev": {
        "label": "FLUX.1 [dev]",
        "repo": "black-forest-labs/FLUX.1-dev",
        "steps": 20,
        "stepRange": [10, 50],
        "guidance": 3.5,
        "licence": "FLUX.1 [dev] non-commercial licence",
        "note": "Black Forest Labs' 12B; guidance built in, so one pass a step.",
    },
    "flux-schnell": {
        "label": "FLUX.1 [schnell]",
        "repo": "black-forest-labs/FLUX.1-schnell",
        "steps": 4,
        "stepRange": [1, 8],
        "guidance": None,
        "licence": "Apache-2.0",
        "note": "FLUX distilled to 4 steps: about a fifth of [dev]'s GPU time.",
    },
}


def resolve_model(name: str | None) -> str | None:
    """
    A model's id from its id or its Hugging Face repository, in any case:
    "flux-schnell" and "black-forest-labs/FLUX.1-schnell" are the same model
    (.env_global named the repository on 2026-11-26, and was quietly taken
    for the default). None when it is neither.
    """

    wanted = (name or "").strip().lower()

    for model, spec in MODELS.items():
        if wanted in (model, spec["repo"].lower()):
            return model

    return None


class PhotoServiceNotConfigured(RuntimeError):
    pass


class PhotoServiceFailed(RuntimeError):
    pass


@dataclass
class PaintedImage:

    data: bytes

    # "jpeg" or "png", as Pillow read the bytes.
    format: str

    width: int

    height: int

    seed: int

    # The GPU's seconds painting, as the app measured; None when it did not say.
    seconds: float | None

    model: str

    # The GPU it ran on, as CUDA named it ("NVIDIA A10").
    device: str

    round_trip_seconds: float


NOT_CONFIGURED = (
    "Photos are not set up: put MODAL_TOKEN_ID and MODAL_TOKEN_SECRET (your Modal token) and HF_TOKEN "
    "in .env_global, run ./scripts/photos.sh deploy once, then ./scripts/init_env.sh, and restart the backend."
)

NOT_DEPLOYED = (
    "The photos' Modal app is not deployed in this Modal account: run ./scripts/photos.sh deploy once "
    "(it reads .env_global)."
)


class ModalPainter:

    def __init__(
        self,
        token_id: str | None,
        token_secret: str | None,
        timeout: float,
        lookup=None,
    ):
        """
        `lookup(gpu, model)` gives the remote `Painter` instance to call; the
        default asks Modal. Tests pass their own.
        """

        self._token_id = (token_id or "").strip() or None
        self._token_secret = (token_secret or "").strip() or None
        self.timeout = timeout
        self._lookup = lookup or self._modal_lookup
        self._cls = None
        self._lock = threading.Lock()

    def configured(self) -> bool:

        return bool(self._token_id and self._token_secret)

    def _modal_lookup(self, gpu: str, model: str):

        import modal

        with self._lock:
            if self._cls is None:
                client = modal.Client.from_credentials(self._token_id, self._token_secret)
                self._cls = modal.Cls.from_name(APP_NAME, CLASS_NAME, client=client)

        return self._cls.with_options(gpu=gpu)(model=model)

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

        import time

        import modal.exception

        if not self.configured():
            raise PhotoServiceNotConfigured(NOT_CONFIGURED)

        if gpu not in GPUS:
            raise PhotoServiceFailed(f"Unknown GPU {gpu!r}: one of {', '.join(GPUS)}.")

        if resolve_model(model) is None:
            raise PhotoServiceFailed(f"Unknown model {model!r}: one of {', '.join(MODELS)}.")

        model = resolve_model(model)
        started = time.perf_counter()
        call = None

        try:
            call = self._lookup(gpu, model).paint.spawn(
                prompt=prompt, width=width, height=height, steps=steps, guidance=guidance, seed=seed,
            )
            result = call.get(timeout=self.timeout)
        except modal.exception.NotFoundError as exc:
            # Looked up again next time, so a deploy is picked up without a restart.
            self._cls = None
            raise PhotoServiceFailed(NOT_DEPLOYED) from exc
        except modal.exception.AuthError as exc:
            self._cls = None
            raise PhotoServiceFailed("Modal refused the token: check MODAL_TOKEN_ID and MODAL_TOKEN_SECRET in .env_global.") from exc
        except (TimeoutError, modal.exception.TimeoutError, modal.exception.OutputExpiredError) as exc:
            if call is not None:
                try:
                    call.cancel()
                except Exception:  # noqa: BLE001 - it was only to stop the spending
                    pass
            raise PhotoServiceFailed(
                f"No photo within {self.timeout:.0f} s; the call was cancelled. A first start per model and "
                "GPU quantises the weights (minutes, once); try again."
            ) from exc
        except PhotoServiceFailed:
            raise
        except Exception as exc:  # noqa: BLE001 - a remote failure, said plainly
            raise PhotoServiceFailed(f"The Modal app failed: {type(exc).__name__}: {str(exc)[:300]}") from exc

        round_trip = round(time.perf_counter() - started, 2)

        if not isinstance(result, dict) or not isinstance(result.get("jpeg"), (bytes, bytearray)):
            raise PhotoServiceFailed("The Modal app answered without an image.")

        data = bytes(result["jpeg"])

        try:
            with Image.open(io.BytesIO(data)) as image:
                image_format = (image.format or "").lower()
                width_read, height_read = image.size
        except Exception as exc:  # noqa: BLE001 - whatever it was, it is not an image
            raise PhotoServiceFailed("The Modal app answered with something that is not an image.") from exc

        if image_format not in ("jpeg", "png"):
            raise PhotoServiceFailed(f"The Modal app answered with a {image_format or 'unknown'} file, not a JPEG or PNG.")

        seconds = result.get("seconds")

        return PaintedImage(
            data=data,
            format=image_format,
            width=width_read,
            height=height_read,
            seed=int(result.get("seed", seed)),
            seconds=float(seconds) if isinstance(seconds, (int, float)) else None,
            model=str(result.get("model") or MODELS[model]["label"]),
            device=str(result.get("device") or gpu),
            round_trip_seconds=round_trip,
        )
