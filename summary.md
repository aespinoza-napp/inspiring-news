# Inspiring News: what changed and why

Written on 30 November 2026, from the repository as it was that day: branch
`dev` at `d741a70`.

It covers two groups of changes:

1. [Uncommitted work](#1-uncommitted-work): 20 modified files and 43 new
   ones, mostly from 26-27 Nov. This file is not counted.
2. [On `dev`, not yet on `main`](#2-on-dev-not-yet-on-main): 7 commits from
   26 Nov, already pushed.

Then: [what to fix before committing](#3-fix-before-committing) and
[how to split the commits](#4-suggested-commits).

The tests were **not** run for this summary. Results and statuses come from
the repository's own records and docs.

## At a glance

| Change | Purpose | Status |
|---|---|---|
| AI photos (`/photos`) | Create an article's opening photo cheaply and record a verdict on each one | Uncommitted, never deployed |
| Settings in `.env_global` | One place for the Groq, Modal and photo settings | Uncommitted |
| Four more Groq models | See whether another free-plan model can match `gpt-oss-120b` as verifier | Uncommitted, run complete |
| Admission thresholds, second run | Compare the filters with the editor's choices | Uncommitted, defaults unchanged |
| `20261104-speed` campaign | Close a campaign whose benchmark was replaced | Uncommitted, closed |
| Groq first | Use a hosted model, with the local one as fallback | On `dev` |
| Judgements dataset | Keep every `/discover` judgement in one reusable place | On `dev` |
| Smaller Google Cloud setup | Deploy only the universe and `/discover`, for less | On `dev`, not run on a real VM |

## 1. Uncommitted work

### 1.1 AI photos (`/photos`): the main change

**Purpose:** create an article's opening photo cheaply, and record your
verdict on each one.

**How it works**

1. You paste an article's text or choose a draft.
2. An LLM writes the photo's prompt, following fixed rules and a brief
   (the "pre-prompt") that you can edit. You can edit the prompt too.
3. Modal creates the photo with the GPU and model you choose.
4. You mark it **Use it**, **Almost** or **Reject**, with reasons that say
   whether the prompt or the image was the problem.
5. The verdicts are counted for each version of the brief, and you can
   export them as a dataset (CSV or JSONL).

The fixed rules ban invented facts and real people's likenesses. Each photo
records its GPU time and cost, and the page labels it "AI-generated
illustration".

**What was added**

| Part | Files | What it does |
|---|---|---|
| Image generation | `imagegen/` | Modal app that runs Stable Diffusion 3.5 (Large by default, Large Turbo, Medium) or FLUX.1 ([dev], [schnell]). It shuts down when idle to save money. |
| Backend | `backend/src/services/photos/`, `backend/src/models/photos/`, `backend/src/api/photo_routes.py` | Writes prompts, calls Modal, and stores photos, verdicts and versions of the brief. |
| Frontend | `frontend/src/app/photos/`, `frontend/src/components/photos/`, `frontend/src/lib/photos.ts`, `frontend/src/app/api/photos/`, `NavLinks.tsx` | The page, its API proxy and its menu link. |
| Script | `scripts/photos.sh` | Deploys, tries, checks or stops the Modal app, and downloads models. |
| Setup | `backend/src/config/settings.py`, `backend/src/container.py`, `backend/src/main.py`, `backend/pyproject.toml`, `backend/uv.lock` | Connects the feature to the backend and adds `modal==1.6.4`. |
| Tests | `backend/tests/services/photos/`, `backend/tests/api/test_photo_routes.py`, `backend/tests/test_invariants.py` | 41 new test functions, and the new settings added to the existing settings check. |
| Docs | `docs/decisions/photos.md`, `imagegen/README.md`, `README.md`, and the root, backend and frontend `CLAUDE.md` files | How it works and why it was built this way. |

**Not done or not known yet**

- The docs say it has never been deployed. Real cost, speed and whether the
  models fit on each GPU are unknown until the first deployment.
- Photos are not attached to drafts or packages yet.
- The built-in brief is for the Positive edition only.

### 1.2 Settings

**Purpose:** make `.env_global` the single place for the Groq, Modal and
photo settings.

- `scripts/init_env.sh` copies them to `backend/.env`. The exception is
  `HF_TOKEN`, which is only used by `scripts/photos.sh`.
- Groq values already in `backend/.env` are kept the first time. After that,
  `.env_global` decides, and an empty value turns the setting off.
- `.env_global.example` and `backend/.env-example` document the new settings.

### 1.3 Four more Groq models as verifier

**Purpose:** see whether another model on Groq's free plan can match
`gpt-oss-120b`. Every model read the same evidence for the same 40 AVeriTeC
claims.

"Confidently wrong" means the model gave a definite verdict that was wrong.
Costs are what the paid plan would charge; these four new runs used the free
plan.

| Model | Run | Correct out of 40 | Confidently wrong | Model time per claim (median) | Paid cost per 100 claims |
|---|---|---:|---:|---:|---:|
| `gpt-oss-120b` | Earlier | **18** | 13 | 3.2 s | $0.066 |
| `gpt-oss-20b` | New | **18** | 15 | 2.1 s | $0.032 |
| `gpt-oss-safeguard-20b` | New | 17 | 13 | 2.8 s | Not recorded |
| `qwen3.8-27b` | New | 16 | 21 | 1.9 s | $0.235 |
| `qwen3.5:9b` (local) | Earlier | 13 | 20 | 109.2 s | Local |
| `allam-2-7b` | New | 12 | 23 | 1.4 s | Not recorded |
| MiniCheck (local) | Earlier | 11 | 9 | 4.7 s | Local |
| `llama3.2:3b` (local) | Earlier | 10 | 27 | 25.8 s | Local |

- **Main result:** `gpt-oss-20b` got as many right as `gpt-oss-120b`, at
  about half the paid price. With only 40 claims, the tie **doesn't prove
  they are equally good**: the difference could be 12.5 points either way
  (95% interval).
- **Against the local 3B:** three of the five hosted models are clearly
  better, meaning the 95% interval excludes zero: `gpt-oss-120b`,
  `gpt-oss-20b` and `gpt-oss-safeguard-20b`.
- **Free-plan limits:** `gpt-oss-safeguard-20b` had 186 of its 379 calls
  refused and had to wait, so it isn't practical on that plan.

**Files**

- `scripts/bench_averitec_verifiers.sh` can now run several Groq models
  without repeating the local ones (`GROQ_ONLY=1`).
- `backend/data/evaluation/experiments/verifier/averitec-balanced.md` has the
  results, and the four new folders in
  `backend/data/evaluation/reports/averitec_dev_balanced/` have the reports.
- `backend/data/evaluation/prices.json` has entries for `allam-2-7b` and
  `gpt-oss-safeguard-20b`, with their prices still blank.

### 1.4 Admission thresholds, second run

**Purpose:** compare the filters that decide which articles are checked with
the editor's own choices. This run used 190 articles, 24 of them picked.

| | Topic minimum | Impact minimum | Picks lost (of 24) | Articles not picked that get through |
|---|---:|---:|---:|---:|
| Today's defaults | 0.35 | 0.30 | 3 | 67% |
| Suggested starting point | 0.30 | 0.25 | 1 | 78% |

The suggestion comes from a rule written before the run: keep at least 95% of
the picks, then let through as few of the other articles as possible. It is
only a starting point for tuning. **The defaults haven't changed.**

**Files:** the results are in
`backend/data/evaluation/experiments/admission/20261126T134657Z/`, and
`backend/data/evaluation/experiments/enrich_cache.jsonl` has 51 new entries.

### 1.5 The `20261104-speed` campaign, closed

**Purpose:** record why the campaign ended. It aimed for 20 seconds per claim
without losing accuracy, but AVeriTeC replaced its benchmark the day after it
opened. Only the baseline ran, and it was never scored. No changes were tried.

**Files:** `campaign.json` and the new `summary.md` in
`backend/data/evaluation/experiments/iterate/20261104-speed/`, plus
`docs/decisions/evaluation.md`.

## 2. On `dev`, not yet on `main`

These 7 commits change 55 files (+4,274/-148 lines). Oldest first:

| Commit | Change | Purpose |
|---|---|---|
| `7f6aab4` | **Groq first** | The app asks Groq first and falls back to the local model when Groq can't answer. Records name the model that answered. Evaluations and scripts still use the model they name. |
| `9196801` | **Admission thresholds, first run** | Adds the test of the filters against the editor's choices. This run had 13 picks, fewer than the 20 needed to suggest a starting point. |
| `59e477b` | **Thesis review and README** | Adds the 25 Nov review, which estimates the mark and what would raise it, and updates the README with the AVeriTeC results. |
| `86bf424` | **Two decisions about the universe** | Outlets' photos are loaded from their own sites and never copied. Unverified WordPress imports keep their names and other entities, so their stories stay connected. |
| `bf71f85` | **Judgements dataset** | Saves every `/discover` judgement in `lake/judgements/`, so it is easy to read, move to another deployment or use as a dataset. Earlier rounds are added at startup. |
| `3de5b52` | **`stack.sh` fix** | On Spanish-language systems, decimal commas made the script refuse to load models even with enough memory. |
| `d741a70` | **Smaller Google Cloud setup** | Deploys only the universe and `/discover` on an 8 GB machine, with Groq as the LLM. Estimated at about $70 a month instead of $130 ($49 instead of $88 with a one-year commitment). |

The Google Cloud setup was checked with a local emulator. A real VM, the real
initial data upload and web search from Google's network have not been tried.

## 3. Fix before committing

### Benchmark conclusions

Three statements in
`backend/data/evaluation/experiments/verifier/averitec-balanced.md`
contradict its own table. **Fix them before using them in the thesis.** The
table in section 1.3 uses the correct figures.

| Line | What it says | What the table shows |
|---:|---|---|
| 231 | Only `allam` has faster model calls than `gpt-oss-20b` among the hosted models | `qwen3.8-27b` is also faster (1.9 s against 2.1 s) |
| 232 | Three of the four hosted models clearly beat the 3B | It is three of **five**. Only two of the four new ones do. |
| 239 | `qwen3.8-27b` has the most confidently wrong answers of any hosted model (21) | `allam-2-7b` has more (23) |

### Docs

- **Outdated:** `docs/decisions/photos.md`, lines 82-84, says `Flux` and
  `variant=`. The code uses `Painter` and `model=`.
- **Missing:** `docs/experiments.md` doesn't include the 26 Nov admission run
  and still says there is no suggested starting point.

### Secrets

A basic pattern search found no API keys or tokens in the changed files. Git
ignores the real settings files: `.env_global`, `backend/.env` and
`frontend/.env.local`.

## 4. Suggested commits

1. **Photos and settings:** sections 1.1 and 1.2, with the fix to
   `docs/decisions/photos.md`.
2. **Groq benchmark:** section 1.3, with the three corrected statements.
3. **Admission run and campaign closure:** sections 1.4 and 1.5, including
   `docs/decisions/evaluation.md` and the update to `docs/experiments.md`.

Run `./scripts/check.sh` before committing: it is this repository's
definition of "done".

This file describes one moment and will go out of date, so decide whether to
commit it or keep it only on this machine.
