#!/usr/bin/env python3
"""
The universe on a WordPress site, end to end (2026-12-10): the plugin in
wordpress/inspiring-news-universe/ on a WordPress of its own in Docker, the
universe published to it by scripts/publish_universe.py, and the page a
reader opens, in headless Chrome.

    python3 scripts/e2e_wordpress.py           # or ./scripts/check.sh wordpress
    python3 scripts/e2e_wordpress.py --keep    # leave the site running to look at

It needs Docker (it pulls wordpress, wordpress:cli and mariadb the first
time), Node with universe/node_modules, Chrome and uv, and it touches
nothing of the stack's: its own containers, network and volumes, on a free
port of 127.0.0.1, removed at the end. The stories are synthetic
(scripts/news_map_fixture.py --offline) with a few photos of its own;
GitHub is a stub on the Docker network's gateway, which the plugin is
pointed at by a must-use plugin written only into this site.

What it checks:

- the plugin's API: the state only for an administrator; a release with a
  .php, a hidden file, a path out of its folder, a bad id, or not a zip,
  refused; a photo that is not the image its name says, refused;
- publishing: the release live and served as sent, every photo in the shared
  folder, /open pointing at it; the same thing twice sends nothing; --check
  says when the site's posts change;
- the page with [inspiring_news_universe]: the universe drawn in its frame,
  every story, the photos, search answered in the browser, and no request
  to the backend or to WordPress's API;
- asking for an update: nothing without a token or for a draft; two posts
  published, one request, to the workflow's dispatch with the token; taking
  a post down asks again;
- three releases kept, a photo none of them shows removed;
- photos the site already has (2026-12-14): a release that points at a file
  in the site's own uploads sends no copy, names the site's address, and the
  page shows the photo from there;
- deleting the plugin removes its settings and its files.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import e2e  # noqa: E402
import preview_universe as preview  # noqa: E402
import publish_universe as publisher  # noqa: E402
from e2e_universe import WEBGL, open_page  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "wordpress" / "inspiring-news-universe"

WORDPRESS = "wordpress:6-php8.2-apache"
CLI = "wordpress:cli-php8.2"
DATABASE = "mariadb:11"

STORIES = 120
PHOTOS = 8
API = "/wp-json/inspiring-universe/v1"


def png(red: int, green: int, blue: int, size: int = 24) -> bytes:
    """A real PNG of one colour, so the browser has something to draw."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + bytes((red, green, blue)) * size for _ in range(size))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class Site:
    """A WordPress of its own in Docker: database, site, and wp-cli beside them."""

    def __init__(self, tag: str):

        self.tag = tag
        self.network = f"{tag}-net"
        self.db = f"{tag}-db"
        self.web = f"{tag}-wp"
        self.port = e2e.free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.db_env = ["-e", f"WORDPRESS_DB_HOST={self.db}", "-e", "WORDPRESS_DB_USER=wp", "-e", "WORDPRESS_DB_PASSWORD=wp-e2e",
                       "-e", "WORDPRESS_DB_NAME=wp"]

    def docker(self, *args: str, check: bool = True, stdin: str | None = None) -> str:

        done = subprocess.run(["docker", *args], capture_output=True, text=True, input=stdin)
        if check and done.returncode:
            raise RuntimeError(f"docker {' '.join(args[:3])}...: {done.stderr.strip()[-600:]}")

        return done.stdout.strip()

    def wp(self, *args: str) -> str:

        return self.docker("run", "--rm", "--network", self.network, "--volumes-from", self.web, "--user", "33:33",
                           *self.db_env, "-e", "HOME=/tmp", CLI, "wp", *args)

    def start(self) -> None:

        self.docker("network", "create", self.network)
        self.docker("run", "-d", "--name", self.db, "--network", self.network, "-e", "MARIADB_ROOT_PASSWORD=root-e2e",
                    "-e", "MARIADB_DATABASE=wp", "-e", "MARIADB_USER=wp", "-e", "MARIADB_PASSWORD=wp-e2e", DATABASE)
        # Application passwords over plain HTTP need a local environment; the
        # cron runs only when asked (wp cron event run), never on a visit.
        self.docker("run", "-d", "--name", self.web, "--network", self.network, "-p", f"127.0.0.1:{self.port}:80",
                    *self.db_env, "-e", "WORDPRESS_CONFIG_EXTRA=define('WP_ENVIRONMENT_TYPE','local'); define('DISABLE_WP_CRON',true);",
                    "-v", f"{PLUGIN}:/var/www/html/wp-content/plugins/inspiring-news-universe:ro", WORDPRESS)

        for _ in range(60):
            try:
                if e2e.get(f"{self.url}/wp-admin/install.php")[0] == 200:
                    break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                pass  # still starting
            time.sleep(2)
        else:
            raise RuntimeError("WordPress did not come up")

        for attempt in range(10):
            try:
                self.wp("core", "install", f"--url={self.url}", "--title=Universe e2e", "--admin_user=admin",
                        f"--admin_password={base64.urlsafe_b64encode(os.urandom(15)).decode()}",
                        "--admin_email=admin@example.invalid", "--skip-email")
                break
            except RuntimeError:
                if attempt == 9:
                    raise
                time.sleep(3)

        self.wp("rewrite", "structure", "/%postname%/", "--hard")
        self.wp("plugin", "activate", "inspiring-news-universe")

    def gateway(self) -> str:

        return self.docker("network", "inspect", self.network, "-f", "{{(index .IPAM.Config 0).Gateway}}")

    def write(self, path: str, content: str) -> None:

        self.docker("exec", "-i", self.web, "sh", "-c", f"mkdir -p \"$(dirname {path})\" && cat > {path} && chown -R www-data:www-data \"$(dirname {path})\"",
                    stdin=content)

    def files(self, pattern: str) -> list[str]:
        """The names `ls -d <pattern>` finds in the plugin's folder, without the empty index.html files."""

        found = self.docker("exec", self.web, "sh", "-c",
                            f"cd /var/www/html/wp-content/uploads/inspiring-universe 2>/dev/null && ls -d {pattern} 2>/dev/null", check=False)

        return [Path(name).name for name in found.split() if Path(name).name != "index.html"]

    def stop(self) -> None:

        for name in (self.web, self.db):
            self.docker("rm", "-fv", name, check=False)
        self.docker("network", "rm", self.network, check=False)


