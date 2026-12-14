# Deployment: Google Cloud, the production stack, and how it is watched

> Read this before touching `docker/docker-compose*.yml`, `docker/caddy/`,
> `docker/frontend.Dockerfile`, `docker/searxng/settings.yml`,
> `deploy/gcp/`, `backend/src/services/{health,run_metrics,log_format}.py`,
> the API key (`require_storage_key`), or choosing or resizing the server.

Until 2026-10-01 the backend container had come up healthy and served
requests, but no analysis had ever run inside it. Everything below starts
from that first run and the measurements taken around it, not from the
compose files' own comments.

## Where each piece stands

| | How it was checked | Result |
|---|---|---|
| Dev stack (`docker-compose.yml`) | A full analysis inside the backend container, 2026-10-01 | Works: 75 s, 4 claims, lake and graph written |
| Production stack (`+ docker-compose.prod.yml`) | Booted on the dev machine, same article, LLM on CPU in its container | Works after one fix (the LLM timeouts below): 184 s, 4 real verdicts |
| Google Cloud infrastructure (`deploy/gcp/`) | `./scripts/check.sh gcp`: applied to Floci, a local Google Cloud emulator | 32 resources apply, the VM's `.env` renders from the secrets they hold (the site password opens the rendered hash), a second plan is empty, destroy is clean |
| The frontend image (`docker/frontend.Dockerfile`) | Built, then run against a stub API, 2026-10-02 | Builds in 1m19s, 259 MB; every `/api/*` route is dynamic (nothing calls the API at build time); the key reached the API from every proxy tried; runs as `node` |
| The front door (`docker/caddy/Caddyfile`) | `caddy:2.10.2` in front of that frontend and the stub, both modes, 2026-10-02 | Without a domain: `/healthz` only, all else 404. With TLS (Caddy's internal CA on `localhost` standing in for a domain): HTTP redirected, `/healthz` open, the UI 401 without the password and served with it, no API path forwarded |
| The public reader (`@reader` in the Caddyfile) | `caddy:2.10.2` in front of a stub frontend, both modes, 2026-10-04 | Without a domain: `/reader`, `/reader/<id>`, `/api/reader/*`, `/_next/static/*` and the favicon 200, every other UI path 404. With TLS: the same five open without the password; `/`, `/evaluation`, `/api/evaluation`, `/live` 401 without it and 200 with it |
| The universe's door (`docker/caddy.Dockerfile`, its Caddyfile block) | The image built, run in front of the dev stack's backend, 2026-11-26 | The page, its bundle (immutable cache), the map (223 KB, 66 KB gzipped), names, search and a photo 200; `/api/account/me` 401; `/api/storage/*`, `/api/ingest/*` 404; the newsroom's site unchanged. An empty address breaks the whole Caddyfile, so it never is one |
| The lite stack (`docker-compose.lite.yml`) | `docker compose config`, and `./scripts/check.sh gcp` with `stack = "lite"`, 2026-11-26 | Starts backend, caddy, frontend, inference, neo4j and searxng; caps add up to 7.1 GiB; 38 resources apply to Floci, the `.env` renders with Groq's key and the universe's address, the full stack still plans |
| The seed (`scripts/gcp_seed.sh`, `bootstrap.sh` `seed`) | On scratch volumes and against Floci's Cloud Storage, 2026-11-26 | A dump loads into a fresh volume and opens under another password (25 of 25 nodes); the backend's record without its cache or `users.db`; the download by the VM's REST call. Not yet run on the real data or a real VM |
| A real Google Cloud deploy | - | **Not done.** Needs a project with billing: "The first deploy: the universe and /discover" below |
| The universe on the site (`wordpress/`, `.github/workflows/universe.yml`) | `./scripts/check.sh wordpress`, the real universe on a test WordPress, the runner's script rehearsed, 2026-12-10 | Works there; not installed on the site, the workflow never run on GitHub: "The universe on the site" below |

## The stack, measured (2026-10-01)

**Dev:** Yale e360's "At Least 124 Environmental Defenders Killed", forced
past the cache. Scraped, enriched, admitted, 4 claims checked against
20-22 web results each, lake and Neo4j written, 75 s. The LLM was the
host's Ollama, partly on the laptop's GPU (17-29 s per claim).

**Production, the same article:** the LLM in its own container, CPU only.
The first run took 165 s and **3 of 4 claims came back `UNVERIFIED` -
"LLM provider was unreachable"**: the dev defaults sent all four claims at
Ollama at once (`LLM_MAX_CONCURRENCY=2` plus a slot per claim on Ollama's
side), each took 90-103 s sharing the same cores, and `LLM_TIMEOUT=30`
cut them off twice. On any CPU server most verdicts would have been
errors dressed as verdicts. The production file now sets
`LLM_MAX_CONCURRENCY=1`, `LLM_TIMEOUT=180` and `OLLAMA_NUM_PARALLEL=1`;
re-run, every claim got a verdict, each LLM call taking 31-53 s in turn,
184 s in all. (The verdicts themselves differed from the GPU run's on the
same article - FALSE where the GPU run said TRUE, for a claim the
hand-labelled set has as TRUE, fact027. Temperature is 0, so that is the
3B model and slightly different evidence between runs: what the
evaluation harness measures, not a deployment fault.)

Memory, from each container's cgroup (`memory.peak`, `memory.stat`,
`memory.events`) over those runs and a Chromium extraction:

| Container | Working set (anon) | With file cache | Prod cap |
|---|---|---|---|
| `inference` | 1.4-2.1 GiB | 3.8-4.9 GiB | 6g |
| `ollama` (`llama3.2:3b` Q4_K_M, 4096 ctx, one slot) | 3.2 GiB | 3.5 GiB | 4g |
| `neo4j` | 0.8 GiB | 1.0-1.1 GiB (hit the dev cap 120 times) | 1.5g |
| `backend` | 0.23 GiB with Chromium, 0.08 without | 0.4-0.5 GiB (hit the dev cap 10,276 times) | 1g |
| `searxng` | 0.1 GiB | 0.2 GiB | 256m |
| `frontend` (2026-10-02, against a stub API) | 35 MiB idle, 121 MiB peak RSS over ~480 requests | - | 256m |
| `caddy` (Google Cloud only) | - | - | 128m |

No container was OOM-killed. "Hit the cap" is the kernel reclaiming file
cache (Neo4j's page cache, Qdrant's storage, the lake) to stay under it:
slower, not broken, and growing with the corpus - hence the higher prod
caps. **~9.6 GiB were resident across the production stack**, which is
the whole sizing argument: 16 GB, not 8.

**CPU:** the LLM dominates. Forced onto the CPU with a 2,807-token prompt
(a claim and five passages): 52 s at 4 threads, 42 s at 8. A four-claim
article spends ~3 minutes in the LLM. Fine for ingestion and a demo;
slow for anyone watching the Live screen.

**Disk:** images ~9 GB, the model cache 7.4 GB, the LLM 2 GB, the graph
0.5 GB, the lake a few MB so far. The VM's disk is 60 GB.

## Where it runs: one Compute Engine VM

**Google Cloud is the target** - the project's final deliverable. The
stack runs there exactly as it runs anywhere: the same three compose
files on one VM. Google Cloud supplies what is around it.

