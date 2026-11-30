"""
The image models on Modal for Inspiring News's article photos
(docs/decisions/photos.md): Stable Diffusion 3.5 (Large, Large Turbo,
Medium) and FLUX.1 ([dev], [schnell]). The backend calls the `Painter`
class below by name with Modal's Python client and the Modal token from
.env_global (backend/src/services/photos/painter.py), choosing for each
photo the GPU (`with_options(gpu=...)`) and the model (`model`): no web
endpoint, no URL, no other token.

Everything it needs comes from .env_global, through one command:

    ./scripts/photos.sh deploy     # MODAL_TOKEN_ID, MODAL_TOKEN_SECRET, HF_TOKEN, PHOTO_MODEL

which downloads PHOTO_MODEL's weights on a CPU and deploys this file.
HF_TOKEN is there because Stability AI and Black Forest Labs gate every
one of these models on Hugging Face (an anonymous download answers 401,
checked 2026-11-26): free, approved on accepting the terms.

Built to use as little as it can:

- Quantised to 4-bit NF4 (bitsandbytes, bf16 compute) where a model would
  not fit a 24 GB card otherwise: the transformer of SD 3.5 Large (16.3 GB
  in bf16) and of FLUX.1 (23.8 GB), and every T5 encoder (9.5 GB). So the
  cheapest GPUs run every model with no CPU offload, ~8-10 GB each; a
  larger GPU is faster, not better. SD 3.5 Medium's transformer (4.9 GB)
  stays in bf16.
- Scale to zero: no container runs between photos; one stays
  SCALEDOWN_SECONDS after its last, so photos in a row pay one cold start.
- One container at most per GPU type and model (max_containers=1).
- The weights downloaded on a CPU (`download`), only the files the
  pipeline reads (not the fp16 duplicates, the single-file checkpoints or
  the ComfyUI copies); the first GPU start quantises them and keeps the
  quantised copy, so later starts skip quantising.
- The distilled models as the cheap ones: SD 3.5 Large Turbo and FLUX.1
  [schnell] paint in 4 steps with no guidance pass.

To try a model without the backend (one photo into imagegen/out/):

    ./scripts/photos.sh try --prompt "A volunteer planting an oak sapling at dawn" --model sd35-large-turbo --gpu L4
"""

import io
import os
import random
import time
from pathlib import Path

import modal

APP_NAME = "inspiring-news-photos"

CLASS_NAME = "Painter"

# Each model: its repository, its family (which pipeline), whether its
# transformer must be quantised to fit 24 GB, its T5's length, and its own
# defaults - the model cards' (SD 3.5) or ~30% fewer steps than the card
# (FLUX.1 [dev], 20 of 28). `guidance: None`: distilled, no guidance pass.
MODELS = {
    "sd35-large": {
        "repo": "stabilityai/stable-diffusion-3.5-large",
        "family": "sd3", "quantise": True, "tokens": 512, "steps": 28, "guidance": 3.5,
    },
    "sd35-large-turbo": {
        "repo": "stabilityai/stable-diffusion-3.5-large-turbo",
        "family": "sd3", "quantise": True, "tokens": 512, "steps": 4, "guidance": None,
    },
    "sd35-medium": {
        "repo": "stabilityai/stable-diffusion-3.5-medium",
        "family": "sd3", "quantise": False, "tokens": 512, "steps": 40, "guidance": 4.5,
    },
    "flux-dev": {
        "repo": "black-forest-labs/FLUX.1-dev",
        "family": "flux", "quantise": True, "tokens": 512, "steps": 20, "guidance": 3.5,
    },
    "flux-schnell": {
        "repo": "black-forest-labs/FLUX.1-schnell",
        "family": "flux", "quantise": True, "tokens": 256, "steps": 4, "guidance": None,
    },
}

DEFAULT_MODEL = "sd35-large"

# The default when nobody chooses (`modal run`); the backend always passes
# its own (`with_options(gpu=...)`). modal.com/docs/guide/gpu: "A10", 24 GB.
GPU = "A10"

# How long a container stays up after its last photo. Each idle second is
# billed like a busy one, and a cold start (container, then ~10 GB onto the
# GPU) costs about a minute: two minutes keeps a person's next try warm
# without paying long for the last one.
SCALEDOWN_SECONDS = 120

CACHE = "/cache"
HF_CACHE = f"{CACHE}/hf"

# The diffusers folders the pipelines read (SD 3.5 has a third encoder and
# tokenizer, FLUX does not). Not the root's single-file checkpoints
# (sd3.5_large.safetensors, flux1-dev.safetensors), nor the ComfyUI copies
# (text_encoders/), nor the fp16/fp8 duplicates of each encoder: as much
# again, never read.
WEIGHTS = [
    "model_index.json",
    "scheduler/*",
    "text_encoder/*",
    "text_encoder_2/*",
    "text_encoder_3/*",
    "tokenizer/*",
    "tokenizer_2/*",
    "tokenizer_3/*",
    "transformer/*",
    "vae/*",
]
NOT_WEIGHTS = ["*fp16*", "*fp8*"]

