# Photos: an AI-painted opening photo for an article, judged by a person

**Started 2026-11-26**, by the author's request: the photo is what makes
someone stop on a news story, and it should be generated with FLUX.1 [dev]
on Modal, as cheaply as possible (an A10, "just for trying"), from an
article's text, with an LLM in the background writing the prompt under a
"pre-prompt" of what the newsroom wants - and every photo judged by the
author, with their verdict kept.

**Changed the same day**, by the author: the Modal side set up from
`backend/.env` alone - their Modal token, nothing else to configure - with
as little GPU as possible, and the GPU chosen per photo. So no web
endpoint, URL or proxy token: the backend calls the deployed class with
Modal's Python client (`modal` 1.6.4, a backend dependency now), choosing
the GPU (`with_options(gpu=...)`) and the model (FLUX.1 [dev] or the
4-step [schnell]) for each photo; `./scripts/photos.sh deploy` is the one
command. A Hugging Face token stays: both FLUX.1 models are gated there.

**And again, later the same day**: Stable Diffusion 3.5 as the model to use
now, and `.env_global` - the repository's one file for every component's
settings (`scripts/init_env.sh`) - as where everything is set. So the app
(`imagegen/photo_app.py`, app `inspiring-news-photos`, class `Painter`)
loads SD 3.5 Large (the default), Large Turbo and Medium beside FLUX.1
[dev] and [schnell], chosen per photo; `scripts/photos.sh` reads the
tokens from `.env_global`; `init_env.sh` copies the Modal token, the GPU
and the model into `backend/.env`, never `HF_TOKEN`. SD 3.5 is gated on
Hugging Face as well, so that token stays.

```
article text (pasted, or a draft's) ──> LLM + pre-prompt ──> prompt (editable)
                                                               │
                         FLUX.1 [dev] or [schnell] on the Modal GPU chosen (seed, steps, shape)
                                                               │
                                                             photo ──> verdict: use / almost / reject
                                                                        + reasons (the prompt's, the image's) + note
                                                                                   │
                                                 counted per pre-prompt version, as a dataset
```

## The parts

| Part | Where |
|---|---|
| The Modal app: SD 3.5 Large / Large Turbo / Medium and FLUX.1 [dev] / [schnell] as a parameter, any offered GPU, scaled to zero | `imagegen/photo_app.py`, `imagegen/README.md` |
| The settings: the Modal and Hugging Face tokens, the GPU and model to start on | `.env_global` (`.env_global.example`), copied by `scripts/init_env.sh` |
| Deploying it from `.env_global`, downloading a model, trying it, stopping it | `scripts/photos.sh` |
| The app and the backend naming the same app, class and models | `backend/tests/services/photos/test_photo_app_agrees.py` |
| The prompt: one LLM call under the fixed rules and the pre-prompt | `backend/src/services/photos/prompt_writer.py`, `preprompt.py` |
| The call to Modal (Python client, the token, GPU and model per photo, a deadline that cancels), the GPUs and their prices, the models and their defaults | `backend/src/services/photos/painter.py` |
| Sessions, images, pre-prompt versions on disk | `backend/src/services/photos/store.py`, under `PHOTOS_PATH` |
| The flow, the verdicts, the summary, the dataset | `backend/src/services/photos/studio.py`, `reasons.py` |
| The routes, behind the API key | `backend/src/api/photo_routes.py` (`/photos/*`) |
| The page | `frontend/src/app/photos/page.tsx`, `components/photos/`, `lib/photos.ts`, the proxy `app/api/photos/[[...path]]/route.ts` |

## Why quantised, and which GPUs

A 24 GB card - the L4 ($0.80/h) and the A10 ($1.10/h), Modal's cheapest
that can hold FLUX at all - holds it **only quantised**: the 12B
transformer is 23.8 GB in bf16, more than the card with CUDA's own share
taken, before the 4.7B T5 text encoder (9.5 GB). CPU offload would move the weights across
PCIe on every step; sequential offload takes minutes a photo. So the
transformer and the T5 encoder are loaded in 4-bit NF4 with bf16 compute
(bitsandbytes, through diffusers' and transformers' own `BitsAndBytesConfig`
- diffusers' documented 4-bit FLUX recipe): ~10 GB, the whole pipeline on
the GPU. NF4 costs some fine detail against bf16. T5 is not 8-bit, though
8-bit would read the prompt more faithfully: bitsandbytes' 8-bit matmul
casts its inputs to fp16, and T5's activations overflow in fp16 (NaNs,
black images).

