"""scripts/publish_universe.py: the universe onto the site. No network, no Node, no WordPress.

The plugin's side, the build and a real WordPress are checked by
scripts/e2e_wordpress.py (./scripts/check.sh wordpress).
"""

import importlib.util
import io
import json
import sys
import urllib.error
import urllib.parse
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


def page_of(path: str) -> int:
    return int(urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)["page"][0])


def load(name: str, path: Path):

    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)

    return module


publisher = load("publish_universe_script", ROOT / "scripts" / "publish_universe.py")

SITE = "https://site.example"
RELEASES = f"{SITE}/wp-content/uploads/inspiring-universe/releases/"
IMAGES = f"{SITE}/wp-content/uploads/inspiring-universe/images/"


class FakeSite(publisher.Site):
    """The plugin's API and the site's files, as `request` reaches them."""

    def __init__(self, meta=None, photos=(), upload_max=50_000_000, posts=None, serves=True):

        super().__init__(SITE, "admin", "app password")
        self.state = {"release": meta and meta["id"], "meta": meta, "photos": list(photos), "releasesUrl": RELEASES,
                      "imagesUrl": IMAGES, "openUrl": f"{SITE}/wp-json/inspiring-universe/v1/open", "uploadMax": upload_max}
        self.posts = posts if posts is not None else [{"id": 1, "link": f"{SITE}/a/", "modified_gmt": "2026-12-10T10:00:00"}]
        self.serves = serves
        self.asked: list[str] = []
        self.photos_sent: list[str] = []
        self.release = None

    def request(self, method, path, body=None, kind=None, signed=True):

        self.asked.append(f"{method} {path.removeprefix(SITE)}{'' if signed else ' (unsigned)'}")

        if path.startswith("/wp-json/wp/v2/posts"):
            page = page_of(path)
            return (200, json.dumps(self.posts[(page - 1) * 100:page * 100]).encode()) if page == 1 or self.posts[(page - 1) * 100:] \
                else (400, b'{"code":"rest_post_invalid_page_number"}')
        if path == "/wp-json/inspiring-universe/v1/state":
            return 200, json.dumps(self.state).encode()
        if path.startswith("/wp-json/inspiring-universe/v1/photos/"):
            self.photos_sent.append(path.rsplit("/", 1)[1])
            return 200, b"{}"
        if path.startswith("/wp-json/inspiring-universe/v1/releases?id="):
            self.release = zipfile.ZipFile(io.BytesIO(body))
            meta = json.loads(self.release.read("release.json"))
            self.state.update(release=meta["id"], meta=meta)
            return 200, json.dumps(self.state).encode()
        if path.startswith(RELEASES) and self.release is not None:
            name = path.removeprefix(RELEASES).split("/", 1)[1]
            content = self.release.read(name) if self.serves else b"<html>an old page</html>"
            return 200, content

        return 404, b'{"code":"rest_no_route"}'


@pytest.fixture
def made(tmp_path, monkeypatch):
    """The export and the build, as files, without a backend or Node."""

    data = SimpleNamespace(stories=3, photos=["a.webp", "b.webp"], built=[])

    def export(base, out, log=print, photos_dir=None, get=None):
        (out / "data").mkdir(parents=True)
        (out / "data" / "articles.json").write_text(json.dumps({"count": data.stories}), encoding="utf-8")
        (out / "data" / "search.json").write_text("{}", encoding="utf-8")
        photos_dir.mkdir(parents=True)
        for name in data.photos:
            (photos_dir / name).write_bytes(b"RIFF....WEBP")
        return {"stories": data.stories, "texts": 1, "photoNames": list(data.photos)}

    def build(out, base, photos_url, log=print):
        data.built.append((base, photos_url))
        out.mkdir(parents=True)
        (out / "index.html").write_text(f"<html><base href='{base}'></html>", encoding="utf-8")

    monkeypatch.setattr(publisher.export_universe, "export", export)
    monkeypatch.setattr(publisher, "build", build)
    monkeypatch.setattr(publisher, "code_fingerprint", lambda: "code-1")

    return data


