#!/usr/bin/env python3
"""
The universe onto the site (2026-12-10): exported from the backend, built,
and sent to the WordPress plugin that shows it (wordpress/README.md;
docs/decisions/deployment.md, "The universe on the site").

    python3 scripts/publish_universe.py              # from http://localhost:8000/map to WORDPRESS_URL
    python3 scripts/publish_universe.py --dry-run    # build it here, send nothing
    python3 scripts/publish_universe.py --check      # only: has the site, or the code, changed since?

Step 7 of scripts/update_app.py, the published flow's last (also
./scripts/update_site.sh), runs it after each update, on this machine
or on the GitHub runner (.github/workflows/universe.yml).

1. Asks the plugin where a release goes and which photos it holds
   (GET /wp-json/inspiring-universe/v1/state), signed in as an administrator
   with one of its application passwords (never the account's own):
   UNIVERSE_WORDPRESS_USER and UNIVERSE_WORDPRESS_APP_PASSWORD, else
   WORDPRESS_USER and WORDPRESS_APP_PASSWORD, from the environment or
   backend/.env.
2. Exports the universe's data from the backend (scripts/export_universe.py).
3. Builds the universe static (PUBLIC_UNIVERSE_STATIC=1) for the release's
   folder on the site, with Node.
4. Sends the photos the site does not hold yet, one by one, then the release
   as one zip; the plugin makes it the current one in one step. Since
   2026-12-14 a photo the site already has (every post's own, at the sizes
   WordPress made) is not sent: the release names the site's own file
   (site_photos; --send-photos for copies, as before).
5. Reads the release back from the site, as a reader would, and compares.

Nothing is sent when the site already shows exactly this (the same data,
the same code, the same posts on the site), unless --force.

`--check` exits 0 when neither the site's posts nor the code have changed
since the release the site shows, 3 when they have (or it shows none): the
runner asks before starting anything (the posts' list is public, the
plugin's state is not). Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / "backend" / ".env"
UNIVERSE = ROOT / "universe"

sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_universe  # noqa: E402

DEFAULT_MAP = "http://localhost:8000/map"
API = "inspiring-universe/v1"
TIMEOUT = 120.0
WORKERS = 4

# What decides what the universe shows: if none of it changed and neither did
# the site's posts, a new update would publish the same thing.
CODE = ("universe", "backend/src", "backend/data/sources", "backend/uv.lock", "inference/src", "inference/uv.lock",
        "research/wordpress-import/data/wordpress-labels.json", "scripts/export_universe.py",
        "scripts/publish_universe.py", "scripts/update_app.py")

PHOTO_TYPES = {"webp": "image/webp", "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif",
               "avif": "image/avif"}

NEEDS_UPDATE = 3


class PublishFailed(RuntimeError):
    """Why nothing (more) was published."""


class NotInstalled(PublishFailed):
    """The site has no plugin to publish to."""


def setting(name: str) -> str | None:
    """From the environment, else backend/.env (as scripts/update_app.py reads it). Never printed."""

    if os.environ.get(name):
        return os.environ[name]

    found = None

    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            key, sign, value = line.partition("=")
            if sign and key.strip() == name:
                found = value.strip()

    if found and found[0] in "'\"" and found.endswith(found[0]) and len(found) > 1:
        return found[1:-1] or None

    return found or None


# Which of the site's own files stands for each copy the map names
# (scripts/wordpress_images.py downloads them, optimize_map_photos.py makes
# the WebP ones): the same size, and for the 480 px copy, which WordPress
# does not make, its 768 px one. Measured on 2026-12-14, the site's files are
# WebP already and weigh what the copies weigh (median 6, 44 and 86 KB
# against 6, 43 and 85); only the hover card's photo is heavier (44 KB, not 16).
SITE_SIZE = {"thumbnail_webp": "thumbnail", "thumbnail": "thumbnail", "small_webp": "medium_large",
             "medium_large_webp": "medium_large", "medium_large": "medium_large", "full_webp": "full", "full": "full"}


def web_address(url: str) -> str:
    """
    An address as an <img> can carry it: a file name WordPress kept as
    uploaded ("¡Un-Entrenamiento-Hoy-....png") percent-encoded, one already
    encoded left as it is (scripts/wordpress_images.py, address).
    """

    parts = urllib.parse.urlsplit(url)

    return parts._replace(path=urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=-._~")).geturl()


def site_photos(folder: Path | None = None) -> dict[str, str]:
    """
    Every photo file the map can name -> the site's own file of that size
    (2026-12-14, asked for by the author: the site already has every photo,
    so the universe on it points at them rather than holding copies: about
    62 MB for the 157 posts of that day). Read from the photos' manifest
    (MAP_IMAGES_DIR); empty without one, and a copy whose size the site does
    not have, or that two of the site's files would claim, is left out, so it
    is sent as before.
    """

    if folder is None:
        named = setting("MAP_IMAGES_DIR")
        if not named:
            return {}
        # backend/.env names it from backend/, as scripts/update_app.py reads it.
        folder = (ROOT / "backend" / named).resolve()

    try:
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

    found: dict[str, set[str]] = {}

    for entry in (manifest.get("posts") or {}).values():
        for photo in (entry or {}).get("images") or []:
            sizes = photo.get("sizes") or {}
            for kind, name in (photo.get("files") or {}).items():
                size = SITE_SIZE.get(kind)
                address = photo.get("url") if size == "full" else (sizes.get(size) or {}).get("url") if size else None
                if isinstance(name, str) and export_universe.IMAGE_FILE.match(name) and isinstance(address, str) \
                        and address.startswith(("https://", "http://")):
                    found.setdefault(name, set()).add(web_address(address))

    return {name: next(iter(addresses)) for name, addresses in found.items() if len(addresses) == 1}


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the password to wherever it points: refused, and said."""

    def redirect_request(self, request, fp, code, message, headers, new_url):
        raise PublishFailed(f"{request.full_url} redirects to {new_url}: set WORDPRESS_URL to the address it ends at.")