The same quantised pipeline runs on every GPU offered (`painter.GPUS`:
L4, A10, L40S, A100-40GB, A100-80GB, with Modal's prices of 26 Nov), so a
larger one is faster, not better; which is cheaper *per photo* depends on
how much faster, which the photos measure (per model and GPU, in the
summary). Not the T4: no bf16. The A10 is the default (`PHOTO_GPU`), as
asked; the L4 may well paint a photo for less, slower.

## No endpoint: the Python client and one token

The first version served a web endpoint behind Modal's proxy auth, which
took three settings (its URL and a separate proxy token) and fixed the GPU
per deploy. Since the author asked for the Modal token alone and a GPU per
photo, the backend calls the deployed `Flux` class by name with
`modal.Client.from_credentials(MODAL_TOKEN_ID, MODAL_TOKEN_SECRET)` and
`Cls.from_name(...).with_options(gpu=...)(variant=...)`: each GPU and model
is its own pool of containers, each scaled to zero. A photo is spawned and
waited for up to `PHOTO_TIMEOUT`, then cancelled, so one nobody waits for
stops spending. "Not deployed" and "token refused" come back as what to
do. The token is set in `.env_global` and copied into `backend/.env` by
`init_env.sh`, read by this process only; the browser never sees it.

**The Hugging Face token cannot go.** Both FLUX.1 models are gated on
Hugging Face (`gated: auto`; an anonymous download answers 401, checked 26
Nov), and Modal does not host weights. Unofficial mirrors would skip Black
Forest Labs' terms and are not used. `HF_TOKEN` in `.env_global` is read
by `scripts/photos.sh` alone (`init_env.sh` does not copy it), which
exports it (and nothing else from that file) for `modal deploy`, where it becomes the app's secret
(`Secret.from_local_environ`); the backend never reads it.

## Stable Diffusion 3.5

Three of Stability AI's models (Community Licence: free, commercial use
included, under US$1M revenue a year), all gated on Hugging Face:

- **Large** (8.1B MMDiT; the default): its card's 28 steps and guidance
  3.5. Its guidance is classifier-free - a second pass per step - so a
  photo is 56 passes of an 8B transformer, about twice FLUX.1 [dev]'s 20
  of 12B. Transformer and T5 in NF4 to fit 24 GB (16.3 GB + 9.5 GB in
  bf16).
- **Large Turbo**: Large distilled to 4 steps with no guidance pass, about
  a fourteenth of Large's transformer passes, with less detail.
- **Medium** (2.5B): its card's 40 steps and guidance 4.5, about half of
  Large's work; its transformer stays in bf16 (4.9 GB), only T5 in NF4.