**Not Cloud Run, not GKE.** The stack is stateful in ways a
request-scoped container is not: Qdrant's local storage takes a file
lock, `JobStore` is in memory and single-process, analyses run in
background threads after the response, and inference plus the LLM want
~6 GiB resident and warm. On Cloud Run each of those becomes a redesign
(a managed vector DB, a job queue, always-on instances paying for idle
CPU), for no user who needs scale-to-zero. Neo4j has no place there at
all. A VM keeps every measurement above valid.

**Machine: `e2-standard-4`** (4 vCPU, 16 GB) in `europe-southwest1`
(Madrid). ~$115/month on demand, ~$73 with a one-year commitment
(September 2026 list prices); Google Cloud's $300 free trial covers about
two and a half months. 16 GB is the measured floor, and the E2 family's
4-vCPU shape is the cheapest 16 GB Google sells with enough cores for the
LLM. Spot VMs cost a fraction, but can be stopped at any time,
mid-analysis.

The same compose stack would run on a Hetzner CX43 (8 vCPU, 16 GB, ~€16
a month) - seven times cheaper, and what this document recommended
before Google Cloud was chosen. Nothing in `docker/` depends on Google;
only `deploy/gcp/` does.

### What `deploy/gcp/` creates

Terraform, `~> 7.36` of the Google provider:

- **APIs** enabled (Compute, Secret Manager, IAM, Logging, Monitoring),
  never disabled on destroy.
- **A service account for the VM**: reads its four secrets, writes logs
  and metrics, nothing else. Not the default compute account, which is
  Editor on the project.
- **Four secrets in Secret Manager** - the Neo4j password, SearXNG's
  secret, the API key, and the bcrypt hash of the site's password -
  generated by Terraform, so nobody types or commits one. The site's
  password itself never leaves the state (`terraform output -raw
  site_password`). All of them are in the Terraform state:
  `deploy/gcp/.gitignore` keeps it out of git; a GCS backend is the next
  step if more than one person deploys.
- **Network:** a custom-mode VPC of its own (the project's `default`
  network opens SSH and RDP to the internet), 80/443 open for Caddy, SSH
  only from Identity-Aware Proxy's range, a static IP.
- **The VM**, Debian 12, 60 GB `pd-balanced`, OS Login. Its startup
  script only clones the repository at `repo_ref`
  and runs `deploy/gcp/vm/bootstrap.sh`, so what the VM does is reviewed
  and versioned with the code. On every boot the bootstrap installs Docker
  and the Ops Agent if missing, renders `backend/.env` from
  `.env-example` plus the secrets (Secret Manager's REST API, the VM's own
  token), and runs `docker compose -p inspiring-news` with all three
  files. **A deploy is "push, then reset the VM".**
- **Backups:** a daily snapshot schedule on the disk, kept 7 days. It
  holds every volume: the lake and Qdrant's corpus (the record), the
  graph (rebuildable), the model caches.
- **Alerts**, only with `alert_email` set: an uptime check on `/healthz`
  every 5 minutes, and a PromQL alert when over half of the last hour's
  web searches came back empty or failed - the failure that otherwise
  looks like a verdict.

`docker-compose.gcp.yml` adds one service: **Caddy**, the only container
on 80/443. It forwards `/healthz` to the API and, with `domain` set, the
site to the frontend - over HTTPS, with a certificate it renews itself,
behind a password. Without a domain only `/healthz` answers. "The front
door", below, has why.

**Logs and metrics on Google Cloud:** Docker keeps its rotated json-file
logs; the **Ops Agent** (`deploy/gcp/vm/ops-agent.yaml`) reads them,
unwraps Docker's envelope, parses the backend's JSON lines so `phase`,
`step_seconds`, `total_seconds`, `job` and `url` are fields in Cloud
Logging, and scrapes `/metrics` into Cloud Monitoring's managed
Prometheus, which the search alert queries. Not Docker's `gcplogs` driver:
it ships each line as a string, losing exactly the fields that make the
JSON worth having.

### Where the frontend runs: on the VM, beside the API (2026-10-02)

The frontend is a container in `docker-compose.prod.yml`, built by
`docker/frontend.Dockerfile` (Next's standalone server on Node 22, 259
MB). Like the API it is published on the VM's loopback only, and reached
from outside through Caddy. It calls the API at `http://backend:8000`
across the compose network, sending `STORAGE_API_KEY` from the same
variable the backend reads.

**Rejected: Cloud Run.** The frontend is stateless, which is what Cloud
Run is for, and this document leaned that way until the choice was made.
On the evidence it costs more than it gives:

- **It would have to reach an API that listens on loopback.** From Cloud
  Run that means Direct VPC egress or a Serverless VPC Access connector,
  the API published on the VM's subnet address instead of `127.0.0.1`,
  and a firewall rule for it - the one place in the design where port
  8000 would leave the machine. On the VM it is a hop across the compose
  network.
- **A custom domain in Madrid needs a load balancer.** Cloud Run's domain
  mappings are not offered in `europe-southwest1`, and are Preview
  everywhere, "not recommended for production services" (Google's Cloud
  Run documentation, read 2026-10-02). What it names instead is a global
  external Application Load Balancer - a forwarding rule billed by the
  hour whether anyone visits - or Firebase Hosting in front. The VM
  already has Caddy, a static IP and 80/443 open: HTTPS there is one
  variable.
- **A second deploy path**: an image registry, a push and a deploy per
  release, beside "push, then reset the VM", which builds the frontend
  with everything else.
- **Nothing to scale.** The users are the authors and a few reviewers,
  and every page waits on the same VM's API anyway: a frontend scaling
  on its own would queue behind the same CPU. Scale to zero, and a
  frontend that stays up while the VM restarts, are worth nothing while
  the API it shows is on that VM.
- **It is cheap where it is.** 35 MiB idle, 121 MiB at peak; the 256m
  cap is under 2% of the 16 GB the stack was sized for.

### The front door

**The reader view is public** (2026-10-04): `/reader`, `/reader/<id>`, their
proxies under `/api/reader/`, the static bundles under `/_next/static/`
and the favicon are served to anyone, on plain HTTP too when there is no
domain. Safe because each proxy reaches only the backend's `/reader` routes,
which are open by design (`OPEN_ENDPOINTS`): publishable articles, their lead
and the checks behind them, and since 2026-10-15 the newsroom's published
originals (`/reader/stories`, whose article page reads the backend from the
server rather than through a proxy; `docs/decisions/writing.md`); and the bundles hold no key, which is read on the
server. Every other page still asks for the password. On a reader page the
nav links to operator pages do not prefetch, or each visit would send nine
requests that answer 401. `test_only_the_reader_view_is_served_without_the_password`
holds the exact list: a path added there skips the password.

Three rules, held by `backend/tests/test_deployment_config.py` and
`backend/tests/api/test_api_key.py`:

1. **The API takes a key on everything but `/healthz`, `/metrics` and
   polling a job by id** (`STORAGE_API_KEY`, sent as `X-API-Key`). Until
   2026-10-02 the analysis endpoints were open on purpose - "the key
   guards stored content, not the ability to run an analysis" - which held
   while only a browser on the same machine could reach them. Behind a
   public site, one `POST /analyze/jobs` is minutes of the server's CPU
   and a request to an arbitrary site, and `/enrich` and `/verify-claim`
   can start Chromium. A new route is closed unless `OPEN_ENDPOINTS` says,
   with a reason, that it may be open. `/metrics` is open on the API but
   not forwarded: the Ops Agent scrapes it on loopback.