class Site:
    """The WordPress site and its plugin's REST API."""

    def __init__(self, url: str, user: str | None, password: str | None):

        self.url = url.rstrip("/")
        self.user = user
        self.password = password
        self.opener = urllib.request.build_opener(NoRedirects)

    def request(self, method: str, path: str, body: bytes | None = None, kind: str | None = None,
                signed: bool = True) -> tuple[int, bytes]:

        request = urllib.request.Request(path if path.startswith("http") else self.url + path, data=body, method=method)
        request.add_header("User-Agent", "inspiring-news-universe-publisher")
        request.add_header("Accept-Encoding", "identity")

        if kind:
            request.add_header("Content-Type", kind)

        if signed:
            if not (self.user and self.password):
                raise PublishFailed("Set UNIVERSE_WORDPRESS_USER and UNIVERSE_WORDPRESS_APP_PASSWORD (or WORDPRESS_USER and "
                                    "WORDPRESS_APP_PASSWORD): an administrator and one of its application passwords.")
            token = base64.b64encode(f"{self.user}:{self.password}".encode("utf-8")).decode("ascii")
            request.add_header("Authorization", f"Basic {token}")

        for attempt in range(3):
            try:
                with self.opener.open(request, timeout=TIMEOUT) as answer:
                    return answer.status, answer.read()
            except urllib.error.HTTPError as error:
                if error.code < 500 or attempt == 2:
                    return error.code, error.read()
            except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
                if attempt == 2:
                    raise PublishFailed(f"{self.url} did not answer: {error}") from error
            time.sleep(2 + 3 * attempt)

        raise PublishFailed(f"{self.url} did not answer")

    def api(self, method: str, path: str, body: bytes | None = None, kind: str | None = None) -> dict:

        status, data = self.request(method, f"/wp-json/{API}{path}", body, kind)

        try:
            answer = json.loads(data or b"null")
        except ValueError:
            answer = None

        if status in (200, 201):
            return answer

        reason = answer.get("message") if isinstance(answer, dict) else (data or b"")[:200].decode("utf-8", "replace")

        if status == 404 and isinstance(answer, dict) and answer.get("code") == "rest_no_route":
            raise NotInstalled(f"{self.url} has no Inspiring News Universe plugin active (wordpress/README.md).")
        if status in (401, 403):
            raise PublishFailed(f"{self.url} refused the WordPress user and application password ({status}: {reason}). "
                                "The user must be an administrator, the password one of its application passwords.")

        raise PublishFailed(f"{method} {path}: {status} {reason}")