def test_a_release_is_built_for_its_own_folder_and_sent_after_the_missing_photos(made):

    site = FakeSite(photos=["a.webp"])

    done = publisher.publish("http://backend/map", site, log=lambda line: None)

    assert done["published"] and done["photosSent"] == 1 and site.photos_sent == ["b.webp"]
    base, photos_url = made.built[0]
    assert base == f"/wp-content/uploads/inspiring-universe/releases/{done['release']}/"
    assert photos_url == "/wp-content/uploads/inspiring-universe/images/"

    names = set(site.release.namelist())
    assert {"index.html", "data/articles.json", "data/search.json", "release.json"} <= names
    meta = json.loads(site.release.read("release.json"))
    assert meta["id"] == done["release"] and meta["photos"] == ["a.webp", "b.webp"] and meta["stories"] == 3
    assert meta["code"] == "code-1" and meta["site"] and meta["content"].startswith(done["release"].rsplit("-", 1)[1])

    # The photos before the release that shows them; then read back unsigned, as a reader would.
    order = [line for line in site.asked if "/photos/" in line or "/releases" in line]
    assert order[0].startswith("POST /wp-json/inspiring-universe/v1/photos/b.webp")
    assert order[1].startswith("POST /wp-json/inspiring-universe/v1/releases?id=")
    assert site.asked[-2:] == [f"GET {RELEASES.removeprefix(SITE)}{done['release']}/index.html (unsigned)",
                               f"GET {RELEASES.removeprefix(SITE)}{done['release']}/data/articles.json (unsigned)"]


def test_the_same_data_code_and_posts_send_nothing_unless_forced(made):

    site = FakeSite()
    first = publisher.publish("http://backend/map", site, log=lambda line: None)
    site.asked.clear()

    again = publisher.publish("http://backend/map", site, log=lambda line: None)

    assert not again["published"] and again["release"] == first["release"]
    assert not any("POST" in line for line in site.asked) and len(made.built) == 1
    assert publisher.publish("http://backend/map", site, force=True, log=lambda line: None)["published"]


@pytest.mark.parametrize("change", ["stories", "posts", "code"])
def test_a_change_in_the_data_the_posts_or_the_code_is_published(made, monkeypatch, change):

    site = FakeSite()
    publisher.publish("http://backend/map", site, log=lambda line: None)

    if change == "stories":
        made.stories = 4
    elif change == "posts":
        site.posts[0]["modified_gmt"] = "2026-12-11T09:00:00"
    else:
        monkeypatch.setattr(publisher, "code_fingerprint", lambda: "code-2")

    assert publisher.publish("http://backend/map", site, log=lambda line: None)["published"]


def test_a_dry_run_builds_and_sends_nothing(made, tmp_path):

    site = FakeSite()

    done = publisher.publish("http://backend/map", site, dry_run=True, keep=tmp_path / "kept", log=lambda line: None)

    assert done["dryRun"] and not done["published"] and made.built
    assert not any("POST" in line for line in site.asked)
    assert (tmp_path / "kept" / done["release"] / "release.json").exists()


def test_a_release_over_the_site_s_upload_limit_is_refused_before_anything_is_sent(made):

    site = FakeSite(upload_max=100)

    with pytest.raises(publisher.PublishFailed, match="upload_max_filesize"):
        publisher.publish("http://backend/map", site, log=lambda line: None)

    assert not any("POST" in line for line in site.asked)


def test_a_site_that_does_not_serve_what_was_sent_is_a_failure(made):

    # A cache in front of the site, say, answering with an old page.
    with pytest.raises(publisher.PublishFailed, match="does not serve release"):
        publisher.publish("http://backend/map", FakeSite(serves=False), log=lambda line: None)