def ask(url: str, method: str = "GET", body: bytes | None = None, kind: str | None = None, auth: str | None = None) -> tuple[int, object]:
    """Status and JSON (or the Location of a redirect), redirects not followed."""

    request = urllib.request.Request(url, data=body, method=method)
    if kind:
        request.add_header("Content-Type", kind)
    if auth:
        request.add_header("Authorization", auth)
    opener = urllib.request.build_opener(e2e._NoRedirect)

    try:
        with opener.open(request, timeout=60) as answer:
            status, data, headers = answer.status, answer.read(), answer.headers
    except urllib.error.HTTPError as error:
        status, data, headers = error.code, error.read(), error.headers

    if status in (301, 302):
        return status, headers.get("Location")
    try:
        return status, json.loads(data or b"null")
    except ValueError:
        return status, data[:200]


def zipped(files: dict[str, str]) -> bytes:

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)

    return buffer.getvalue()


class GitHub(BaseHTTPRequestHandler):
    """Stands in for api.github.com: every dispatch recorded, answered 204 as GitHub does."""

    calls: list[dict] = []

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        GitHub.calls.append({"path": self.path, "auth": self.headers.get("Authorization"),
                             "version": self.headers.get("X-GitHub-Api-Version"), "body": json.loads(body or b"null")})
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def stories() -> tuple[dict, dict]:
    """The synthetic map, a photo on every story, and what the backend answers for it."""

    made = []
    # Laid out by the site's own sections, as the app lays out its posts (2026-12-14).
    for extra in (["--site"], ["--site", "--offline"]):
        done = subprocess.run(["uv", "run", "python", "../scripts/news_map_fixture.py", str(STORIES), *extra],
                              cwd=ROOT / "backend", capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(f"the synthetic stories could not be made:\n{done.stderr[-800:]}")
        made.append(json.loads(done.stdout))

    document, offline = made
    columns = document["articles"]
    # Every story a photo, from a few files: whichever the list shows first has one.
    columns["img"] = [f"/images/e2e-{i % PHOTOS}.png" for i in range(STORIES)]
    columns["thumb"] = [f"/images/e2e-{i % PHOTOS}-thumb.png" for i in range(STORIES)]

    return document, offline


def backend(document: dict, offline: dict, photos: dict[str, bytes]) -> ThreadingHTTPServer:
    """The backend's /map routes for those stories (scripts/preview_universe.py's), and their photos."""

    e2e.MAP.clear()
    e2e.MAP.update(document)
    stub = ThreadingHTTPServer(("127.0.0.1", 0), e2e.Stub)
    threading.Thread(target=stub.serve_forever, daemon=True).start()
    Universe = preview.handler_for(f"http://127.0.0.1:{stub.server_address[1]}", preview.Local(document, offline["offline"]),
                                   Path(tempfile.gettempdir()))

    class WithPhotos(Universe):
        def do_GET(self):
            name = self.path.removeprefix("/api/map/images/")
            if name in photos:
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(photos[name])))
                self.end_headers()
                self.wfile.write(photos[name])
                return
            super().do_GET()

    server = ThreadingHTTPServer(("127.0.0.1", 0), WithPhotos)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    server.stub = stub

    return server