# ----------------------------------------------------------------------
# What changed
# ----------------------------------------------------------------------


def site_fingerprint(site: Site) -> str:
    """The site's published posts as its public API lists them: which, where, and when last changed."""

    posts = []

    for page in range(1, 100):
        query = urllib.parse.urlencode({"per_page": 100, "page": page, "orderby": "id", "order": "asc",
                                        "_fields": "id,link,modified_gmt"})
        status, data = site.request("GET", f"/wp-json/wp/v2/posts?{query}", signed=False)

        if status == 400 and page > 1:
            break
        if status != 200:
            raise PublishFailed(f"{site.url}'s list of posts answered {status}")

        found = json.loads(data)
        posts.extend((post["id"], post["link"], post["modified_gmt"]) for post in found)

        if len(found) < 100:
            break

    return hashlib.sha256(json.dumps(posts).encode("utf-8")).hexdigest()


def code_fingerprint() -> str | None:
    """What git holds of the code that decides the universe, at HEAD. None without git."""

    # ls-tree, not rev-parse: a path git does not hold (a new file, data kept
    # out of a public repository) is left out rather than failing the lot.
    try:
        trees = subprocess.run(["git", "ls-tree", "HEAD", "--", *CODE], cwd=ROOT, capture_output=True, text=True,
                               timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None

    if trees.returncode or not trees.stdout.strip():
        return None

    return hashlib.sha256(trees.stdout.encode("utf-8")).hexdigest()


def content_fingerprint(release: Path, photos: list[str]) -> str:
    """The data exported and the universe's own source, as this machine has them."""

    digest = hashlib.sha256()

    for path in sorted((release / "data").rglob("*.json")):
        if path.name != "export.json":
            digest.update(path.relative_to(release).as_posix().encode("utf-8") + b"\0" + path.read_bytes())

    for name in sorted(photos):
        digest.update(b"photo\0" + name.encode("utf-8"))

    for path in sorted([*(UNIVERSE / "src").rglob("*"), UNIVERSE / "package-lock.json", UNIVERSE / "astro.config.mjs"]):
        if path.is_file():
            digest.update(path.relative_to(UNIVERSE).as_posix().encode("utf-8") + b"\0" + path.read_bytes())

    return digest.hexdigest()


def check(site: Site, log=print) -> bool:
    """True when the site's release is of these posts and this code."""

    state = site.api("GET", "/state")
    meta = state.get("meta") or {}

    if not state.get("release"):
        log("The site shows no universe yet.")
        return False

    posts, code = site_fingerprint(site), code_fingerprint()

    if meta.get("site") != posts:
        log(f"The site's posts changed since release {state['release']}.")
        return False

    if code is None or meta.get("code") != code:
        log(f"The code changed since release {state['release']}." if code else "No git here to compare the code with.")
        return False

    log(f"Release {state['release']} is of these posts and this code: nothing to do.")
    return True


# ----------------------------------------------------------------------
# Building and sending
# ----------------------------------------------------------------------


def build(out: Path, base: str, photos_url: str, log=print) -> None:
    """The universe, built static for `base` (the release's folder on the site), into `out`."""

    if shutil.which("npx") is None:
        raise PublishFailed("Node is needed to build the universe (npx not found): install Node 22.")

    if not (UNIVERSE / "node_modules").exists():
        log("  installing the universe's packages (npm ci)")
        if subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=UNIVERSE, stdout=subprocess.DEVNULL).returncode:
            raise PublishFailed("npm ci failed in universe/")

    env = {**os.environ, "PUBLIC_UNIVERSE_STATIC": "1", "PUBLIC_UNIVERSE_IMAGES": photos_url}
    built = subprocess.run(["npx", "astro", "build", "--outDir", str(out), "--base", base], cwd=UNIVERSE, env=env,
                           capture_output=True, text=True)

    if built.returncode or not (out / "index.html").exists():
        raise PublishFailed(f"The universe did not build:\n{(built.stderr or built.stdout)[-1500:]}")