2. **The site takes a password** (user `editor`, Caddy's `basic_auth`).
   The key alone protects nothing once the frontend is public: its server
   routes attach the key to every call they forward, so an open frontend
   is the API with the key already in it - the Cypher console, ingestion,
   an analysis per click. The key stops anyone calling the API directly;
   the password stops anyone calling it through the frontend. Terraform
   generates the password, and only its bcrypt hash reaches Secret
   Manager, the VM and Caddy. The hash is `random_password`'s
   `bcrypt_hash`, kept in the state: Terraform's `bcrypt()` function
   salts anew on every plan, and the secret would never stop changing.
3. **The site only over HTTPS.** Basic auth sends the password with every
   request, so Caddy hands the frontend only requests that arrived over
   TLS (`@https protocol https`).

With `domain` set, Caddy gets a Let's Encrypt certificate for it,
redirects HTTP to HTTPS and serves the site. **Without a domain the
fallback is closed, not cleartext:** Caddy listens on `:80` and answers
`/healthz` alone; every other path is a 404 that says where the site is.
The site is then reached through an IAP tunnel to the VM's loopback
(`terraform output ui_tunnel`: the UI on `127.0.0.1:3000`, the API on
`127.0.0.1:8000`), which takes a Google login with SSH rights on the
project and no password of ours. The tunnel works with a domain too - it
is the way to the API, which Caddy never forwards.

Two details found on the way, both checked now:

- **The hash in `backend/.env` is single-quoted.** It is `$2a$10$...`,
  and compose reads each unquoted `$word` as a variable: tried on
  2026-10-02, Caddy received `$2a$10`, which no password matches.
  `./scripts/check.sh gcp` checks that the merged config hands Caddy the
  hash intact, and that the hash the VM renders accepts the password
  Terraform outputs.
- **Shell scripts are LF** (`.gitattributes`). With Git for Windows'
  `core.autocrlf=true` they were checked out CRLF: the Floci check died
  on `$'\r': command not found`, and the VM's startup script, rendered
  by `terraform apply` from such a checkout, would have died on its first
  line. `vm.tf` strips CRs from it as well, for a checkout made before
  the rule.

### The first real deploy, step by step

Not done yet: it needs a project with billing. Everything up to the VM's
first boot has been applied to Floci; nothing after it has run anywhere
but the dev machine.

**Before you start**

- A Google Cloud project with billing, on which you are Owner: Terraform
  enables APIs, creates a service account and grants it roles.
- `gcloud`, and Terraform 1.6 or later (or the `hashicorp/terraform:1.16`
  image the Floci check uses).
- **The VM runs what is on GitHub, not what is on your disk:** it clones
  `repo_url` at `repo_ref` (`main` by default). Merge and push first.
- From a Windows checkout, `git ls-files --eol deploy/gcp scripts` should
  show `w/lf` on every line (see "The front door"). `vm.tf` copes with a
  CRLF template, but the habit is cheaper than the diagnosis.
- Optional: a domain whose DNS you control. Without one only `/healthz`
  is public, and the site is reached through the tunnel.

**1. Credentials and variables**

```bash
gcloud auth login
gcloud auth application-default login      # what Terraform uses
gcloud config set project <project-id>

cd deploy/gcp
cp terraform.tfvars.example terraform.tfvars   # project_id; alert_email; domain
terraform init
```

**2. With a domain: the address first, then DNS.** Caddy asks for the
certificate as soon as it starts, about a minute into the boot, and Let's
Encrypt refuses a name that does not resolve to the VM yet. Caddy retries
with backoff, but repeated failures count against the CA's limits.

```bash
terraform apply -target=google_project_service.apis -target=google_compute_address.vm
terraform output external_ip                 # an A record: <domain> -> this address
dig +short <domain>                          # repeat until it prints external_ip
```

**3. Apply**

```bash
terraform plan        # 32 to add (26 after step 2); 4 more with alert_email (a channel, the uptime check, two alerts)
terraform apply
```

The VM boots as soon as it exists. The secrets are created before it
(`depends_on`), but the grant that lets it read them can take a minute to
propagate.

**4. Follow the first boot** (20-30 minutes: the images build, ~10 GB of
models download):

```bash
eval "$(terraform output -raw follow_first_boot)"   # eval: the command carries its own quotes
```

The journal of `google-startup-scripts`, each line prefixed by the
startup-script runner. What the bootstrap prints, in order:

```
[bootstrap] installing Docker Engine and the compose plugin
[bootstrap] installing the Ops Agent
[bootstrap] rendering backend/.env from Secret Manager
[bootstrap] starting the stack (the first boot builds the images and downloads ~10GB of models)
  ... compose: image pulls, three builds, then a long quiet wait: the
      backend starts only once inference is healthy (up to 15 minutes)
SERVICE    STATUS
backend    Up ... (healthy)
caddy      Up ...
frontend   Up ... (healthy)
...
[bootstrap] site: https://<domain>/ (user editor, 'terraform output -raw site_password'); health: https://<domain>/healthz
[bootstrap] done
```

Without a domain the `site:` line reads `no domain: only
http://<external_ip>/healthz and /reader are public; the rest of the UI is
behind 'terraform output ui_tunnel'`. `install_*` print nothing on a later boot: they are skipped
once installed. **If it stops after `rendering backend/.env`** with a
curl 403, the VM could not read its secrets yet: reset it (`gcloud
compute instances reset inspiring-news --zone europe-southwest1-a`) and
the next boot renders again. The certificate, on the VM (`eval
"$(terraform output -raw ssh)"`): `sudo docker logs inspiring-news-caddy-1
2>&1 | grep -i certificate` should show it obtained. These commands use
the default `name` and `zone`; `terraform output ssh` prints yours.

**5. Search from the VM's address, before anything else** (the reason is
the next section):

```bash
gcloud compute ssh inspiring-news --zone europe-southwest1-a --tunnel-through-iap --command \
  "sudo docker exec inspiring-news-backend-1 curl -s 'http://searxng:8080/search?q=coral+reef+restoration&format=json'" \
  | python3 -c "import json, sys; d = json.load(sys.stdin); print(len(d['results']), 'results'); print('unresponsive:', d['unresponsive_engines'])"
```