MAX_PROMPT_CHARS = 2000
# 1.6 megapixels: past it a photo is slower than it is better, and the
# backend never asks more than ~1 MP.
MAX_PIXELS = 1600 * 1024
SIDE_RANGE = (256, 1536)
STEP_RANGE = (1, 50)
GUIDANCE_RANGE = (0.0, 10.0)

app = modal.App(APP_NAME)

volume = modal.Volume.from_name("inspiring-news-photo-weights", create_if_missing=True)

# The Hugging Face token from the environment of whoever deploys -
# ./scripts/photos.sh exports it from .env_global, and nothing else from
# that file. Inside a container the deployed secret is already in the
# environment, so the list is the same there.
secrets = [modal.Secret.from_local_environ(["HF_TOKEN"])] if os.environ.get("HF_TOKEN") else []

image = (
    modal.Image.debian_slim(python_version="3.12")
    .uv_pip_install(
        "torch==2.7.1",
        "diffusers==0.35.1",
        "transformers==4.55.4",
        "accelerate==1.10.1",
        "bitsandbytes==0.47.0",
        "sentencepiece==0.2.0",
        "protobuf==5.29.3",
        "huggingface-hub[hf_xet]==0.34.4",
        "pillow==11.3.0",
    )
    .env({"HF_HUB_CACHE": HF_CACHE, "HF_XET_HIGH_PERFORMANCE": "1"})
)


def _resolve(model: str) -> str:
    """A model's id from its id or its Hugging Face repository, in any case."""

    wanted = (model or "").strip().lower()

    for name, spec in MODELS.items():
        if wanted in (name, spec["repo"].lower()):
            return name

    raise ValueError(f"model must be one of {', '.join(MODELS)} (or their Hugging Face repositories)")


def _known(model: str) -> dict:

    return MODELS[_resolve(model)]


@app.function(image=image, volumes={CACHE: volume}, secrets=secrets, cpu=2.0, memory=4096, timeout=3600)
def download(model: str = DEFAULT_MODEL) -> None:
    """A model's weights into the Volume, on a CPU: tens of GB once, cents rather than a GPU's minutes."""

    from huggingface_hub import snapshot_download

    spec = _known(model)
    started = time.perf_counter()
    snapshot_download(spec["repo"], allow_patterns=WEIGHTS, ignore_patterns=NOT_WEIGHTS)
    volume.commit()

    print(f"{spec['repo']} in the Volume after {time.perf_counter() - started:.0f} s")