def release_zip(release: Path, meta: dict) -> bytes:

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(release.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(release).as_posix())
        archive.writestr("release.json", json.dumps(meta, indent=1))

    return buffer.getvalue()


def send_photos(site: Site, photos: Path, names: list[str], log=print) -> int:

    def send(name: str) -> None:
        kind = PHOTO_TYPES[name.rsplit(".", 1)[-1].lower()]
        site.api("POST", f"/photos/{urllib.parse.quote(name)}", (photos / name).read_bytes(), kind)

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(send, names))

    return len(names)


def publish(map_url: str, site: Site, force: bool = False, dry_run: bool = False, keep: Path | None = None,
            log=print, at_site: dict[str, str] | None = None) -> dict:
    """
    Returns what it did: {"published": bool, "release": id or None, ...}.
    `at_site` (site_photos): the photos the site already has, named at their
    own address and never sent.
    """

    state = site.api("GET", "/state")
    releases = urllib.parse.urlsplit(state["releasesUrl"]).path
    photos_url = urllib.parse.urlsplit(state["imagesUrl"]).path
    meta_now = state.get("meta") or {}

    log(f"  the site: {site.url}, release {state.get('release') or 'none yet'}, {len(state.get('photos') or [])} photos")

    with tempfile.TemporaryDirectory(prefix="universe-release-") as work:
        work = Path(work)
        release, photos = work / "release", work / "photos"

        log(f"  exporting from {map_url}")
        summary = export_universe.export(map_url, release, log=lambda line: log("  " + line.strip()), photos_dir=photos,
                                         at_site=at_site)
        names = summary["photoNames"]

        fingerprints = {
            "content": content_fingerprint(release, names),
            "site": site_fingerprint(site),
            "code": code_fingerprint(),
        }

        if not force and all(meta_now.get(key) == value for key, value in fingerprints.items()):
            log(f"  the site already shows exactly this (release {state['release']}): nothing sent")
            return {"published": False, "release": state["release"], "stories": summary["stories"]}

        made = datetime.now(timezone.utc)
        release_id = f"{made:%Y%m%dT%H%M%SZ}-{fingerprints['content'][:8]}"
        base = f"{releases.rstrip('/')}/{release_id}/"

        log(f"  building the universe for {base}")
        # Inside universe/: Astro moves its files into the output with a
        # rename, which fails from one filesystem to another (/tmp, often).
        built = UNIVERSE / ".publish-build" / release_id
        try:
            build(built, base, photos_url, log)
            shutil.copytree(built, release, dirs_exist_ok=True)
        finally:
            shutil.rmtree(built, ignore_errors=True)

        meta = {
            "id": release_id,
            "builtAt": made.isoformat(timespec="seconds"),
            "stories": summary["stories"],
            "texts": summary["texts"],
            "photos": names,
            **fingerprints,
            "by": "github" if os.environ.get("GITHUB_ACTIONS") == "true" else "local",
        }
        archive = release_zip(release, meta)

        if keep:
            shutil.copytree(release, keep / release_id, dirs_exist_ok=True)
            (keep / release_id / "release.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")

        missing = sorted(set(names) - set(state.get("photos") or []))

        if dry_run:
            log(f"  --dry-run: would send {len(missing)} photos and a release of {len(archive) / 1e6:.1f} MB"
                + (f"; {summary['photosAtSite']} photos are the site's own files" if summary.get("photosAtSite") else ""))
            return {"published": False, "release": release_id, "stories": summary["stories"], "dryRun": True}

        upload_max = int(state.get("uploadMax") or 0)

        if upload_max and len(archive) > upload_max:
            raise PublishFailed(f"The release is {len(archive) / 1e6:.1f} MB and the site takes {upload_max / 1e6:.1f} MB at most: "
                                "raise upload_max_filesize and post_max_size in its PHP settings.")

        log(f"  sending {len(missing)} new photos")
        send_photos(site, photos, missing, log)

        log(f"  sending release {release_id} ({len(archive) / 1e6:.1f} MB)")
        answered = site.api("POST", f"/releases?id={release_id}", archive, "application/zip")

        if answered.get("release") != release_id:
            raise PublishFailed(f"The site took the release but shows {answered.get('release')}")

        # As a reader gets it: the page and the map, unsigned, from the site's own address for them.
        served = f"{state['releasesUrl'].rstrip('/')}/{release_id}"
        status, page = site.request("GET", f"{served}/index.html", signed=False)
        status_map, document = site.request("GET", f"{served}/data/articles.json", signed=False)

        if status != 200 or b"<html" not in page.lower() or status_map != 200 or document != (release / "data" / "articles.json").read_bytes():
            raise PublishFailed(f"The site does not serve release {release_id} as it was sent ({status}, {status_map})")

        log(f"  the site serves release {release_id}: {summary['stories']} stories, {len(names)} photos of its own"
            + (f", {summary.get('photosAtSite')} of the site's" if summary.get("photosAtSite") else ""))

        return {"published": True, "release": release_id, "stories": summary["stories"], "photosSent": len(missing),
                "photosAtSite": summary.get("photosAtSite", 0), "open": state.get("openUrl")}