def test_check_says_whether_the_posts_or_the_code_changed(made, monkeypatch):

    site = FakeSite()
    assert not publisher.check(site, log=lambda line: None)  # nothing published yet

    publisher.publish("http://backend/map", site, log=lambda line: None)
    assert publisher.check(site, log=lambda line: None)

    site.posts.append({"id": 2, "link": f"{SITE}/b/", "modified_gmt": "2026-12-10T11:00:00"})
    assert not publisher.check(site, log=lambda line: None)

    site.posts.pop()
    monkeypatch.setattr(publisher, "code_fingerprint", lambda: None)
    assert not publisher.check(site, log=lambda line: None)  # no git: never "nothing to do"


def test_every_page_of_the_site_s_posts_is_read():

    many = [{"id": n, "link": f"{SITE}/{n}/", "modified_gmt": "2026-12-10T10:00:00"} for n in range(230)]
    site = FakeSite(posts=many)

    fingerprint = publisher.site_fingerprint(site)

    assert [page_of(line.split()[1]) for line in site.asked] == [1, 2, 3]
    assert fingerprint != publisher.site_fingerprint(FakeSite(posts=many[:200]))


def test_the_universe_s_own_administrator_comes_before_the_drafts_editor():

    settings = {"WORDPRESS_URL": SITE, "WORDPRESS_USER": "editor", "WORDPRESS_APP_PASSWORD": "e"}

    assert publisher.configured(settings.get).user == "editor"
    settings |= {"UNIVERSE_WORDPRESS_USER": "admin", "UNIVERSE_WORDPRESS_APP_PASSWORD": "a"}
    site = publisher.configured(settings.get)
    assert (site.url, site.user, site.password) == (SITE, "admin", "a")
    assert publisher.configured({"WORDPRESS_URL": SITE}.get) is None


def test_a_redirect_is_refused_rather_than_followed_with_the_password():

    handler = publisher.NoRedirects()
    request = SimpleNamespace(full_url=f"{SITE}/wp-json/x")

    with pytest.raises(publisher.PublishFailed, match="redirects to https://www.site.example/"):
        handler.redirect_request(request, None, 301, "Moved", {}, "https://www.site.example/wp-json/x")


def test_what_the_site_answers_is_said(monkeypatch):

    site = publisher.Site(SITE, "admin", "secret pass")
    answers = iter([(401, b'{"code":"rest_forbidden","message":"Sorry, you are not allowed to do that."}'),
                    (404, b'{"code":"rest_no_route","message":"No route"}')])
    monkeypatch.setattr(site, "request", lambda *args, **kwargs: next(answers))

    with pytest.raises(publisher.PublishFailed, match="must be an administrator") as refused:
        site.api("GET", "/state")
    assert "secret pass" not in str(refused.value)

    with pytest.raises(publisher.NotInstalled):
        site.api("GET", "/state")


def test_without_a_user_and_password_nothing_is_asked():

    with pytest.raises(publisher.PublishFailed, match="UNIVERSE_WORDPRESS_USER"):
        publisher.Site(SITE, None, None).request("GET", "/wp-json/inspiring-universe/v1/state")


def test_a_server_error_is_tried_again_and_a_refusal_is_not(monkeypatch):

    site = publisher.Site(SITE, "admin", "pass")
    tries = []
    monkeypatch.setattr(publisher.time, "sleep", lambda seconds: None)

    def opening(status):
        def open_(request, timeout=0):
            tries.append(status)
            raise urllib.error.HTTPError(request.full_url, status, "x", {}, io.BytesIO(b"{}"))
        return open_

    monkeypatch.setattr(site.opener, "open", opening(502))
    assert site.request("GET", "/x")[0] == 502 and len(tries) == 3

    tries.clear()
    monkeypatch.setattr(site.opener, "open", opening(403))
    assert site.request("GET", "/x")[0] == 403 and len(tries) == 1
