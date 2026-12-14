#!/usr/bin/env python3
"""
Bring the app up to date after each publication: both of Inspiring News's
flows, one after the other (2026-12-10).

    ./scripts/update_app.sh                      # both flows
    ./scripts/update_app.sh --dry-run            # only say what it would do
    ./scripts/update_site.sh                     # the published flow alone
    ./scripts/update_news.sh                     # the discovery flow alone

**The published flow** (steps 1-7, scripts/update_site.py runs it alone):
what inspiringnews.ai has already published, into the app.

1. **Reads the site's published posts** from its WordPress API
   (WORDPRESS_URL). Published posts are public, so no credentials are
   needed; with WORDPRESS_USER and WORDPRESS_APP_PASSWORD it signs in.
   Nobody exports a file. All three are read from backend/.env now, so a
   change needs no restart.
2. **Starts what it needs**, when it is this machine's and is not running:
   Neo4j, inference/ and the backend. It stops nothing. --no-start only
   checks they answer (the GitHub runner starts its own:
   .github/workflows/universe.yml).
3. **Downloads the new photos** and makes their light WebP copies.
4. **Brings in what is new or says something else** (a new title, text,
   date or address): topics, names and embeddings into the lake and the
   graph, not fact-checked. A post taken down is no longer shown; nothing
   is deleted.
5. **Rebuilds the mobile prototype** from the same posts: its stories, photos
   and each story's words, which it reads aloud (Escuchar). --no-prototype
   leaves it as it is.
6. **Checks the app shows exactly** what the site publishes.
7. **Publishes the universe on the site** (scripts/publish_universe.py,
   2026-12-10), when the app shows exactly what the site publishes: built,
   with its data as files, sent to the WordPress plugin
   (wordpress/README.md), which shows it on a page of the site. It needs an
   administrator's application password (UNIVERSE_WORDPRESS_USER and
   UNIVERSE_WORDPRESS_APP_PASSWORD, else WORDPRESS_USER and
   WORDPRESS_APP_PASSWORD); without one, or on a site without the plugin,
   it is skipped and says so. Nothing is sent when the site already shows
   the same. --no-universe skips it.

**The discovery flow** (step 8, scripts/update_news.py runs it alone): the
modules that find the news - topic-group rounds, ranking, the AI's choice.

8. **Brings the news the pipeline proposes into the database**
   (2026-12-02): for each topic group, what its sources published that the
   database does not hold; the AI chooses, and its picks are downloaded,
   enriched and written to the lake and the graph, not fact-checked. What
   is there already is never fetched or written again. The app does not
   show them (MAP_SITE_ONLY). --no-news skips it. The full check of a pick
   - the duplicate check, then the fact-check - is a person's choice on
   /discover.

Run it again whenever you like: with nothing new the site's part takes
seconds, and what failed is tried again. It exits 0 only when the app and
the site agree, with every photo downloaded, and the news were brought in.

It stops before changing anything when the site does not give its whole
list, and when more posts are gone than is likely on purpose
(--allow-removals). A story already fact-checked keeps its verdict and is
named (--replace-checked brings it in like the rest, with no verdict).

The app shows only these posts with MAP_SITE_ONLY=true in backend/.env.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
ENV = BACKEND / ".env"
PROTOTYPE = ROOT / "mobile" / "prototype"

LOCAL = "http://localhost:8000"
COMPOSE = ["docker", "compose", "--env-file", str(ENV), "-f", str(ROOT / "docker" / "docker-compose.yml")]

# What an update needs of /healthz: neither a search nor a language model.
NEEDED = ("neo4j", "inference")

# inference/ loads its models when it starts, minutes the first time.
START_SECONDS = 600

# The map reads the graph every 30 s (news_map/graph_source.py).
SHOWN_SECONDS = 60

# The map's entity types as the prototype's builder names them.
KINDS = {
    "person": "people", "organization": "organisations", "company": "organisations",
    "country": "places", "city": "places", "location": "places", "product": "products", "event": "events",
}

SAID = {
    "new": "new", "moved": "at a new address", "changed": "changed", "missing": "missing from the graph",
    "kept": "kept as they are, fact-checked before",
}

for folder in (BACKEND, ROOT / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import export_universe  # noqa: E402 - from scripts/, just put on the path
import publish_universe as publisher  # noqa: E402
import update_news  # noqa: E402


class Stop(RuntimeError):
    """Why the app could not be updated, for the person who ran this."""


def pause(seconds: float) -> None:
    time.sleep(seconds)


def setting(name: str, env: Path | None = None) -> str | None:
    """From the environment, else backend/.env. Its value is never printed."""

    if os.environ.get(name):
        return os.environ[name]

    found = None
    path = env or ENV

    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sign, value = line.partition("=")
            if sign and key.strip() == name:
                found = value.strip()

    if found and found[0] in "'\"" and found.endswith(found[0]) and len(found) > 1:
        return found[1:-1] or None

    return found or None


def call(base: str, method: str, path: str, body: dict | None = None, timeout: float = 120.0) -> tuple[int, object]:
    """The backend's answer: its status and its JSON. Status 0 when it is not there."""

    request = urllib.request.Request(base + path, method=method, data=None if body is None else json.dumps(body).encode("utf-8"))
    request.add_header("Content-Type", "application/json")
    key = setting("STORAGE_API_KEY")

    if key:
        request.add_header("X-API-Key", key)

    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            status, data = answer.status, answer.read()
    except urllib.error.HTTPError as error:
        status, data = error.code, error.read()
    except (urllib.error.URLError, OSError):
        return 0, None

    try:
        return status, json.loads(data)
    except ValueError:
        return status, None