@app.cls(
    image=image,
    gpu=GPU,
    volumes={CACHE: volume},
    secrets=secrets,
    scaledown_window=SCALEDOWN_SECONDS,
    max_containers=1,
    # The container's start (load, below): the first one per model reads
    # its weights and quantises them; later ones read the quantised copy.
    startup_timeout=1200,
    # One photo: well under a minute on an A10 at 1 MP (estimated).
    timeout=600,
)
class Painter:

    # Which model: each value is its own pool of containers.
    model: str = modal.parameter(default=DEFAULT_MODEL)

    @modal.enter()
    def load(self) -> None:

        import torch

        self.model = _resolve(self.model)
        from diffusers import BitsAndBytesConfig as DiffusersQuantisation
        from transformers import BitsAndBytesConfig as TransformersQuantisation
        from transformers import T5EncoderModel

        spec = _known(self.model)
        repo = spec["repo"]

        if spec["family"] == "sd3":
            from diffusers import SD3Transformer2DModel as Transformer
            from diffusers import StableDiffusion3Pipeline as Pipeline
            t5_name = "text_encoder_3"
        else:
            from diffusers import FluxPipeline as Pipeline
            from diffusers import FluxTransformer2DModel as Transformer
            t5_name = "text_encoder_2"

        quantised = f"{CACHE}/{self.model}-nf4"
        done = f"{quantised}/COMPLETE"
        started = time.perf_counter()
        parts: dict = {}

        if os.path.exists(done):
            try:
                if spec["quantise"]:
                    parts["transformer"] = Transformer.from_pretrained(f"{quantised}/transformer", torch_dtype=torch.bfloat16)
                parts[t5_name] = T5EncoderModel.from_pretrained(f"{quantised}/{t5_name}", torch_dtype=torch.bfloat16)
                print(f"Loaded the quantised copy of {repo} from the Volume")
            except Exception as exc:  # noqa: BLE001 - quantise again from the original
                print(f"The quantised copy did not load ({exc!r}); quantising the original again")
                parts = {}

        if not parts:

            # NF4 with bf16 compute, transformer and T5 alike - diffusers'
            # own 4-bit recipe. Not 8-bit for T5: bitsandbytes' 8-bit matmul
            # casts its inputs to fp16, and T5's activations overflow in
            # fp16 (NaNs, black images).
            if spec["quantise"]:
                parts["transformer"] = Transformer.from_pretrained(
                    repo,
                    subfolder="transformer",
                    quantization_config=DiffusersQuantisation(
                        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16,
                    ),
                    torch_dtype=torch.bfloat16,
                )
            parts[t5_name] = T5EncoderModel.from_pretrained(
                repo,
                subfolder=t5_name,
                quantization_config=TransformersQuantisation(
                    load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16,
                ),
                torch_dtype=torch.bfloat16,
            )

            # Kept for the next start. A failure only costs that start the
            # quantising again, so it never stops this one.
            try:
                for name, part in parts.items():
                    part.save_pretrained(f"{quantised}/{name}")
                Path(done).write_text(f"{repo}: {', '.join(parts)} nf4, bf16 compute\n")
                volume.commit()
                print("Kept the quantised copy in the Volume")
            except Exception as exc:  # noqa: BLE001
                print(f"Could not keep the quantised copy ({exc!r}); the next start quantises again")

        self.spec = spec
        self.pipe = Pipeline.from_pretrained(repo, torch_dtype=torch.bfloat16, **parts)
        # The quantised parts are on the GPU already (bitsandbytes puts
        # them there); this moves the rest - CLIP, the VAE, an unquantised
        # transformer.
        self.pipe.to("cuda")
        self.device = torch.cuda.get_device_name(0)

        print(f"{repo} ready on {self.device} in {time.perf_counter() - started:.0f} s")

    @modal.method()
    def paint(self, prompt: str, width: int = 1344, height: int = 768, steps: int = 0, guidance: float = 0.0, seed: int | None = None) -> dict:
        """
        One photo: {"jpeg": bytes, "seconds": the GPU's, "seed": used,
        "model": what painted it, "device": the GPU it ran on}. Steps 0:
        the model's own default.
        """

        import torch

        prompt = " ".join(str(prompt or "").split())
        steps = steps or self.spec["steps"]

        if not prompt or len(prompt) > MAX_PROMPT_CHARS:
            raise ValueError(f"prompt must be 1 to {MAX_PROMPT_CHARS} characters")

        if not (SIDE_RANGE[0] <= width <= SIDE_RANGE[1] and SIDE_RANGE[0] <= height <= SIDE_RANGE[1]):
            raise ValueError(f"width and height must be between {SIDE_RANGE[0]} and {SIDE_RANGE[1]}")

        if width % 16 or height % 16 or width * height > MAX_PIXELS:
            raise ValueError(f"width and height must be multiples of 16, at most {MAX_PIXELS} pixels")

        if not STEP_RANGE[0] <= steps <= STEP_RANGE[1] or not GUIDANCE_RANGE[0] <= guidance <= GUIDANCE_RANGE[1]:
            raise ValueError(f"steps must be {STEP_RANGE}, guidance {GUIDANCE_RANGE}")

        seed = random.randrange(2**32) if seed is None else seed

        # A CPU generator: the same seed gives the same photo on another GPU
        # too (diffusers' advice for reproducibility).
        generator = torch.Generator("cpu").manual_seed(seed)

        started = time.perf_counter()

        with torch.inference_mode():
            result = self.pipe(
                prompt=prompt,
                width=width,
                height=height,
                num_inference_steps=steps,
                # The distilled models have no guidance pass. SD 3.5's
                # guidance runs a second pass per step (classifier-free),
                # which doubles its cost; FLUX.1 [dev]'s is built in.
                guidance_scale=0.0 if self.spec["guidance"] is None else (guidance or self.spec["guidance"]),
                max_sequence_length=self.spec["tokens"],
                generator=generator,
            )

        seconds = time.perf_counter() - started

        buffer = io.BytesIO()
        result.images[0].save(buffer, format="JPEG", quality=95)

        print(f"{self.model}, {width}x{height}, {steps} steps: {seconds:.1f} s on {self.device}")

        return {
            "jpeg": buffer.getvalue(),
            "seconds": round(seconds, 2),
            "seed": seed,
            "model": f"{self.spec['repo']}{' (nf4)' if self.spec['quantise'] else ''}",
            "device": self.device,
        }


@app.local_entrypoint()
def main(
    prompt: str,
    model: str = DEFAULT_MODEL,
    gpu: str = GPU,
    width: int = 1344,
    height: int = 768,
    steps: int = 0,
    guidance: float = 0.0,
    seed: int = -1,
) -> None:
    """One photo into imagegen/out/, to try a model and a GPU before the backend uses them."""

    model = _resolve(model)
    seed = random.randrange(2**32) if seed < 0 else seed

    result = Painter.with_options(gpu=gpu)(model=model).paint.remote(prompt, width, height, steps, guidance, seed)

    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    path = out / f"{model}-{seed}.jpg"
    path.write_bytes(result["jpeg"])

    print(f"Saved {path}: {result['seconds']} s on {result['device']} (seed {seed})")