Try two or three queries, one in Spanish. Tens of results with a few
engines unresponsive is a working search. **Zero results with Google,
Bing, Brave and the rest listed as unresponsive (CAPTCHA, too many
requests, access denied) means stop**: every claim would come back
`UNVERIFIED` with `searchUnavailable`, which looks like a verdict. The
fix is an engine with an API key (`docs/decisions/retrieval.md`, "What
would fix it", item 1), not another VM.

**6. Health**

```bash
curl -s https://<domain>/healthz                               # with a domain
curl -s http://$(terraform output -raw external_ip)/healthz    # without
```

200 with every dependency `ok`, or 503 naming the one that is not. The
LLM failing in the first minutes is its model still being pulled.

**7. The tunnel, the key, and the smoke test.** In a terminal of its own,
left open:

```bash
eval "$(terraform output -raw ui_tunnel)"
```

Then, from another:

```bash
KEY="$(terraform output -raw storage_api_key)"
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8000/analyze/jobs   # 401: the key is on
scripts/smoke.sh http://127.0.0.1:8000 "$KEY"            # add --claim for one real claim, ~1 min
```

With a domain, also: `https://<domain>/` asks for a password (user
`editor`, `terraform output -raw site_password`), and `http://<domain>/`
redirects to it.

**8. One analysis.** In the site (or `http://127.0.0.1:3000` through the
tunnel), the article the stack was measured with locally: Yale e360's
"At Least 124 Environmental Defenders Killed", forced past the cache. Or
through the tunnel:

```bash
curl -s -X POST -H "X-API-Key: $KEY" -H 'Content-Type: application/json' \
  -d '{"url": "<article-url>", "forceRefresh": true}' http://127.0.0.1:8000/analyze/jobs   # {"jobId": ...}
curl -s http://127.0.0.1:8000/analyze/jobs/<jobId>        # poll until status is done
```

Expect about three minutes for four claims (184 s on the dev machine's
CPU). It worked if every claim has a verdict, none says "LLM provider was
unreachable", none is `searchUnavailable`, and `/live` showed sources for
each.

**9. Write it down.** The boot's duration, the search counts, the
analysis's time and verdicts, `sudo docker stats --no-stream` on the VM:
into "Where each piece stands" above, and the roadmap's Phase 3 item.

`terraform destroy` removes everything but the APIs and the disk's
snapshots (`KEEP_AUTO_SNAPSHOTS`).

### The open risk: search from a datacenter IP

SearXNG scrapes Google, Bing, Brave and the rest from the VM's own
address, and cloud ranges - Google's included - are what search engines
CAPTCHA first. The engine list in `docker/searxng/settings.yml` was
measured from a home connection. **On a new VM, ask SearXNG before
anything else**: the source probe on `/scraper`, or from the VM, `docker
compose -p inspiring-news exec backend curl -s
'http://searxng:8080/search?q=...&format=json'`, and read
`unresponsive_engines`. If the web engines all refuse, every claim comes
back `UNVERIFIED` (`searchUnavailable`) and the search alert fires. The
fix is then an engine with an API key (`docs/decisions/retrieval.md`,
"What would fix it", item 1), not a different VM.

## The smoke and load tests (2026-12-01)

Step 33 of the plan, on the production compose files on the dev laptop.
**Not on a VM, and not the whole production stack.**

**Never start `docker-compose.prod.yml` beside the dev stack as the runbook
writes it.** Both are the compose project `docker`, so it replaces the dev
containers and uses their volumes: the load test would have stored its
articles in the real lake and graph. These runs used another project
(`-p inspiring-smoke`), its own data and graphs, and ports 18000 and 13000.
What differed from production:

- **The LLM was the host's Ollama.** `ollama/ollama:0.35.0` is a 3.75 GB
  download before it is unpacked, and the root disk had 14 GB free. So
  production's own Ollama container and its model pull were **not tested**.
- Groq was off, and the models' cache was the dev stack's volume.

**Smoke test** (`scripts/smoke.sh <url> <key> --claim`): 8 of 8 checks, with
one real claim judged TRUE from 5 sources, in 1 min 34 s. The frontend
answered `/reader` and `/robots.txt`, and `/universe` was a 404, as a
stack that does not serve it should answer.

**Load test** (`scripts/load_test_analyze.py`, 4 analyses at once): 4 of 4
succeeded and all 15 selected claims were checked, in 22 to 27 minutes an
article (`docs/decisions/concurrency.md`, "Load test"). Memory once it had
ended, of each cap:

| Service | Memory | Cap |
|---|---|---|
| `inference` | 3.99 GiB | 6 GiB |
| `neo4j` | 943 MiB | 1.5 GiB |
| `neo4j-devastating` | 798 MiB | 1.5 GiB |
| `backend` | 521 MiB | 1 GiB |
| `searxng` | 214 MiB | 256 MiB, the closest |
| `frontend` | 32 MiB | 256 MiB |

The peaks during the run were not recorded. The load script could not have
passed here before that day: it sent no API key, and production refuses an
analysis without one.

**Left:** the same on a VM, with the Ollama container, and sustained load
on `/analyze/jobs`.

## The universe on the site (2026-12-10)

Asked for by the author the same day as the design below, with one rule: "as
little cost as possible". So the universe is **not deployed anywhere of its
own**: it is plain files on the WordPress site the newsroom already pays for,
and the work of updating it happens after each publication on a machine that
exists only for that run. **$0 a month.** Built and checked on the laptop
against a WordPress of its own in Docker; **not yet installed on
inspiringnews.ai, and the workflow has never run on GitHub** (it needs `main`
and the secrets). The runbook is `wordpress/README.md`.

```
a post published, changed or taken down on WordPress
  -> the plugin (wordpress/inspiring-news-universe/), 2 min later, one call for several changes:
     POST api.github.com/.../actions/workflows/universe.yml/dispatches, a fine-grained token
  -> GitHub's runner (free for a public repository), also daily at 05:23 UTC:
       publish_universe.py --check: the site's posts and the code against the release it shows
         unchanged -> stops, in seconds
       scripts/universe_ci.sh: Neo4j, inference/, the backend, from the last run's state (actions/cache)
       update_app.sh --no-start --no-prototype --no-news; step 7, publish_universe.py:
         export_universe.py (the backend's own answers + data/search.json), astro build --base <release>
         -> the plugin's REST API, an administrator's application password:
            the new photos into images/, the release zip unpacked beside the others, made current at once
  -> the page with [inspiring_news_universe]: a frame opening /wp-json/inspiring-universe/v1/open,
     which sends it to the current release; search and For you answered in the browser
```

**Why the browser answers search and For you.** They were the only reason
for a server: everything else a reader sees is the same for every reader
until the next publication. Over the graph the backend's search has no
embeddings either (`semantic: "skipped"`), and For you's "meaning" part is
none, so both are arithmetic over what the map already holds. `GET
/map/offline` exports the backend's `SearchContext` (each story's folded
title words, names, topics, claim and source numbers, never a claim's text or
a URL), and `universe/src/scripts/offline.ts` is `search.py`, `for_you.py` and
`walk.py` ported line for line: Python's `round()` on the exact binary value,
CPython 3.12's compensated `sum()`, numpy's pairwise sum, `bincount`, string
order by code point. `backend/tests/services/news_map/test_offline.py` runs
both over 48 made-up stories (accents, shared claims, no dates, close
times), 25 searches and 6 readers and requires the same answers; changing the
walk's restart by 1% fails it.

**Why releases, and `/open`.** Each publication is a folder of its own
(`releases/<time>-<content hash>/`), so a reader mid-visit never mixes two,
nothing needs a cache rule, and the plugin keeps three. The page's frame opens
`/open`, which redirects to the current one with `no-store`: a page held by a
cache plugin or a CDN never points at a release since removed. Photos are one
folder every release shares (only new ones are sent; ones no kept release
shows are removed), so a release is ~1.3 MB.

**The photos are the site's own files (2026-12-14).** Asked for by the author
before the first publication, "in order to save space": every photo the
universe shows is a post's photo, already in the site's uploads at the sizes
WordPress made, so copies of them were the same pictures twice. Measured that
day, the site's files are WebP and weigh what the copies weigh (median 6, 44
and 86 KB for the thumbnail, the 768 px size and the original, against 6, 43
and 85). So the photos' manifest keeps each size's address on the site
(`scripts/wordpress_images.py`), `publish_universe.py`'s `site_photos` maps
each copy to the site's file of the same size, and the export names that
address in the map and the links where it named `/images/<file>`; only a
copy the site has no file for is still sent. WordPress makes no 480 px size,
so the hover card and the selected photo show the 768 px one (44 KB, not 16).
On the 157 posts of that day: 1,422 of the map's photos at the site, 2 files
(29 KB) sent instead of ~62 MB, and all 1,067 addresses answered 200. The
photos are plain `<img>`, never a WebGL texture, so where they come from needs
no CORS. `--send-photos` sends copies as before. The app on the laptop and the
prototype keep their copies (`MAP_IMAGES_DIR`): only the site's release points.

