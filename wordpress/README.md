# Inspiring News Universe on the site

The readers' universe (`universe/`) shown on a page of the WordPress site,
updated after each publication, for **$0 a month**: the site keeps it as
plain files, GitHub's runner (free for a public repository) or the laptop
does the work, and nothing runs in between. Why it is built this way:
`docs/decisions/deployment.md`, "The universe on the site".

```
a post is published, changed or taken down
  -> the plugin, two minutes later (one call for several changes)
  -> GitHub: workflow_dispatch of .github/workflows/universe.yml (also daily, 05:23 UTC)
       asks the site: did its posts or the code change since the release it shows?
       no  -> stops, in seconds
       yes -> Neo4j + inference/ + the backend on the runner, the state of the last run restored
              scripts/update_app.sh: the site's posts in (topics, names: not fact-checked)
              scripts/publish_universe.py: the universe exported, built, sent
  -> the plugin: the release unpacked beside the others and made current in
     one step (the last three kept); its photos are the site's own files in
     its uploads, not copies (since 14 Dec)
  -> the page with [inspiring_news_universe]: a frame opening
     /wp-json/inspiring-universe/v1/open, which sends it to the current release
```

The universe on the site answers its search **in the browser**, from
a file the backend exported (`data/search.json`, `universe/src/scripts/
offline.ts`, held to the backend's own answers by a test). Nothing it asks
for is a server's answer: only files.

## Setting it up, once

### 1. The plugin

```bash
cd wordpress && zip -r inspiring-news-universe.zip inspiring-news-universe
```

WordPress: **Plugins > Add New > Upload Plugin**, the zip, **Activate**.
It needs PHP's zip extension (`ZipArchive`; most hosts have it, and the first
upload says so if not).

### 2. An administrator's application password

**Users > Profile** of an administrator > **Application Passwords**: a name
(`universe`), **Add New Application Password**, and copy it; it is shown once.
Never the account's own password. Administrator, because a release's scripts
run on the site's own address: whoever can send one can do on the site what
an administrator can.

The drafts' sending (`WORDPRESS_USER`) can stay an editor: the universe has a
pair of its own, `UNIVERSE_WORDPRESS_USER` and `UNIVERSE_WORDPRESS_APP_PASSWORD`,
and falls back to the drafts' when they are not set.

### 3. The page