def detail(answer: object) -> str:

    found = answer.get("detail") if isinstance(answer, dict) else None

    return found if isinstance(found, str) else json.dumps(found)[:300] if found else "no reason given"


# ----------------------------------------------------------------------
# The steps
# ----------------------------------------------------------------------


def read_posts():

    from src.services.imports.wordpress_site import SiteUnreadable, read_site, site_reader

    url, user, password = (setting(name) for name in ("WORDPRESS_URL", "WORDPRESS_USER", "WORDPRESS_APP_PASSWORD"))

    if not url:
        raise Stop("Set WORDPRESS_URL in backend/.env to the site's address, e.g. https://example.org.")

    if bool(user) != bool(password):
        print("  Only one of WORDPRESS_USER and WORDPRESS_APP_PASSWORD is set: reading as a visitor.")

    try:
        export = read_site(url, site_reader(url, user, password))
    except SiteUnreadable as error:
        raise Stop(f"{error} Nothing was changed.") from None

    print(f"  {export.items} published posts{', signed in' if user and password else ''}.")

    if export.items > len(export.posts):
        print(f"  {export.items - len(export.posts)} left out: no text of their own, or behind a password.")

    return export


def missing_services(base: str) -> list[str]:

    status, health = call(base, "GET", "/healthz", timeout=15)
    checks = health.get("checks") if status and isinstance(health, dict) else None

    if not isinstance(checks, dict):
        return [*NEEDED, "backend"]

    return [name for name in NEEDED if not (checks.get(name) or {}).get("ok")]