**Why the plugin is careful.** A release's scripts run on the site's own
origin: whoever can send one can act as any visitor, an administrator
included. So only an administrator's application password is accepted
(`manage_options`), and a release can only hold the page's kinds of file
(no `.php`, no hidden file such as `.htaccess`, no path out of its folder,
unpacked into a staging folder and renamed into place), a photo only the image
its name says. The publisher refuses to follow a redirect, which would carry
the password to wherever it points. The universe has its own pair of settings
(`UNIVERSE_WORDPRESS_USER`, `UNIVERSE_WORDPRESS_APP_PASSWORD`) so the drafts'
`WORDPRESS_USER` can stay an editor.

**What it does not have.** Accounts (For you keeps what a reader follows in
their browser), search by meaning, and links to the newsroom's reader pages.
Since 2026-12-14 no For you either, nor a verdict, on the laptop or the site:
the browser answers the search alone, and a story's text is its first
paragraph (news-map.md, "The site's own universe"); the plugin is 1.1.0.
**A graph built on GitHub holds the posts unchecked**: a verdict from an
analysis on the laptop (one post's FALSE on 10 Dec) is not in it, so the
laptop and GitHub should not both publish.

**Measured on 10 Dec.**

- In the browser against the live backend over the dev graph (206 stories,
  its list of 2 Dec): 22 of 22 searches and 5 of 5 For you lists identical,
  reasons included.
- The real universe published to a test WordPress (`wordpress:6-php8.2`):
  export 3.5 s, 1,512 photos (66.8 MB) sent once, a release of 1.3 MB; a second
  publish of the same sends nothing; the page in headless Chrome draws all 206,
  loads the photos from the shared folder, searches, and asks no server but for
  files.
- `./scripts/check.sh wordpress` (`scripts/e2e_wordpress.py`, 34 checks): the
  plugin's refusals, publishing, the page, the call to GitHub against a stub
  (nothing without a token or for a draft, two posts one call, the token, the
  branch, taking a post down calls again), three releases kept, an orphan
  photo removed, uninstalling removes everything.
- `scripts/universe_ci.sh` rehearsed in a fresh copy of the working tree on the
  laptop (other ports, beside the dev stack), reading the real site:
  from nothing, the site's 156 posts brought in (0 failed) in 37 minutes
  (start 71 s, the photos 190 s, the posts 1,929 s), the app showing exactly
  what the site publishes; that universe published to the test WordPress in
  7 s (112 new photos, a 1.1 MB release), and on that graph too 22 of 22
  searches and 5 of 5 For you lists identical in the browser. Stopped (nothing
  left running, every file the runner's: 0.6 GB of state, Neo4j 519 MB of
  it), started again from it: 21 s; an update with nothing new 17-27 s; a
  second publish sent nothing. It found two things, both fixed: the update
  needs the backend's Pillow (`update_app.sh`, not the runner's `python3`),
  and the search file carried the index's version, made of files'
  timestamps, so every update had been a new release.
- The site publishes 156 posts on 10 Dec; the dev stack's `site.json` (2 Dec)
  still lists 206, and its next `update_app.sh` stops to ask for
  `--allow-removals` (over 10% gone).
- The workflow: `actionlint` and `shellcheck` clean. Never run on GitHub.

**Not proven until it runs there:** GitHub's runner (Ubuntu 24.04, 4 CPUs,
16 GB) holding the three models and Neo4j; the cache's size and eviction (an
entry unused for 7 days is evicted, and the daily run that finds nothing to do
does not touch it: a later run then starts from nothing, slower, same result);
the real site's PHP upload limits, its zip extension, and a security plugin
that may turn application passwords off or close the REST API to visitors.

## The universe on Google Cloud, not used (2026-12-10)

**Superseded the same day by "The universe on the site"**, above: this
design costs about $2 a month, that one nothing. Its files are kept, unused,
until the author decides whether to delete them (`deploy/universe/`,
`src/services/news_map/snapshot.py`, `src/map_app.py`,
`docker/universe-api.Dockerfile`, `docker/docker-compose.updater.yml`, their
tests). What follows is how it was meant to work.

Asked for by the author: deploy **only the universe**, always reachable; its
data brought up to date when the site publishes, or once a week; the
extraction of entities **on demand** on a Spot machine; "just the metadata
used", no embeddings in the deployed app, and "the minimum things needed".
Built and checked on the laptop; **never applied**. The runbook is
`deploy/universe/README.md`.

```
reader -> Firebase Hosting (free quota): the universe built static, and files
          exported from the backend's own answers:
            data/articles.json, data/links/<id>.json, data/text/<id>.json, images/<file>
          /api/map/search, /api/map/for-you -> Cloud Run, scaled to zero:
            src/map_app.py over the graph's snapshot (a JSON file in a bucket)

Cloud Scheduler, Mondays 07:00 Madrid (or a person) -> starts the updater:
  a Spot e2-standard-2, stopped between updates, 50 GB pd-standard
  Neo4j + inference/ + backend (docker/docker-compose.updater.yml)
  scripts/update_app.py --no-start --no-prototype --no-news
  snapshot + scripts/export_universe.py + the universe built static
  deploys the search's image (if the code changed), the snapshot, the site
  -> a report in the seed bucket, and it powers off
```

**Why no database in the cloud.** The universe reads the graph through one
Cypher query (`GraphMapIndex.ARTICLES`) every 30 s at most and computes
everything else in memory: the map, each story's links and web, the search,
For you. Between two publications that query always returns the same rows.
So the cloud keeps the rows, not the database: `src/services/news_map/
snapshot.py` writes them once per update (only the shown stories' rows, posts
without their text and sources: 206 rows, 0.92 MB on 10 Dec), and
`SnapshotGraph` answers that one query from the file, so `GraphMapIndex`
runs unchanged over it (`MAP_SOURCE=snapshot`). Neo4j, Qdrant and the
lake stay on the updater's disk. A managed graph or Cloud SQL would cost
more each month than everything here does in a year, to answer a query whose
answer changes once a week.

**Why files, and Cloud Run only for two routes.** Everything a reader reads
without typing is the same for every reader until the next update: it is
exported as files (`scripts/export_universe.py`, the backend's exact
bytes) and served by Hosting's CDN. Only search and For you take a reader's
input; they are rewritten to Cloud Run, which runs `src/map_app.py` (the map
routes and `/healthz`, nothing else: no accounts, no `/docs`, no
`/metrics`) and costs nothing while nobody types. The universe knows which it
is by `PUBLIC_UNIVERSE_STATIC=1` at build time (`universe/src/scripts/data.ts`).

**What the deployed universe does not have.** Accounts: there is no database
to keep them, and Cloud Run's disk is gone with each instance. The account
button is hidden; For you keeps what a reader follows in their browser, as it
does signed out. No language model, no embeddings, no SearXNG. Topics are
still placed by the embedding model, on the updater, as on the laptop; the
vectors never leave it.

**Measured on 10 Dec, against the dev stack's graph (206 site posts).**

- The universe built from the snapshot against the running backend: the map
  document identical, each of the 206 stories' links identical, 9 of 9
  searches, For you identical. The search's image run on that snapshot: 8 of
  8 searches identical to the backend's, 175 MiB in memory (Cloud Run gets
  512 MiB), 679 MB on disk.
- The export: 3.5 s, 3.9 MB of data and 1,512 photos (67 MB, only the sizes
  the map names).