The download takes only the diffusers folders and the non-fp16 files:
each repository also holds the encoders twice (fp16), a single-file
checkpoint and ComfyUI copies, as much again (27.6 GB read for Large and
Turbo, 16 GB for Medium, measured from the repositories' file lists).
These work comparisons are arithmetic on steps, passes and parameters,
not measurements; the photos measure seconds per model and GPU.

## [schnell], the cheap FLUX

FLUX.1 [schnell] is distilled to 1-4 steps without guidance: about a fifth
of [dev]'s GPU time at 20 steps, with less fine detail, under Apache-2.0
rather than [dev]'s non-commercial licence. Chosen per photo; the record
says which painted it, so the verdicts compare them.
## Why it costs little

- **Scale to zero.** Nothing runs between requests; a container stays two
  minutes after its last photo (`scaledown_window`), so a person painting
  several in a row pays one cold start.
- **One container at most per GPU type** (`max_containers=1`): a burst
  queues instead of starting a second GPU. The backend paints one photo at
  a time too.
- **The weights downloaded on a CPU** (`./scripts/photos.sh deploy` runs
  `download` first), not by a GPU billing per second while 33 GB arrive;
  and **the quantised copy kept** in the Volume, so later starts read
  ~10 GB and skip quantising.
- **A deadline that cancels**: a photo past `PHOTO_TIMEOUT` is cancelled
  on Modal, not left running.
- **20 steps for [dev]** by default rather than its own 28 (~30% less GPU
  time); 4 for [schnell].
- **The prompt on Groq first** (`src/services/llms.py`): gpt-oss-120b on
  the free plan, the local model when Groq cannot answer. The article is
  cut to its first 6,000 characters, so one call stays inside the free
  plan's 8,000 tokens a minute.
- **One photo by default**; up to four at a time, seeds consecutive.

Every photo records the GPU's seconds and their price; the page estimates
the next from the seconds per step and megapixel measured so far. That
figure is the painting only: cold starts and idle minutes are billed on
top, and Modal's dashboard is the total. No per-photo time is known for
any model or GPU until the first photos measure it.

## The pre-prompt

What the model is told before it reads an article is two things, kept
apart on purpose (`preprompt.py`):

- **The fixed rules**, not editable on the page: the JSON answer the code
  parses; the scene rests on what the article states (photographic detail
  added, never a fact); **no real person's likeness** - anyone the article
  names appears unidentifiable or not at all - because a realistic photo of
  a named person doing what they never did, published beside the news, is
  a fabrication whatever the brief of the day says; the prompt in English,
  40-120 words, as a description of one photograph (FLUX.1 [dev] has no
  negative prompt, and a word in a prompt tends to appear in the picture).
- **The pre-prompt**: the newsroom's taste, editable on `/photos`. The
  built-in one asks for one concrete moment of the story rather than a
  symbol, documentary realism, warmth without sugar, ordinary people not
  posing, the article's own setting, no lettering or logos, and room for a
  headline. Each saved text is a version whose id is the text's hash, so
  the same words are always the same version.

**No words saying a part of the frame is for text.** Asked for "room for a
headline", gpt-oss-120b wrote "space on the right side for a headline" and,
once the brief said not to, "open sky in background for headline space"
(26 Nov, the first two runs). FLUX paints what it reads, so that is
lettering in the sky. The fixed rules now forbid it and
`prompt_writer.without_lettering_cues` removes the purpose and keeps the
place ("open sky in background"); the third run, asked to stay close on the
hands, wrote "a clear patch of sky above" by itself.

Each prompt and each photo records the pre-prompt it was made under, and
whether its prompt was the model's or a person's edit (an edit is a new
prompt beside the model's, never a replacement). "Indications for this
photo" go beside the brief for one article.

## Verdicts

Per photo: **Use it**, **Almost**, **Reject**, a note, and reasons as
buttons, each naming the part it is about (`reasons.py`): what worked;
**the prompt** - what was asked (wrong moment, not the story's place,
misleading for the news, generic, wrong mood), fixed by changing the
brief or the prompt; **the image** - how FLUX painted it (artifacts, faces
or hands, text or logos, looks rendered, framing), fixed by another seed,
more steps or another guidance. The summary counts the verdicts per
pre-prompt version and per who wrote the prompt, and splits the photos
not used by the part their reasons blame - which of the two to change
next. `GET /photos/dataset?format=csv|jsonl` gives one row per judged
photo, with everything it was made from. These are counts of one
person's verdicts, not a benchmark: a handful per brief says which way to
look, not that one brief is better.

## Where it is kept

Under `PHOTOS_PATH` (`data/photos`): `sessions/<id>.json`,
`images/<session>/<photo>.jpg`, `preprompts.json`. Beside the drafts, not
in the lake: the lake is what the pipeline found and checked
(`storage.md`); a photo is the newsroom's own work.

## Disclosure

Every photo on the page carries "AI-generated illustration", and the
model writes alt text beginning "Illustration:" in the article's
language. Nothing here publishes a photo: using one on a post is a
person's act, and the label should go with it.

## Not done, or not known

- **Never deployed from here.** The Modal app was checked by importing it
  with `modal` 1.6.4 - every decorator and parameter accepted - and the
  backend against fakes of the Modal class (its exceptions are Modal's
  own). The first version's backend and page also ran end to end against
  a stub endpoint with the real LLM. The first deploy proves the image
  builds, the quantised load fits, and how many seconds a photo takes on
  each GPU.
- **The photo is not attached to a draft or a package yet.** A session can
  start from a draft's text; the package builder does not use its photo.
- **One edition.** The built-in pre-prompt is the Positive edition's; the
  Devastating one would want its own.
- FLUX.1 [dev] is under Black Forest Labs' non-commercial licence, gated on
  Hugging Face; read what it says about outputs before publishing them
  commercially.