def configured(setting=setting, url: str | None = None) -> Site | None:
    """The site, signed in, from the settings; None when an address or the user and password are not set."""

    url = url or setting("WORDPRESS_URL")
    # The universe's own pair first: a release's scripts run on the site's own
    # address, so sending one takes an administrator, while the drafts'
    # WORDPRESS_USER can stay an editor.
    user = setting("UNIVERSE_WORDPRESS_USER") or setting("WORDPRESS_USER")
    password = setting("UNIVERSE_WORDPRESS_APP_PASSWORD") or setting("WORDPRESS_APP_PASSWORD")

    return Site(url, user, password) if url and user and password else None


def site_from(args) -> Site:

    site = configured(url=args.site)

    if site is None and not (args.site or setting("WORDPRESS_URL")):
        raise PublishFailed("Set WORDPRESS_URL (backend/.env) to the site's address, or pass --site.")

    return site or Site(args.site or setting("WORDPRESS_URL"), None, None)


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--map", default=DEFAULT_MAP, help=f"the backend's map routes, default {DEFAULT_MAP}")
    parser.add_argument("--site", help="the WordPress site, default WORDPRESS_URL")
    parser.add_argument("--check", action="store_true", help="only say whether the posts or the code changed (exit 3 if so)")
    parser.add_argument("--force", action="store_true", help="publish even when the site already shows the same")
    parser.add_argument("--dry-run", action="store_true", help="export and build here, send nothing")
    parser.add_argument("--keep", type=Path, help="also keep the built release in this folder")
    parser.add_argument("--send-photos", action="store_true",
                        help="send copies of the photos rather than pointing at the site's own files (as before 14 Dec)")
    args = parser.parse_args(argv)

    try:
        site = site_from(args)

        if args.check:
            return 0 if check(site) else NEEDS_UPDATE

        print(f"Publishing the universe to {site.url}")
        done = publish(args.map, site, force=args.force, dry_run=args.dry_run, keep=args.keep,
                       at_site=None if args.send_photos else site_photos())
    except (PublishFailed, export_universe.ExportFailed) as failed:
        print(f"Not published: {failed}", file=sys.stderr)
        return 1

    if done["published"]:
        print(f"Done: release {done['release']}, {done['stories']} stories. Anyone can open it at {done['open']}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