- `backend/tests/services/news_map/test_snapshot.py` holds the snapshot to the
  graph (the same documents, links, search and For you, a new snapshot picked
  up, a broken one refused), `backend/tests/test_universe_deployment.py` the
  deployment's files, `./scripts/check.sh universe-e2e` the static universe in
  headless Chrome (the map from `/data/articles.json`, never `/api`).
- `terraform validate` passes (providers 7.x).

**What it costs, estimated, `europe-west1`.** The stopped VM's 50 GB
standard disk, about **$2 a month**, is nearly all of it. A Spot e2-standard-2
is a few cents an hour, an update minutes after the first. The seed (~1 GB:
the graph 0.5, the photos 0.4) and the snapshots are cents. Hosting's free
quota (10 GB stored, about 360 MB a day sent) holds a few hundred visits a
day before anything is billed; Cloud Run's (2 million requests) and
Scheduler's (3 jobs) are not approached. A billing budget alert is in the
Terraform (`billing_account`). Check the Pricing Calculator before relying on
any of it.

**Not proven until the first apply:** firebase-tools signing in as the VM's
account through the metadata server; Cloud Run mounting the bucket; the Spot
VM's first boot (Docker, the models, the seed); an organisation policy that
could refuse `allUsers` on Cloud Run. `deploy/universe/README.md`, "What can
go wrong first".

**The embeddings, locally.** The clusters the author asked to see are in
`research/universe-clusters/universe_clusters.ipynb`: the 206 posts embedded
by `inference/`'s model and clustered; nothing of it is deployed.

## The first deploy: the universe and /discover (2026-11-26)

Asked for by the author: "as first deploy I would like only to deploy the
universe app and the search of the discovery part", and what everything
would cost on Google Cloud. `stack = "lite"` in `terraform.tfvars`.

**What runs.** The readers' universe, open to anyone, and the newsroom's
site behind its password, `/discover` among it: finding candidates,
ranking them, choosing, "Not for us", and the judgements log
(`docs/decisions/selection.md`). Six containers on an `e2-standard-2`
(2 vCPU, 8 GB), where the full stack needs an `e2-standard-4`:

| Container | Why it is there |
|---|---|
| `caddy` | The one door, now with the universe built in (`docker/caddy.Dockerfile`): two sites, the newsroom's and the universe's |
| `backend` | `/map` and `/account` for the universe; `/ingest/rounds` and the rest for `/discover` |
| `neo4j` | The positive graph: the universe's 209 stories (`MAP_SOURCE=graph`) |
| `inference` | The mission screen and the ranking embed every candidate; an analysis enriches its article |
| `frontend` | The `/discover` page and its proxies |
| `searxng` | What `/discover` sends to analysis searches the web; ~0.2 GB, and the open risk below is checked by it |

**What it leaves out** (`docker/docker-compose.lite.yml`, by profiles
nothing asks for): the local model (Ollama, ~3.2 GiB and the CPU of every
call) and the Devastating graph (~1 GB). **Groq is the LLM**
(`groq_api_key` -> Secret Manager -> `GROQ_API_KEY`): the AI selection and
every analysis `/discover` sends. When Groq cannot answer - the free plan's
1,000 requests a day spent, the key refused - a call fails as "LLM provider
was unreachable", never as a verdict: there is no local model to fall back
to. `/healthz` asks Groq for `GROQ_MODEL` instead of a local server
(`LLM_LOCAL=false`, `src/services/health.py`).

**Two addresses.** The universe at `universe_domain`, the newsroom at
`domain`. Without either, `free_hostnames = true` gives both a name from
the VM's address - `34-175-1-2.sslip.io` and `admin.34-175-1-2.sslip.io` -
which sslip.io resolves to it, so Caddy gets real certificates with no
domain bought: HTTPS, the password over TLS, and readers' accounts (their
cookie is `Secure`). A third party answering the names and Let's
Encrypt's limits shared with its other users make it a way to start, not
to stay; a domain later is one variable. With neither, the universe is
plain HTTP on the address (browsing and search work, signing in does not)
and the newsroom only through the IAP tunnel, as before.

**The seed: the data comes with it.** A new VM would open on an empty
graph - no stories in the universe - and an empty lake, losing the rounds,
judgements and "Not for us" feedback `/discover` learns from. So the
deployment has a private bucket, and `scripts/gcp_seed.sh` uploads what
this machine's stack holds: the graph as a Neo4j dump, the backend's lake,
vector store, drafts and imports (not its cache, not `users.db`: readers'
accounts here are test accounts), and the WordPress import's photos, which
git ignores (374 MB). The VM's first boot restores each part before the
stack starts, and **only into what does not exist yet** - a volume compose
has not made, an empty photo folder - so a seed uploaded later can never
overwrite what the VM wrote. A load that fails takes its volume with it,
and the next boot tries again.

### Step by step

Before you start: what "The first real deploy" below lists (a project
with billing, `gcloud`, Terraform 1.6+), a Groq key (console.groq.com),
and **the code on `main` and pushed** - the VM clones the public
repository at `repo_ref`, not this disk.

**1. Variables.** `cd deploy/gcp && cp terraform.tfvars.example
terraform.tfvars`: `project_id`, `groq_api_key`; it already says `stack =
"lite"` and `free_hostnames = true`. Then `terraform init`.

**2. The bucket and the address first** - the seed has to be there before
the VM's first boot looks for it, a minute or two after it exists:

```bash
terraform apply -target=google_project_service.apis -target=google_compute_address.vm \
  -target=google_storage_bucket.seed -target=google_storage_bucket_iam_member.seed
```

**3. The seed**, from the repository's root, with the dev stack's volumes on
this machine. It stops Neo4j and the backend while it copies them (up to two
minutes each for a clean stop: a dump refuses a database killed mid-write)
and starts them again:

```bash
./scripts/gcp_seed.sh "$(terraform -chdir=deploy/gcp output -raw seed_bucket)"
```

`--local <dir>` builds the same files without uploading, to look at them.
With real domains, create their A records now (`terraform output
external_ip`); with `free_hostnames` there is nothing to do.

**4. Apply, and follow the first boot** (the images build, inference's models
download - ~7 GB, no LLM - and the seed is restored; 15-25 minutes):

```bash
terraform apply
eval "$(terraform output -raw follow_first_boot)"
```

It ends with the `universe:` and `site:` lines. `terraform output
universe_url` and `site_url` have them too; the newsroom's user is
`editor`, its password `terraform output -raw site_password`.

**5. Check, in this order:**

- `curl -s <site_url>healthz`: 200, every dependency `ok` - `llm` is Groq here.
- The universe: the stories and their photos, a search, an account.
- Search from the VM's address ("The open risk" below; step 5 of the full
  deploy has the command). Zero results with every engine unresponsive
  means an analysis sent from `/discover` would come back `UNVERIFIED` for
  every claim.
- `/discover`: a round, a "Not for us", a choice; then, through the tunnel
  (`terraform output ui_tunnel`), `GET /ingest/judgements` names them.