def page(checks: e2e.Checks, chrome: str, url: str, expected: dict, release: str) -> None:
    """The page with the shortcode, as a reader opens it."""

    frame = "document.querySelector('.inspiring-news-universe iframe')"
    inside = f"{frame}.contentDocument"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:  # Chrome can still be writing it (scripts/e2e.py, close)
        browser = open_page(chrome, profile, url, WEBGL, gpu=True)
        try:
            drawn = browser.until(
                f"!!{frame} && !!{inside} && {inside}.querySelector('#space canvas') !== null"
                f" && ({inside}.querySelector('#loading') === null || {inside}.querySelector('#loading').classList.contains('gone'))",
                timeout=90)
            source = browser.evaluate(f"{frame} && {frame}.src")
            landed = browser.evaluate(f"{inside} && {inside}.location.pathname")
            # The frame opens the address that never changes, which sends it to the current release.
            checks.check("the page shows the universe in its frame, from the current release",
                         drawn and API + "/open" in (source or "") and f"/releases/{release}/" in (landed or ""),
                         f"{source} -> {landed}")

            status = browser.evaluate(f"{inside}.querySelector('#status').textContent") if drawn else None
            # In the browser's language (universe/src/scripts/i18n.ts): Spanish or English.
            checks.check("it holds every story", any(f"{STORIES} {word} {STORIES}" in (status or "") for word in ("of", "de")), status)

            browser.evaluate(f"{inside}.querySelector('#list-button').click()")
            browser.until(f"{inside}.querySelectorAll('#list [data-story] img').length > 0", timeout=20)
            # The first few: the list's photos load lazily, and those past the fold never do here.
            loaded = browser.until(f"[...{inside}.querySelectorAll('#list img')].slice(0, 6).every(i => i.complete && i.naturalWidth > 0)"
                                   f" && {inside}.querySelectorAll('#list img').length > 0", timeout=30)
            shown = browser.evaluate(f"[...{inside}.querySelectorAll('#list img')].map(i => new URL(i.src).pathname).slice(0, 2)")
            checks.check("the photos load from the folder every release shares",
                         loaded and all("/inspiring-universe/images/" in path for path in shown or [None]), str(shown))
            browser.evaluate(f"{inside}.querySelector('#list-overlay').hidden = true")

            query, results = next((q, r) for q, r in expected["search"].items() if r)
            wanted = results[0].get("name") or results[0].get("title")
            browser.evaluate(f"(() => {{ const box = {inside}.querySelector('#search-input'); box.focus(); box.value = {json.dumps(query)};"
                             " box.dispatchEvent(new Event('input', {bubbles: true})); })()")
            found = browser.until(f"[...{inside}.querySelectorAll('#search-results [data-i]')].some(o => o.textContent.includes({json.dumps(wanted)}))",
                                  timeout=20)
            checks.check("the search answers in the browser, as the backend would", found, f"{query} -> {wanted}")

            asked = browser.evaluate(f"{inside}.defaultView.performance.getEntriesByType('resource').map(e => new URL(e.name).pathname)") or []
            checks.check("and the frame asks for files only, never the backend or WordPress's API",
                         bool(asked) and not any(path.startswith("/api/") or "/wp-json/" in path for path in asked),
                         str([path for path in asked if path.endswith(".json")][:5]))
        finally:
            browser.close()


