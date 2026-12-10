# The universe on demand

The readers' universe on Google Cloud with nothing running between updates
(2026-12-10). Why it is built this way: `docs/decisions/deployment.md`,
"The universe on Google Cloud, not used". **Never applied yet**: written and checked on the
laptop (tests, the static universe in headless Chrome, the search's image run
locally, `terraform validate`); the first real `apply` is where Firebase,
Cloud Run's bucket volume and the Spot VM are proven.

```
reader ──> Firebase Hosting  https://<hosting_site_id>.web.app
             the page, data/articles.json, data/links/<id>.json,
             data/text/<id>.json, images/<file>                 (files)
             /api/map/search, /api/map/for-you ──> Cloud Run, scaled to zero
                                                   src/map_app.py over the
                                                   graph's snapshot (bucket)

Cloud Scheduler (Mondays 07:00) or you ──> starts the updater (Spot VM)
   Neo4j + inference/ + backend on its disk
   scripts/update_app.py --no-start --no-prototype --no-news   (the site's posts, entities, photos)
   snapshot + export_universe.py + the universe built static
   deploys the search's image, the snapshot, the site ──> powers off
```

What it costs, roughly: the updater's 50 GB standard disk (~$2 a month), a few
cents of Spot VM per update, and nothing else within the free quotas (Hosting
10 GB stored and 10 GB sent a month, Cloud Run 2 million requests, Scheduler 3
jobs, the registry's 0.5 GB). Check the Pricing Calculator; set
`billing_account` for a budget e-mail.

## Before you start

- A Google Cloud project with a billing account (Firebase calls it the Blaze
  plan; Cloud Run needs it), `gcloud` signed in (`gcloud auth login` and
  `gcloud auth application-default login`), Terraform 1.6+.
- The code on `repo_ref` (main) and pushed: the VM clones the public
  repository, not this disk.

## Deploy

```bash
cd deploy/universe
cp terraform.tfvars.example terraform.tfvars     # project_id, hosting_site_id
terraform init
```

**1. The buckets first**, so the seed is there before the updater's first boot:

```bash
terraform apply -target=google_storage_bucket.seed -target=google_project_service.apis
```

**2. The seed** (optional, recommended): this laptop's graph, lake and photos,
so the cloud starts from exactly the graph the app shows here, the one
fact-checked post's verdict included. From the repository's root, with the dev
stack's volumes on this machine (it stops Neo4j and the backend while it copies
them):

```bash
./scripts/gcp_seed.sh "$(terraform -chdir=deploy/universe output -raw seed_bucket)"
```

Without it, the first update brings every post of the site in from nothing
(~40 minutes), with the same code and models, so the same entities and topics.

**3. Everything else.** The VM boots at once and runs the first update: it
installs Docker, builds the images, downloads the models (~7 GB) and restores
the seed, so 30-60 minutes; later updates take minutes.

```bash
terraform apply
eval "$(terraform output -raw follow_update)"    # watch it; it powers off at the end
terraform output universe_url
```

## Every day

- **After a publication:** `eval "$(terraform output -raw update_now)"`. Or
  wait for Monday's run.
- **Did it work?** `eval "$(terraform output -raw last_update)"`:
  `deployed`, `stories`, and `siteInStep` (false: a post or photo failed; it is
  tried again next time, the rest was deployed).
- **A change to the code:** push to `repo_ref`; the next update runs it and
  builds the search's image again when the backend changed.

## What can go wrong first

- **firebase-tools signing in as the VM.** It is meant to use the VM's account
  through Application Default Credentials; if the first deploy says it is not
  signed in, that is where to look (the account has `firebasehosting.admin`).
- **An organisation policy that forbids `allUsers`** refuses the public Cloud
  Run binding (api.tf): the search would answer 403 through Hosting.
- **The Spot VM taken back** mid-update: the update ends unfinished, the
  universe keeps the last one, the next start picks up. A Spot machine can also
  be unavailable for a while in a zone; `zone` moves it.
- **The disk filling up** over many code changes (each builds images):
  `docker system prune` over IAP SSH, or a larger `updater_disk_gb`.

Not here: accounts (there is no database for them; For you keeps what a reader
follows in their browser), the newsroom, `/discover`, the news the pipeline
proposes, any language model. `deploy/gcp/` is the always-on VM for those.