def start_services(base: str, run=subprocess.run) -> None:

    missing = missing_services(base)

    if not missing:
        print("  Neo4j, inference and the backend are running.")
        return

    if base != LOCAL:
        raise Stop(f"Not answering at {base}: {', '.join(missing)}.")

    print(f"  Starting {', '.join(missing)}. inference can take a few minutes.", flush=True)

    try:
        started = run([*COMPOSE, "up", "-d", "--no-deps", *missing], capture_output=True, text=True)
    except OSError as error:
        raise Stop(f"Docker could not be run: {error}") from None

    if started.returncode:
        raise Stop("Docker could not start them: " + (started.stderr.strip().splitlines() or ["no reason given"])[-1])

    for _ in range(START_SECONDS // 5):
        missing = missing_services(base)
        if not missing:
            print("  Running.")
            return
        pause(5)

    raise Stop(f"Still not answering after {START_SECONDS // 60} minutes: {', '.join(missing)}.")


def ask(base: str, export, args, dry: bool) -> dict:
    """The update's plan, and unless `dry` its start."""

    options = {"dry": dry, "allowRemovals": args.allow_removals, "replaceChecked": args.replace_checked}
    query = "&".join(f"{name}=true" for name, on in options.items() if on)

    status, answer = call(base, "POST", "/imports/site" + (f"?{query}" if query else ""), {
        "baseUrl": export.base_url, "items": export.items, "posts": [asdict(post) for post in export.posts],
    })

    if status == 202:
        return answer

    if status in (404, 405):
        raise Stop("The backend running was built before this command. Build it again:\n  "
                   + " ".join([*COMPOSE, "up", "-d", "--build", "--no-deps", "backend"]))

    hint = " (--allow-removals)" if status == 409 and "allowing it" in detail(answer) else ""

    raise Stop(f"The backend did not take the posts ({status or 'no answer'}): {detail(answer)}{hint}")


def show_plan(plan: dict) -> None:

    counts = plan["counts"]
    said = [f"{counts[kind]} {words}" for kind, words in SAID.items() if counts.get(kind)]

    if plan["removed"]:
        said.append(f"{len(plan['removed'])} taken down")

    print("  " + (", ".join(said) + f"; {counts['same']} already up to date." if said else f"Nothing new: all {counts['same']} are up to date."))

    for post in plan["posts"]:
        print(f"    {post['kind']:<8} {post['title'][:90]}")
    for post in plan["removed"]:
        print(f"    {'down':<8} {(post['title'] or post['url'])[:90]}")


def follow(base: str) -> dict:
    """Waits for the update, a line a post; its end."""

    shown = unanswered = 0

    while True:

        status, state = call(base, "GET", "/imports/site")

        if status != 200:
            # The backend is busy, or restarting: what was done is kept.
            unanswered += 1
            if unanswered >= 10:
                raise Stop("Lost the backend. What was brought in is kept: run this again for the rest.")
            pause(3)
            continue

        unanswered = 0

        for line in state.get("results", [])[shown:]:
            shown += 1
            end = f"FAILED: {line['error']}" if "error" in line else f"{line['seconds']:.0f} s"
            print(f"    {shown}/{state['total']}  {line['title'][:70]:<70}  {end}", flush=True)

        if not state.get("running"):
            if state.get("error"):
                raise Stop(f"The update stopped: {state['error']}. Run it again for the rest.")
            if not state.get("summary"):
                raise Stop("The backend restarted. What was brought in is kept: run this again for the rest.")
            return state

        pause(2)


def photos_folder() -> Path:

    folder = setting("MAP_IMAGES_DIR")

    if not folder:
        raise Stop("Set MAP_IMAGES_DIR in backend/.env: the photos' folder, from which the app shows them.")

    # backend/.env names it from backend/.
    return (BACKEND / folder).resolve()


def get_photos(export, folder: Path) -> bool:
    """The new photos and their light copies; whether all of them are there."""

    import optimize_map_photos
    import wordpress_images

    summary = wordpress_images.download(export, folder, wordpress_images.SIZES, source=export.base_url)
    light = optimize_map_photos.main([str(folder)]) == 0

    for failure in json.loads((folder / "manifest.json").read_text(encoding="utf-8")).get("failed", [])[:10]:
        print(f"    FAILED: {failure['url']}: {failure['error']}")

    return light and not summary["failed"]


def compare(export, document: dict) -> tuple[list[str], list[str]]:
    """(posts the app does not show, stories it shows that the site does not publish), by title."""

    from src.services.reader.views import reader_id

    published = {reader_id(post.url): post.title for post in export.posts}
    shown = dict(zip(document["articles"]["id"], document["articles"]["title"]))

    return (
        [title for article, title in published.items() if article not in shown],
        [title for article, title in shown.items() if article not in published],
    )


def wait_for_the_app(base: str, export, wait: bool) -> tuple[dict, list[str], list[str]]:

    for attempt in range(SHOWN_SECONDS // 5 + 1):

        status, document = call(base, "GET", "/map/articles")

        if status == 200:
            absent, extra = compare(export, document)
            if not (absent or extra) or not wait or attempt == SHOWN_SECONDS // 5:
                return document, absent, extra

        elif attempt == SHOWN_SECONDS // 5:
            raise Stop(f"The app's map does not answer ({status or 'no answer'}): {detail(document)}")

        pause(5)

    raise AssertionError("unreachable")


def build_prototype(export, document: dict, folder: Path) -> int:

    from src.config.wordpress_labels import section_of
    from src.services.reader.views import reader_id

    spec = importlib.util.spec_from_file_location("build_stories", PROTOTYPE / "build_stories.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)

    columns, names = document["articles"], document["entities"]
    keys = [topic["key"] for topic in document["topics"]]
    place = {article: i for i, article in enumerate(columns["id"])}

    articles, entities = [], []

    for post in export.posts:

        i = place.get(reader_id(post.url))

        if i is None or not post.published_at:
            continue

        articles.append({
            "url": post.url, "title": post.title, "section": section_of(post.url), "published": post.published_at,
            "words": len(post.text.split()),
            # Its words, for the prototype's Escuchar (2026-12-02); not in git.
            "text": post.text,
            # The site's own topic, where ours gave none, only places a story.
            "topics": [] if columns["approx"][i] == "wordpress_topic" else [keys[t] for t in columns["t"][i]],
        })
        entities.extend(
            {"url": post.url, "name": names[e]["n"], "kind": KINDS.get(names[e]["t"], "")} for e in columns["e"][i]
        )

    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))["posts"]

    return builder.build(articles, entities, manifest, folder, PROTOTYPE)


# ----------------------------------------------------------------------


def update(args) -> int:

    base = args.backend.rstrip("/")
    started = time.monotonic()

    print("The published flow: what inspiringnews.ai has published, into the app", flush=True)
    site = update_site(args, base)

    news = True

    if getattr(args, "site_only", False):
        pass  # update_site: the discovery flow is update_news's
    elif args.no_news:
        print("The discovery flow: skipped (--no-news).", flush=True)
    elif args.dry_run:
        print("The discovery flow: the news discovery proposes", flush=True)
        print(f"8. The news: would read {update_news.describe(update_news.options_of(args))}.")
    else:
        print("The discovery flow: the news discovery proposes", flush=True)
        body = update_news.options_of(args)
        print(f"8. The news: {update_news.describe(body)}", flush=True)
        news = update_news.bring_in(base, body, call, pause, Stop)

    if args.dry_run:
        print("Nothing was changed (--dry-run).")
        return 0

    took = f"{time.monotonic() - started:.0f} s"

    if site and news:
        print(f"Done in {took}: the app shows exactly what the site publishes"
              + ("." if args.no_news else ", and the news are in the database."))
    else:
        print(f"Finished in {took}, NOT complete: see above, then run it again.")

    return 0 if site and news else 1


def update_site(args, base: str) -> bool:
    """
    The published flow, steps 1-7: the site's posts into the app, then the
    universe onto the site. True when the app and the site agree, with every
    photo downloaded, the prototype rebuilt and the universe published (or
    rightly skipped). A dry run only plans.
    """

    print("1. The site", flush=True)
    export = read_posts()

    print("2. The services", flush=True)
    folder = photos_folder()

    if args.no_start:
        # The GitHub runner starts its own (.github/workflows/universe.yml):
        # starting the dev stack there too would be a second Neo4j, empty.
        missing = missing_services(base)
        if missing:
            raise Stop(f"Not answering at {base}: {', '.join(missing)} (--no-start: nothing is started here).")
        print("  Neo4j, inference and the backend are running.")
    else:
        start_services(base)

    print("3. What there is to do", flush=True)
    plan = ask(base, export, args, dry=True)
    show_plan(plan)

    if args.dry_run:
        if not args.no_universe:
            site = publisher.configured(setting)
            print(f"7. The universe: would be published to {site.url}." if site else
                  "7. The universe: would be skipped (no WordPress administrator's application password set).")
        return True

    print("4. The photos", flush=True)
    try:
        photos = get_photos(export, folder)
    except (OSError, ValueError) as error:
        # A story without its photo is better than no story.
        print(f"    FAILED: {error}")
        photos = False

    print("5. The posts", flush=True)
    ask(base, export, args, dry=False)
    state = follow(base)
    failed = state["summary"]["failed"]
    print(f"  {state['summary']['broughtIn']} brought in, {failed} failed.")

    print("6. The app", flush=True)
    document, absent, extra = wait_for_the_app(base, export, wait=not failed)

    prototype = True
    if args.no_prototype:
        print("  The mobile prototype: skipped (--no-prototype).")
    else:
        try:
            print(f"  The mobile prototype has {build_prototype(export, document, folder)} stories (the ones with a category and a photo).")
        except (OSError, ValueError, KeyError) as error:
            print(f"  FAILED: the mobile prototype was not rebuilt: {error}")
            prototype = False

    local = sum(1 for image in document["articles"]["img"] if image and image.startswith("/images/"))
    print(f"  The app shows {document['count']} stories, {local} with their photo from here.")

    for title in absent[:10]:
        print(f"    not shown: {title[:90]}")
    for title in extra[:10]:
        print(f"    not on the site: {title[:90]}")

    if extra and not failed:
        print("  It shows stories the site does not publish: set MAP_SITE_ONLY=true in backend/.env, then\n  "
              + " ".join([*COMPOSE, "up", "-d", "--no-deps", "backend"]))

    agrees = not (failed or absent or extra)

    universe = publish_the_universe(base, args, agrees=agrees)

    return agrees and photos and prototype and universe


def publish_the_universe(base: str, args, agrees: bool) -> bool:
    """Step 7. False only when it should have published and did not."""

    if args.no_universe:
        print("7. The universe on the site: skipped (--no-universe).", flush=True)
        return True

    site = publisher.configured(setting)

    if site is None:
        print("7. The universe on the site: skipped (no WordPress administrator's application password set: "
              "UNIVERSE_WORDPRESS_USER and UNIVERSE_WORDPRESS_APP_PASSWORD, wordpress/README.md).", flush=True)
        return True

    print(f"7. The universe on the site: {site.url}", flush=True)

    # Never a universe of half the posts: it waits for the run that gets them all.
    if not agrees:
        print("  Not published: the app and the site do not agree yet (see 6).")
        return False

    try:
        # The site's own photo files, not copies of them (2026-12-14).
        published = publisher.publish(f"{base}/map", site, log=lambda line: print("  " + line.strip()),
                                      at_site=publisher.site_photos())
    except publisher.NotInstalled as missing:
        print(f"  Skipped: {missing}")
        return True
    except (publisher.PublishFailed, export_universe.ExportFailed) as failed:
        print(f"  FAILED: {failed}")
        return False

    if published["published"]:
        print(f"  Published: release {published['release']}, {published['stories']} stories.")

    return True


def options(description: str, news: bool = True) -> argparse.ArgumentParser:
    """
    The command's options: both flows' (update_app), or the published
    flow's alone (update_site, `news=False`).
    """

    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="only say what it would do (it still starts what it needs)")
    parser.add_argument("--allow-removals", action="store_true", help="take down however many posts the site no longer publishes")
    parser.add_argument("--replace-checked", action="store_true", help="bring in again the posts fact-checked before, without their verdict")
    parser.add_argument("--backend", default=os.environ.get("BACKEND_URL", LOCAL), help=f"default {LOCAL}")
    if news:
        parser.add_argument("--no-news", action="store_true",
                            help="only the published flow: not the news the discovery flow proposes")
    parser.add_argument("--no-start", action="store_true",
                        help="never start Neo4j, inference or the backend: stop if one is not answering (the GitHub runner)")
    parser.add_argument("--no-prototype", action="store_true", help="leave the mobile prototype as it is")
    parser.add_argument("--no-universe", action="store_true", help="do not publish the universe on the site")
    if news:
        update_news.add_options(parser)

    return parser


def run(args) -> int:
    """`update`, with what stops it said once."""

    try:
        return update(args)
    except Stop as stop:
        print(f"\nStopped: {stop}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped here. A post being brought in carries on in the backend; run it again for the rest.", file=sys.stderr)
        return 130


def main(argv=None) -> int:

    return run(options(__doc__).parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