**Pages > Add New**, for example `Universo`, with the shortcode
`[inspiring_news_universe]`. With Elementor: a **Shortcode** widget, the
page's template **Elementor Full Width** (the site's header stays above it:
the universe hides its own name inside it, 2026-12-14), the page's title
hidden (**Hide Title** in the page's settings) and the section's padding at 0,
so it starts right under the menu. **Elementor Canvas** is the whole screen,
without the site's header. `[inspiring_news_universe height="80vh"]` for
less. Publish it. Until the
first release, an administrator sees a line saying so and a reader nothing.

A link to a story opens it: `/universo/?story=<id>` (and `&mode=month` for
the last month, `&lang=es` or `&lang=en` for its language). Since 1.1.0 (14
Dec 2026); 1.0.0 carried `foryou` and `week`, which the universe no longer
has. **Upload the plugin again** after a new version: zip it as above and,
in **Plugins > Add New > Upload Plugin**, replace the current one.

### 4. The first release, from the laptop

In `backend/.env`:

```
UNIVERSE_WORDPRESS_USER=<the administrator>
UNIVERSE_WORDPRESS_APP_PASSWORD=<the application password>
```

Then `./scripts/update_site.sh` (or `update_app.sh`, both flows), which
publishes the universe as the published flow's last step,
or with the backend already up and in step with the site,
`python3 scripts/publish_universe.py` (`--dry-run` builds it here and sends
nothing). Open the page.

### 5. After each publication, by itself (GitHub)

1. **Merge to `main`**: GitHub runs a workflow that the site starts, or
   that is scheduled, only from the default branch.
2. **The secrets**: the repository's **Settings > Secrets and variables >
   Actions > New repository secret**: `UNIVERSE_WORDPRESS_USER` and
   `UNIVERSE_WORDPRESS_APP_PASSWORD`. And a **variable** `WORDPRESS_URL` if
   the site is not `https://inspiringnews.ai`.
3. **A first run by hand**: **Actions > Universe on the site > Run
   workflow**. From nothing it brings every post in (see "How long" below);
   each run after starts from the last one's state.
4. **The token the site calls GitHub with**: GitHub **Settings > Developer
   settings > Personal access tokens > Fine-grained tokens > Generate new
   token**: *Repository access* **Only select repositories**, this one;
   *Permissions* **Actions: Read and write** (nothing else); an expiry you
   will remember. Paste it in WordPress, **Settings > Inspiring News
   Universe > GitHub token**, **Save**, then **Ask for an update now**: the
   page says whether GitHub started it, and the run shows under Actions.

From then on a publication shows in the universe minutes later, and the
daily run catches anything a call missed.

## How long, and what it costs

| | |
|---|---|
| a run when nothing changed | seconds (it asks the site and stops) |
| a run after one publication, from the last state | under a minute of work on the laptop (start 21 s, update 17-27 s, publish 7 s, about 10 s more per new post); on GitHub, with its setting up and ~5 GB of cache to restore, an estimated 5-10 minutes |
| a first run, from nothing (the site's 156 posts) | 37 minutes on the laptop (14 threads); longer on GitHub's 4 CPUs, within the workflow's 150 minutes |
| a release | ~1.1 MB zipped; the photos are the posts' own files on the site, so none is sent (on 14 Dec, 2 files of 29 KB, for a photo with no 768 px size, instead of ~62 MB; `--send-photos` for copies, as before) |
| money | $0: the site's hosting as it is, GitHub's runners free for a public repository |

## What it does not have

Against the app on the laptop: **no search by meaning**
(by name and word only, as the backend over the graph answers too), and **no
links to the newsroom's reader pages**.

**A graph built on GitHub holds the site's posts unchecked.** A verdict from
an analysis run on the laptop (one post's FALSE, on 10 Dec) is not in it. If
both publish, the universe shows whichever published last: choose one.

## What it keeps safe

- A release can only hold the page's own kinds of file (HTML, scripts, styles,
  JSON, images, fonts), with plain names: never a `.php`, never a hidden file
  like `.htaccess`, never a path out of its folder. A photo must be the image
  its name says. Only an administrator's application password can send either.
- The GitHub token can only start this repository's workflows. WordPress keeps
  it in its options, which every administrator and a database backup can
  read: hence fine-grained, one repository, Actions only, and an expiry.
- The workflow's cache holds the site's posts and photos, as public as the
  site; never a password (the runner's Neo4j listens on its own machine for
  the length of one job).

## When something goes wrong

| it says | do |
|---|---|
| refused the WordPress user and application password (401/403) | the user must be an administrator; a security plugin (Wordfence, iThemes) may have turned application passwords off: turn them on |
| has no Inspiring News Universe plugin active | install and activate it (1.) |
| the release is N MB and the site takes M MB at most | raise PHP's `upload_max_filesize` and `post_max_size` |
| PHP on this server has no zip extension | ask the host to enable `zip` |
| redirects to ...: set WORDPRESS_URL to the address it ends at | `https://`, with or without `www`, as the site answers |
| the page shows nothing to a reader | a security plugin blocking the REST API for visitors: allow `inspiring-universe/v1/open` |
| no runs any more | GitHub pauses a scheduled workflow after 60 days without activity in the repository: **Actions > Enable workflow** |

The token expiring shows on the settings page as GitHub's refusal of the last
request.

Deactivating the plugin keeps the universe's files; **deleting** it removes
them and its settings.

## Checked

`./scripts/check.sh wordpress` (`scripts/e2e_wordpress.py`): the plugin on a
WordPress of its own in Docker, a release published to it, its page in
headless Chrome, the call to GitHub against a stub, what is kept and what
deleting removes. `backend/tests/test_universe_on_the_site.py` and
`test_publish_universe_script.py` hold the pieces to each other without it.