def photos_from_the_site(checks: e2e.Checks, chrome: str, url: str) -> None:
    """The page again, its photos now the site's own files in its uploads."""

    frame = "document.querySelector('.inspiring-news-universe iframe')"
    inside = f"{frame}.contentDocument"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:  # Chrome can still be writing it (scripts/e2e.py, close)
        browser = open_page(chrome, profile, url, WEBGL, gpu=True)
        try:
            browser.until(
                f"!!{frame} && !!{inside} && {inside}.querySelector('#space canvas') !== null"
                f" && ({inside}.querySelector('#loading') === null || {inside}.querySelector('#loading').classList.contains('gone'))",
                timeout=90)
            browser.evaluate(f"{inside}.querySelector('#list-button').click()")
            browser.until(f"{inside}.querySelectorAll('#list [data-story] img').length > 0", timeout=20)
            loaded = browser.until(f"[...{inside}.querySelectorAll('#list img')].slice(0, 6).every(i => i.complete && i.naturalWidth > 0)"
                                   f" && {inside}.querySelectorAll('#list img').length > 0", timeout=30)
            shown = browser.evaluate(f"[...{inside}.querySelectorAll('#list img')].map(i => new URL(i.src).pathname).slice(0, 2)")
            checks.check("and the page shows them from the site's own uploads",
                         loaded and all(path.startswith("/wp-content/uploads/") and "/inspiring-universe/" not in path for path in shown or [None]),
                         str(shown))
        finally:
            browser.close()