**Later.** A deploy is still "push, then reset the VM". **To seed again**,
the VM's own data must go first - `docker compose -p inspiring-news ...
down -v` on it deletes the graph and the lake it wrote, then reset. The
full stack is `stack = "full"` on the same VM: `terraform apply` changes
the machine type (stop and start, not a new disk) and the next boot starts
everything, the local model included.

## What it costs (estimate, 2026-11-26)

Google Cloud list prices in USD for `europe-southwest1` (Madrid), a month
of 730 hours. The E2 figures are gcloud-compute.com's for Madrid, which
agree with this document's September figure for `e2-standard-4`; the rest
are Google's published rates as known on this date - the pricing pages
render their tables in the browser only, and could not be read here. Check
the Pricing Calculator before committing to one.

| | Lite (first deploy) | Full (local LLM) |
|---|---|---|
| VM, on demand | `e2-standard-2`: **$57.7** | `e2-standard-4`: **$115** |
| ... with a 1-year / 3-year commitment | $36.4 / $26.0 | ~$73 / ~$52 |
| Boot disk, 60 GB `pd-balanced` (~$0.10-0.12/GB) | $6-7 | $6-7 |
| Snapshots, daily, 7 kept (incremental; ~20-30 GB used) | $1-2 | $1.5-2 |
| Static external IPv4, in use ($0.005/h) | $3.65 | $3.65 |
| Internet egress (~$0.12/GB) | ~$0.06 per 1,000 universe visits | the same |
| Seed bucket (~0.4 GB) | $0.01 | $0.01 |
| Secret Manager (5-6 secrets, read at boot) | $0 (free tier) | $0 |
| Logging (first 50 GiB a month free) | $0 | $0 |
| Metrics (Ops Agent, `/metrics` into managed Prometheus) | ~$0-3 | ~$0-3 |
| Alerts, only with `alert_email` (two conditions) | ~$0-3 | ~$0-3 |
| The LLM | Groq: $0 on the free plan; ~$3 a month at most on the paid one | in the VM |
| **A month, on demand** | **~$70** | **~$130** |
| **With a 1-year commitment** | **~$49** | **~$88** |

Google's $300 free trial is about four months of the lite stack, two of
the full one.

**Per unit:**

- **A universe visit**: the bundle (162 KB gzipped, then cached for good),
  the map (66 KB gzipped) and the photos as they come into view (10
  thumbnails, 45 KB, in the first 20 s) - ~0.3-0.6 MB on a first visit,
  less after. At $0.12/GB, 10,000 visits a month is ~$0.60.
- **A claim on Groq** (`openai/gpt-oss-120b`, $0.15 / $0.60 per million
  tokens in / out, `backend/data/evaluation/prices.json`): $0.064 per 100
  claims at the verifier (the 20-claim screen of 23 Nov,
  `backend/data/evaluation/experiments/models/results.md`). An article of
  four claims with its other calls is a few tenths of a cent; an AI
  selection of 20-40 candidates, 2-4 calls. On the free plan the limit is
  requests, not money: the per-source verifier asks once per source, so
  1,000 requests a day is roughly 30 articles.
- **Nothing is metered by CPU.** The VM costs the same idle or busy; what
  more work costs is time. On 2 vCPU a discovery round's embedding and an
  analysis's enrichment take longer than on the dev machine - **not yet
  measured on the VM**: the first deploy's step 5 is where.

**Where it could be cheaper, and why not now:** a Spot VM costs a
fraction and can be stopped at any time, the public universe with it; a
Hetzner CX43 runs the full stack for ~€16 (above); Cloud Run for the
universe alone would need the map's data without Neo4j - a redesign for
~$0 of savings against a VM that has to run for `/discover` anyway.

## Floci: the deployment, checked without an account

[Floci](https://floci.io) is a set of local cloud emulators (MIT,
free). `floci-gcp` answers Google Cloud's REST APIs on one port, so
`./scripts/check.sh gcp` (`deploy/gcp/emulator-check.sh`) can, with only
Docker:

1. merge the three compose files, and check the site password's hash
   reaches Caddy intact;
2. apply `deploy/gcp/` to the emulator - every API call Terraform makes,
   with the provider real deploys use (32 resources);
3. run the VM's own bootstrap (`render-env`) against the secrets just
   created, through Secret Manager's REST API, and check the API key it
   renders is the key Terraform generated, and the password hash it
   renders accepts the password Terraform outputs;
4. plan again and require no changes;
5. destroy everything. ~1.5 minutes once the images are pulled.

It caught a real fault on its first run: secrets created with
region-pinned replication came back from the emulator without their
locations, so every plan wanted to replace them. That one is Floci's gap
(it keeps the replication type only); the module now uses automatic
replication, which loses nothing for a few random strings. On
2026-10-02 it caught the CRLF checkout ("The front door").

### What Floci does not prove

- **Nothing runs inside the VM.** Floci manages VMs but executes no guest,
  so the startup script, the Docker install, the Ops Agent config and the
  stack's first boot on Debian are only known on a real VM. The stack
  itself is verified locally (above); its boot on Google Cloud is not.
- **No public images, and a small machine catalog.** Under the emulator
  the VM boots from an image made from a blank disk, and uses
  `n2-standard-4` (same shape) because the catalog has no `e2-standard-4`.
- **No uptime checks, alert policies or snapshot schedules** - Floci's
  Monitoring is the metrics API only. Those resources are skipped under
  the emulator, so they are checked by `terraform validate` alone.
- **No certificate.** Nothing in the check reaches Let's Encrypt. The
  HTTPS half of the Caddyfile was run with Caddy's internal CA on
  `localhost` instead (2026-10-02, "Where each piece stands"); a real one
  needs a real domain pointing at a real VM.
- **Compute Engine is only in floci-gcp's nightlies** (none in the 0.9.0
  release). The check pins `nightly-09302026`; move to a release once one
  carries Compute.

## The production compose file

`docker/docker-compose.prod.yml`, layered on `docker-compose.yml`
(`docker/README.md` has the command), each change commented in place:

- **Only the API and the UI are published**, on `127.0.0.1:8000` and
  `127.0.0.1:3000`. Neo4j, SearXNG, inference and the LLM stay on the
  compose network.
- **The frontend is a service** ("Where the frontend runs"): it reaches
  the API as `backend:8000` with the key, starts without waiting for it,
  and its healthcheck asks the prerendered home page, never the API.
- **Every secret is required:** `NEO4J_PASSWORD`, `SEARXNG_SECRET`,
  `STORAGE_API_KEY` (the backend's and the frontend's, one variable);
  compose refuses to start without them. `URL_GUARD_ENABLED` is forced
  on.
- **`restart: unless-stopped` and log rotation** (json-file, 5 × 10MB)
  everywhere. One four-claim analysis wrote 140 lines, 20KB.
- **The LLM is a service:** `ollama`, pinned, model kept loaded, one
  request at a time, **one model in memory at a time** (since
  2026-10-19, below); `ollama-pull` fetches every model `backend/.env`
  names before the backend starts (`docker/ollama/pull-models.sh`).
- **The LLM limits for a CPU** (above) and **memory caps** from the table.

`backend/tests/test_deployment_config.py` holds all of it, and the
Google Cloud layer: only Caddy published; only `/healthz` forwarded to
the API; the UI only over HTTPS and behind the password; the domain's
way from `variables.tf` to the Caddyfile; every secret Terraform creates
read by the bootstrap; the password hash quoted; the scripts LF; the
firewall's two rules; the state never committable.

## Models in memory (2026-10-19)

A second model - the writer's, and perhaps the corrector's - changes
the sizing above, which was made for one 3B model. A 7-9B writer at the
16k context it needs (`docs/decisions/writing.md`, "The model") is
~6-7 GB loaded; beside the verifier (~3.2 GB) and with
`OLLAMA_KEEP_ALIVE=-1`, both would stay in memory for good on a machine
already ~9.6 GB resident. And `ollama-pull` fetched only `LLM_MODEL`, so
the first draft met a missing model. Three levels, each doing what the
one above it cannot:

1. **Ollama, automatic (production).** `OLLAMA_MAX_LOADED_MODELS=1`:
   one model resident; a call to the other unloads the idle one and
   loads its own. The backend already sends one LLM call at a time
   (`LLM_MAX_CONCURRENCY=1`, and the writer takes the same permit), so
   a swap is paid only when a draft follows a verdict or the other way
   round: seconds to read a model from disk, against a draft's minutes
   on a CPU. The cap follows the largest model, not the sum:
   `mem_limit: ${OLLAMA_MEM_LIMIT:-4g}`, ~8g for a 7-9B writer.
2. **The models, pulled before the backend starts ("autodeploy").**
   `docker/ollama/pull-models.sh`, the `ollama-pull` one-shot: `LLM_MODEL`
   (required), `WRITER_LLM_MODEL` and `CORRECTOR_LLM_MODEL` when set, and
   - when `WRITER_LLM_BASE` is set - the writer's long-context variant
   (`FROM $WRITER_LLM_BASE`, `num_ctx $WRITER_NUM_CTX`, 16384 by default)
   created under `WRITER_LLM_MODEL`; the same for the reviewer with
   `CORRECTOR_LLM_BASE` under `CORRECTOR_LLM_MODEL` (since 2026-10-19,
   when `qwen3.5:9b` was measured the better reviewer: a review reads
   the draft and up to 14,000 characters of its sources, past the 4k
   default). Only the verifier is required: a writer that cannot be
   pulled is a warning, and verification still starts.
   `test_ollama_holds_one_model_and_every_configured_model_is_pulled`.
   With the recommended three (verifier `llama3.2:3b` 2.6 GB, writer
   `qwen3.5:4b` 3.7 GB, reviewer `qwen3.5:9b` 6.7 GB at 16k), the cap is
   the reviewer's: `OLLAMA_MEM_LIMIT=8g`.
3. **What runs at all, per activity (the dev machine).**
   `scripts/stack.sh analyse|write|eval|label|idle|status` starts the
   compose services an activity needs, stops the others, and keeps one
   model in the host's Ollama - pulling it if missing, unloading every
   other one (`keep_alive: 0` on the native API), and refusing to load
   it when the host has less than its size x 1.2 + 1.5 GB free:

   | Activity | searxng | inference | neo4j | backend | Model loaded |
   |---|---|---|---|---|---|
   | analyse | x | x | x | x | `LLM_MODEL` |
   | write | x | x | | x | `WRITER_LLM_MODEL`, else `LLM_MODEL` |
   | eval | x | x | | | the run's model (the harness has its own container) |
   | label | x | x | | x | none |
   | idle | | | | | none |

   The writer needs no graph and the harness neither graph nor API:
   Neo4j's ~1 GB and the API's ~0.5 GB go back to the model.

**Measured the day it was written** (dev machine, 2026-10-19): this
laptop has **no NVIDIA GPU** (Intel UHD 630; `ollama ps`: `100% CPU`)
and 32 GB. Two evaluation runs at once - two harness containers,
inference at ~900% CPU, `llama3.2:3b` on the host - left 8.8 GB free.
A model call took 40-75 s; a second model loaded meanwhile would have
evicted the verifier between every call of either run. So the writer
models were downloaded during the runs (`ollama pull` is disk and
network) and tried only after them - the rule `stack.sh` enforces.

**Its first use found three bugs, fixed the same day**: `compose up -d
backend` also started Neo4j (backend `depends_on` it), now `up -d
--no-deps`; every unload failed, because Python on Windows ends lines
with CRLF and a model name read back with its `\r` is a model Ollama
does not have (`tr -d '\r'`); and the unload gave a busy model 30 s,
now 120 s and a wait until it has left memory. The guard itself was
right: it refused a 3.7 GB writer at 4.8 GB free, with Docker Desktop's
VM holding what inference and the stray Neo4j took. After the fixes,
`eval` -> `write writer-4b` -> `idle` ran end to end: one model in memory
at each step (`llama3.1` 5.6 GB, then `writer-4b` 3.7 GB, then none),
16.3 GB free at the end.


### Threads on a hybrid CPU (2026-10-20)

The dev machine is an Intel Core Ultra 7 165U: 2 performance cores and
10 efficiency cores. Ollama (0.40.6, on the host) starts `llama-server`
with no `--threads`, and llama.cpp then counts the performance cores
only: `llama3.2:3b` ran at ~195% CPU with the load at 4 of 14. Measured
on one 2,211-token prompt (a verifier call's size), alone: the default
read it in 84.9 s, `num_thread` 6 in 60.1 s, 10 in 59.1 s, 12 in 61.9 s -
1.4x at best, flat past six, so prompt reading is bound by more than
the thread count. With two claims at once and the second look, verifier
calls passed the harness's 180 s `LLM_TIMEOUT` three times in 23
minutes (each retried and answered); the test half's full run of
2026-10-20 resumed at `LLM_TIMEOUT=300`. Not changed: the model's
threads (a `num_thread` in a Modelfile would be the place), since 1.4x
did not seem worth a model that differs from production's.

## SearXNG's settings and secret

`docker/searxng/settings.yml` is committed and mounted read-only; the
secret comes from `SEARXNG_SECRET`, which SearXNG reads over the file. It
used to be a gitignored copy of a committed `.example`, so it could hold
the secret - and the copy drifted: it ran the full default engine roster
for weeks after the allowlist was measured, and on 2026-10-01 still had
the placeholder secret and lacked the science engines added on
2026-09-28. With no copy there is nothing to drift. Without
`SEARXNG_SECRET` compose refuses to start; empty, SearXNG would refuse
too (it exits on its own placeholder).

The healthcheck used to search: `retrieval.md`, "2026-10-01: the
healthcheck was a search".

## Monitoring

- **Logs:** `LOG_FORMAT=json` (production sets it): one object per line,
  the phase timings as fields, uvicorn's access log through the same
  handler. Locally, `docker compose logs backend`; on Google Cloud, Cloud
  Logging via the Ops Agent.
- **Metrics:** `GET /metrics`, Prometheus' text format, no new
  dependency: runs by outcome and purpose, time per stage, verdicts, and
  `inspiring_web_searches_total{result="results"|"empty"|"unavailable"}`.
  Stage times run from each stage's start to its own end, per claim; the
  log line's "+4.66s" is time since *any* claim's last event, which is not
  the same once claims run concurrently (`src/services/run_metrics.py`).
- **Health:** `GET /healthz` asks inference, SearXNG, the LLM (which must
  serve `LLM_MODEL`, not merely answer) and Neo4j at once, 3 s each: 200,
  or 503 naming what failed and how, never the error text. The container
  healthcheck still asks only whether uvicorn answers.

## What is left

- **The universe on the site, installed**: the plugin on inspiringnews.ai,
  the first release from the laptop, then the workflow on `main` with its
  secrets and the site's token (`wordpress/README.md`).
- **A real `terraform apply`**, then the search check on the VM, then one
  analysis there: "The first real deploy, step by step". Everything after
  "the stack boots on Google Cloud" is unverified until then - the
  certificate included.
- **A domain**, chosen and pointed at `external_ip`. The variable, the
  certificate and the fallback without one are in place.
- **Terraform state in a GCS bucket** once more than one person applies.
- **Restoring a snapshot**, once, on purpose, before it is needed.
