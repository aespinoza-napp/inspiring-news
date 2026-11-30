# imagegen

The image models on Modal that paint the opening photo of an article for
`/photos` (`docs/decisions/photos.md`): **Stable Diffusion 3.5** (Large, the
default; Large Turbo; Medium) and **FLUX.1** ([dev], [schnell]). One file,
`photo_app.py`. The backend calls its `Painter` class by name with Modal's
Python client and your Modal token (`backend/src/services/photos/painter.py`),
choosing the GPU and the model for each photo. No web endpoint, no URL, no
second token.

## Setting it up: `.env_global`, then one command

In `.env_global` at the repository's root (the photos section is in
`.env_global.example`):

```bash
MODAL_TOKEN_ID=ak-...        # your Modal token (modal.com, Settings -> API Tokens)
MODAL_TOKEN_SECRET=as-...
HF_TOKEN=hf_...              # Hugging Face read token, see below
PHOTO_GPU=A10                # what /photos starts on; the page chooses per photo
PHOTO_MODEL=sd35-large       # the same, and the weights `deploy` downloads
```

```bash
./scripts/photos.sh deploy   # once; again only after changing photo_app.py
./scripts/init_env.sh        # copies the Modal token, GPU and model into backend/.env
```

then restart the backend (`./scripts/dev.sh` runs `init_env.sh` itself on
every start). `photos.sh` reads only those keys from `.env_global` (else
from `backend/.env`), prints none of them, downloads `PHOTO_MODEL`'s
weights on a CPU and deploys this file, with Modal's CLI through `uvx`
(nothing installed, no `modal setup`, no `modal secret create`).
`HF_TOKEN` is never copied into `backend/.env`: only the deploy needs it.

**Why a Hugging Face token.** Hugging Face is where the weights are
downloaded from, once, into storage in your Modal account; no photo goes
near it afterwards. Stability AI gates every SD 3.5 model there, and Black
Forest Labs both FLUX.1 models (`gated: auto`; an anonymous download
answers 401, checked 26 Nov 2026). It is free: an account, accept the
terms on the model's page - for the default,
<https://huggingface.co/stabilityai/stable-diffusion-3.5-large> - approved
at once, and a read token at <https://huggingface.co/settings/tokens>.
Accept each model's terms before downloading it.

## The models

| `PHOTO_MODEL` | Steps (default) | GPU work a photo, roughly | Download | Licence |
|---|---|---|---|---|
| `sd35-large` | 28, guidance 3.5 | 28 steps x 2 passes (guidance) of 8B: the dearest | 27.6 GB | Stability AI Community: free, commercial included, under US$1M revenue a year |
| `sd35-large-turbo` | 4, no guidance | about a fourteenth of Large | 27.6 GB | same |
| `sd35-medium` | 40, guidance 4.5 | about half of Large | 16 GB | same |
| `flux-dev` | 20, guidance built in | about half of SD 3.5 Large | 33 GB | non-commercial |
| `flux-schnell` | 4, no guidance | about a fifth of `flux-dev` | 33 GB | Apache-2.0 |

The "roughly" column is arithmetic on steps, guidance passes and model
size, not a measurement: the first photos of each model on each GPU are.
`./scripts/photos.sh download sd35-large-turbo` fetches another model's
weights before choosing it on `/photos`; otherwise its first photo
downloads them on the GPU (slower, and billed as GPU time).

Only the files the pipeline reads are downloaded: not the repositories'
fp16 duplicates of each encoder, their single-file checkpoint, nor their
ComfyUI copies - each about as much again.

## The GPUs

On `/photos`, per photo. `PHOTO_GPU` only chooses what the page starts on.

| GPU | Memory | Per hour (modal.com/pricing, 26 Nov 2026) |
|---|---|---|
| L4 | 24 GB | $0.80 |
| A10 | 24 GB | $1.10 |
| L40S | 48 GB | $1.95 |
| A100-40GB | 40 GB | $2.10 |
| A100-80GB | 80 GB | $2.50 |

Every model is loaded to fit a 24 GB card (~8-10 GB): the transformer of
SD 3.5 Large (16.3 GB in bf16) and of FLUX.1 (23.8 GB) in 4-bit NF4, every
T5 encoder (9.5 GB) in NF4, SD 3.5 Medium's small transformer in bf16. So
every GPU holds every model; a larger one is faster, not better. Not the
T4: it has no bf16, which the models compute in.

## What it costs

Every photo records the GPU's seconds and their price, and the page
estimates the next one from what was measured for that model on that GPU.
Before the first photos there is no figure to give: the seconds a photo
takes on each GPU are not known until the app runs. What is known:

| | |
|---|---|
| Idle | nothing: no container runs between photos |
| A cold start (after 2 idle minutes) | the container and the model onto the GPU: a minute or two, billed |
| The first start of a model on a GPU type | quantises it and keeps the copy: longer, once |
| The download | a CPU for 10-20 minutes per model: cents |
| The Volume | 16-33 GB per model, inside Modal's free storage |

What keeps it low, all in `photo_app.py`: scale to zero with a two-minute
window (`SCALEDOWN_SECONDS`), one container per GPU type and model at most
(`max_containers=1`), the weights downloaded on a CPU, the quantised copy
kept, and a photo nobody waits for any more cancelled (`PHOTO_TIMEOUT`).
Modal's dashboard (Usage) has the real total: cold starts and idle minutes
are not in the per-photo figure. `./scripts/photos.sh stop` stops the app
outright.

## Trying a model without the backend

```bash
./scripts/photos.sh try --prompt "Three volunteers seen from behind plant oak saplings at dawn, 35mm documentary photograph" --model sd35-large-turbo --gpu L4
```

saves one JPEG in `imagegen/out/` (ignored by git); `--width`, `--height`
(multiples of 16), `--steps`, `--guidance` and `--seed` as on `/photos`.

## Changing it

- A longer warm window costs idle seconds; a shorter one more cold starts.
- After changing how a model is quantised, delete its kept copy in the
  Volume (`uvx modal@1.6.4 volume rm inspiring-news-photo-weights sd35-large-nf4 -r`,
  and so on per model) or the old one keeps loading.
- A model is a line in `MODELS` in `photo_app.py` and in
  `backend/src/services/photos/painter.py`;
  `backend/tests/services/photos/test_photo_app_agrees.py` fails when the
  two disagree.

Nothing here has run on Modal from this repository: the app was checked by
importing it with `modal` 1.6.4 (every decorator and parameter accepted),
and the backend against fakes of the Modal class. The first deploy is
where it is proven.