def run(checks: e2e.Checks, site: Site, chrome: str, map_url: str, expected: dict, photos: dict[str, bytes]) -> None:

    password = site.wp("user", "application-password", "create", "admin", "e2e", "--porcelain")
    auth = "Basic " + base64.b64encode(f"admin:{password}".encode()).decode()
    publish = publisher.Site(site.url, "admin", password)
    quiet = lambda line: None  # noqa: E731

    # --- The API: who may, and what is refused ---------------------------
    checks.check("the plugin's API is there", ask(f"{site.url}/wp-json/")[1].get("namespaces", []).count("inspiring-universe/v1") == 1)
    checks.check("its state is an administrator's only", ask(f"{site.url}{API}/state")[0] == 401)
    status, answer = ask(f"{site.url}{API}/open")
    checks.check("nothing to open before the first release", status == 404 and isinstance(answer, dict) and answer.get("code") == "inu_none",
                 f"{status} {answer}")

    whole = {"index.html": "<html></html>", "data/articles.json": "{}", "data/search.json": "{}", "release.json": "{}"}
    for name, archive, release in (
        ("a .php file", zipped({**whole, "x.php": "<?php echo 1;"}), "20261210T000000Z-00000001"),
        ("a hidden file (.htaccess)", zipped({**whole, ".htaccess": "Options +ExecCGI"}), "20261210T000000Z-00000002"),
        ("a path out of its folder", zipped({**whole, "../../evil.html": "x"}), "20261210T000000Z-00000003"),
        ("a release without its data", zipped({"index.html": "<html></html>"}), "20261210T000000Z-00000004"),
        ("a bad release id", zipped(whole), "../../x"),
        ("a body that is not a zip", b"hello", "20261210T000000Z-00000005"),
    ):
        status, answer = ask(f"{site.url}{API}/releases?id={release}", "POST", archive, "application/zip", auth)
        checks.check(f"a release with {name} is refused", status == 422, f"{status} {answer}")

    status, _ = ask(f"{site.url}{API}/photos/fake.png", "POST", b"<?php echo 1; ?>", "image/png", auth)
    checks.check("a photo that is not the image its name says is refused", status == 422, str(status))
    status, _ = ask(f"{site.url}{API}/photos/x.php", "POST", photos["e2e-0.png"], "image/png", auth)
    checks.check("a photo named .php is refused", status in (404, 422), str(status))
    checks.check("and nothing refused was written", not site.files("releases/* images/*"), str(site.files("releases/* images/*")))

    # --- Publishing --------------------------------------------------------
    done = publisher.publish(map_url, publish, log=quiet)
    state = ask(f"{site.url}{API}/state", auth=auth)[1]
    checks.check("the release is published and current", done["published"] and state["release"] == done["release"], str(done))
    checks.check("with every photo, in the folder every release shares", sorted(state["photos"]) == sorted(photos), f"{len(state['photos'])} of {len(photos)}")
    status, where = ask(f"{site.url}{API}/open")
    checks.check("anyone is sent to it by /open", status == 302 and done["release"] in (where or ""), str(where))
    checks.check("the same thing twice sends nothing", not publisher.publish(map_url, publish, log=quiet)["published"])

    checks.check("--check: the release is of these posts", publisher.check(publish, log=quiet) or publisher.code_fingerprint() is None)

    # --- The page ------------------------------------------------------------
    site.wp("post", "create", "--post_type=page", "--post_status=publish", "--post_title=Universo", "--post_name=universo",
            "--post_content=[inspiring_news_universe]")
    page(checks, chrome, f"{site.url}/universo/", expected, done["release"])

    # A story linked to from the page opens in the universe, with the last
    # month and a language; nothing else is carried on, For you no more
    # (2026-12-14).
    status, where = ask(f"{site.url}{API}/open?story=0000000000000003&mode=month&lang=en&x=<script>")
    checks.check("a link to a story is carried on to the release, with its month and language, and nothing else",
                 status == 302 and (where or "").endswith(f"/releases/{done['release']}/index.html?story=0000000000000003&mode=month&lang=en"),
                 str(where))
    status, where = ask(f"{site.url}{API}/open?story=0000000000000003&mode=foryou&lang=fr")
    checks.check("and For you, gone, or a language the universe does not speak, is not",
                 status == 302 and (where or "").endswith(f"/releases/{done['release']}/index.html?story=0000000000000003"),
                 str(where))

    # --- Asking for an update ------------------------------------------------
    github = ThreadingHTTPServer((site.gateway(), 0), GitHub)
    threading.Thread(target=github.serve_forever, daemon=True).start()
    site.write("/var/www/html/wp-content/mu-plugins/e2e-github.php",
               "<?php\n// This test site only: the plugin asks a stub instead of api.github.com.\n"
               f"add_filter( 'inspiring_universe_github_api', function () {{ return 'http://{site.gateway()}:{github.server_address[1]}'; }} );\n")
    scheduled = lambda: int(site.wp("cron", "event", "list", "--hook=inspiring_universe_request_update", "--format=count") or 0)  # noqa: E731

    site.wp("post", "create", "--post_status=publish", "--post_title=Sin token", "--porcelain")
    checks.check("without a token, a publication asks for nothing", scheduled() == 0)
    site.wp("option", "update", "inspiring_universe_settings", "--format=json",
            json.dumps({"repo": "example/universe", "workflow": "universe.yml", "ref": "main", "token": "github_pat_E2E_ONLY"}))
    draft = site.wp("post", "create", "--post_status=draft", "--post_title=Un borrador", "--porcelain")
    checks.check("a draft asks for nothing", scheduled() == 0)
    first = site.wp("post", "create", "--post_status=publish", "--post_title=Primera", "--porcelain")
    site.wp("post", "create", "--post_status=publish", "--post_title=Segunda", "--porcelain")
    checks.check("two posts published make one request", scheduled() == 1)
    site.wp("cron", "event", "run", "inspiring_universe_request_update")
    call = GitHub.calls[0] if len(GitHub.calls) == 1 else {}
    checks.check("which starts the workflow, with the token, on the branch",
                 call.get("path") == "/repos/example/universe/actions/workflows/universe.yml/dispatches"
                 and call.get("auth") == "Bearer github_pat_E2E_ONLY" and call.get("body") == {"ref": "main"}
                 and call.get("version") == "2022-11-28", str(GitHub.calls))
    last = json.loads(site.wp("option", "get", "inspiring_universe_last_request", "--format=json"))
    checks.check("and the site says it was started", last.get("ok") is True and last.get("code") == 204, str(last))
    site.wp("post", "update", draft, "--post_title=Un borrador cambiado")
    checks.check("a change to a draft asks for nothing", scheduled() == 0)
    site.wp("post", "update", first, "--post_status=draft")
    checks.check("taking a post down asks again", scheduled() == 1)
    github.shutdown()

    checks.check("--check: the site's posts changed", not publisher.check(publish, log=quiet))

    # --- What is kept ----------------------------------------------------------
    orphan = png(0, 0, 0)
    ask(f"{site.url}{API}/photos/zzz-orphan.png", "POST", orphan, "image/png", auth)
    releases = []
    for _ in range(3):
        time.sleep(1.1)  # a release id is to the second
        releases.append(publisher.publish(map_url, publish, force=True, log=quiet)["release"])
    kept = site.files("releases/*")
    checks.check("the last three releases are kept", sorted(kept) == sorted(releases), f"{len(kept)}: {kept}")
    checks.check("a photo none of them shows is removed, theirs kept", sorted(site.files("images/*")) == sorted(photos),
                 str(len(site.files("images/*"))))

    # --- Photos the site already has (2026-12-14) --------------------------------
    # A post's photo is in the site's uploads already, at the sizes WordPress
    # made: the release points at that file rather than holding a copy.
    upload = urllib.request.Request(f"{site.url}/wp-json/wp/v2/media", data=png(239, 253, 45, size=48), method="POST",
                                    headers={"Authorization": auth, "Content-Type": "image/png",
                                             "Content-Disposition": 'attachment; filename="e2e-site-photo.png"'})
    with urllib.request.urlopen(upload, timeout=60) as answer:
        address = json.load(answer)["source_url"]
    time.sleep(1.1)  # a release id is to the second
    done = publisher.publish(map_url, publish, log=quiet, at_site={name: address for name in photos})
    state = ask(f"{site.url}{API}/state", auth=auth)[1]
    checks.check("a release over photos the site already has sends none of them",
                 done["published"] and done["photosSent"] == 0 and done["photosAtSite"] == len(photos) and state["meta"]["photos"] == [],
                 str({key: done.get(key) for key in ("published", "photosSent", "photosAtSite")}))
    served = urllib.request.urlopen(f"{state['releasesUrl'].rstrip('/')}/{done['release']}/data/articles.json", timeout=60).read().decode("utf-8")
    checks.check("and names the site's own file where it named the copy", address in served and '"/images/' not in served, address)
    photos_from_the_site(checks, chrome, f"{site.url}/universo/")

    site.wp("plugin", "uninstall", "inspiring-news-universe", "--deactivate", "--skip-delete")
    gone = not site.files(".") and site.wp("option", "list", "--search=inspiring_universe_*", "--format=count") == "0"
    checks.check("deleting the plugin removes its settings and its files", gone)


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(description="The universe on a WordPress site, end to end, in Docker.")
    parser.add_argument("--keep", action="store_true", help="leave the WordPress running at the end")
    args = parser.parse_args(argv)

    chrome = e2e.find_chrome()
    if chrome is None:
        print("No Chrome or Chromium found (set CHROME to its path): these checks need one.", file=sys.stderr)
        return 2
    if shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode:
        print("Docker is not running: these checks start a WordPress in it.", file=sys.stderr)
        return 2

    print(f"Placing {STORIES} synthetic stories, {PHOTOS} with photos...")
    document, offline = stories()
    colours = [(239, 253, 45), (40, 120, 200), (200, 60, 90), (30, 160, 90)]
    photos = {}
    for i in range(PHOTOS):
        photos[f"e2e-{i}.png"] = png(*colours[i % 4], size=48)
        photos[f"e2e-{i}-thumb.png"] = png(*colours[i % 4])
    server = backend(document, offline, photos)
    map_url = f"http://127.0.0.1:{server.server_address[1]}/api/map"

    site = Site(f"inu-e2e-{os.getpid()}")
    checks = e2e.Checks()

    try:
        print("Starting a WordPress of its own in Docker...")
        site.start()
        print(f"Checking at {site.url}...")
        run(checks, site, chrome, map_url, offline["expected"], photos)
    except Exception as failed:  # noqa: BLE001 - whatever stopped it is a failed check, said, and the site is still removed
        checks.check("the run got through", False, f"{type(failed).__name__}: {failed}")
    finally:
        server.shutdown()
        server.stub.shutdown()
        if args.keep:
            print(f"Left running at {site.url} (docker rm -fv {site.web} {site.db}; docker network rm {site.network}).")
        else:
            site.stop()

    print(f"\n{'All WordPress checks passed.' if not checks.failed else f'{checks.failed} WordPress check(s) failed.'}")

    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
