"""scripts/update_app.py: one command after each publication. No network, no Docker."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from src.services.imports import wordpress_site
from src.services.imports.wordpress import Export, Post
from src.services.imports.wordpress_site import SiteUnreadable
from src.services.reader.views import reader_id

ROOT = Path(__file__).resolve().parents[2]


def load(name: str, path: Path):

    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)

    return module


app = load("update_app_script", ROOT / "scripts" / "update_app.py")
stories = load("build_stories_script", ROOT / "mobile" / "prototype" / "build_stories.py")

SITE = "https://inspiringnews.ai"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(app, "pause", lambda seconds: None)


def post(wp_id, section="sociedad", title=None):

    return Post(
        wp_id=wp_id, url=f"{SITE}/{section}/historia-{wp_id}/", title=title or f"Historia {wp_id}", text="Un texto. " * 300,
        status="publish", published_at=f"2026-11-{wp_id:02d}T10:00:00+00:00", modified_at=None, language=None, author=None,
        images=[{"url": f"{SITE}/wp-content/{wp_id}.webp", "attachment_id": wp_id, "featured": True, "sizes": {}}],
    )


def listing(*posts, items=None):
    return Export(site="inspiringnews.ai", base_url=SITE, language=None, items=items or len(posts), posts=list(posts))


def document(*posts):
    """What GET /map/articles answers for these posts."""

    n = len(posts)

    return {
        "count": n, "topics": [{"key": "space"}, {"key": "arts"}],
        "entities": [{"k": "person:ada", "n": "Ada", "t": "person"}, {"k": "city:vic", "n": "Vic", "t": "city"}],
        "articles": {
            "id": [reader_id(p.url) for p in posts], "title": [p.title for p in posts], "t": [[0]] * n, "e": [[0, 1]] * n,
            "approx": ["no_vector"] * n, "img": ["/images/1-small.webp"] * n,
        },
    }


class Backend:
    """The backend, as `call` reaches it."""

    def __init__(self, shown, failed=0, plan_status=202, news=None):
        self.shown, self.failed, self.plan_status = shown, failed, plan_status
        self.asked: list[str] = []
        self.sent = None
        # What GET /imports/news ends with (scripts/update_news.py).
        self.news = news or news_state()
        self.news_sent = None
        self.health = {"neo4j": {"ok": True}, "inference": {"ok": True}, "llm": {"ok": False}}

    def __call__(self, base, method, path, body=None, timeout=0):

        self.asked.append(f"{method} {path}")

        if path == "/healthz":
            return 503, {"ok": False, "checks": self.health}

        if path == "/imports/news":
            if method == "POST":
                self.news_sent = body
                return 202, {"running": True}
            return 200, self.news

        if method == "POST":
            self.sent = body
            if self.plan_status != 202:
                return self.plan_status, {"detail": "7 posts are not in the list: run it again allowing it."}
            return 202, {"counts": {"new": 1, "moved": 0, "changed": 0, "missing": 0, "kept": 0, "same": 1}, "total": 1,
                         "posts": [{"kind": "new", "title": "Historia 1", "url": "u", "wpId": 1}], "removed": []}

        if path == "/imports/site":
            result = {"title": "Historia 1", "seconds": 4.2, **({"error": "no Neo4j"} if self.failed else {})}
            return 200, {"running": False, "total": 1, "results": [result], "error": None,
                         "summary": {"broughtIn": 1 - self.failed, "failed": self.failed, "shown": 2}}

        return 200, self.shown


def news_state(failed=0, rounds_failed=0, error=None):
    """GET /imports/news at the end of a run: one article brought in, one already there."""

    results = [
        {"group": "health", "kind": "new", "title": "Una vacuna", "url": "https://example.org/a", "seconds": 12.3,
         **({"error": "no Neo4j"} if failed else {})},
        {"group": "health", "kind": "stored", "title": "Ya estaba", "url": "https://example.org/b", "seconds": 0.0},
    ]
    rounds = [{"group": "health", "candidates": 9, "picks": 2, "error": None},
              {"group": "culture", "candidates": 0, "picks": 0, "error": "The AI's selection failed: LLM down" if rounds_failed else None}]

    return {"running": False, "stage": "finished", "error": error, "results": results, "rounds": rounds,
            "summary": None if error else {"broughtIn": 1 - failed, "alreadyStored": 1, "beingAnalysed": 0, "failed": failed,
                                           "roundsFailed": rounds_failed}}


@pytest.fixture
def ready(tmp_path, monkeypatch):
    """Everything in place and nothing real: two published posts."""

    env = tmp_path / ".env"
    env.write_text(
        f"WORDPRESS_URL={SITE}\nWORDPRESS_USER=editor\nWORDPRESS_APP_PASSWORD='abcd efgh'\n"
        f"STORAGE_API_KEY=key-secret\nMAP_IMAGES_DIR={tmp_path / 'images'}\n", encoding="utf-8")

    for name in ("WORDPRESS_URL", "WORDPRESS_USER", "WORDPRESS_APP_PASSWORD", "STORAGE_API_KEY", "MAP_IMAGES_DIR", "BACKEND_URL",
                 "UNIVERSE_WORDPRESS_USER", "UNIVERSE_WORDPRESS_APP_PASSWORD"):
        monkeypatch.delenv(name, raising=False)

    made = SimpleNamespace(order=[], export=listing(post(1), post(2)), photos=True, signed=None, env=env, published=[],
                           publish_answer={"published": True, "release": "20261210T120000Z-0123abcd", "stories": 2})

    def reader(url, user, password):
        made.signed = (url, user, password)
        return None

    monkeypatch.setattr(app, "ENV", env)
    monkeypatch.setattr(wordpress_site, "site_reader", reader)
    monkeypatch.setattr(wordpress_site, "read_site", lambda url, get: made.export)
    monkeypatch.setattr(app, "get_photos", lambda export, folder: made.order.append("photos") or made.photos)
    monkeypatch.setattr(app, "build_prototype", lambda export, shown, folder: made.order.append("prototype") or 2)

    # Step 8 never reaches a real site from a test: these settings name the real one.
    def publish(map_url, site, log=print, **kwargs):
        made.order.append("universe")
        made.published.append((map_url, site.url, site.user, site.password))
        if isinstance(made.publish_answer, Exception):
            raise made.publish_answer
        return made.publish_answer

    monkeypatch.setattr(app.publisher, "publish", publish)

    def use(backend):
        made.backend = backend
        monkeypatch.setattr(app, "call", backend)
        return made

    made.use = use

    return made


def test_everything_in_order_and_0_when_the_app_and_the_site_agree(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))

    assert app.main([]) == 0

    # Looked at first, then the photos, so that a story is never shown without its own.
    assert ready.backend.asked == [
        "GET /healthz", "POST /imports/site?dry=true", "POST /imports/site", "GET /imports/site", "GET /map/articles",
        # Then the discovery flow: the news the pipeline proposes, into the database.
        "POST /imports/news", "GET /imports/news",
    ]
    # The published flow ends with the universe, onto the site, from the
    # map just checked - before the discovery flow starts (2026-12-10).
    assert ready.order == ["photos", "prototype", "universe"]
    assert ready.published == [("http://localhost:8000/map", SITE, "editor", "abcd efgh")]
    assert ready.backend.news_sent == {"groups": ["society", "science", "environment", "culture", "health"], "perGroup": 2}
    assert ready.signed == (SITE, "editor", "abcd efgh")
    assert ready.backend.sent["items"] == 2 and ready.backend.sent["posts"][0]["wp_id"] == 1

    said = capsys.readouterr()
    assert "exactly what the site publishes, and the news are in the database" in said.out
    assert "Una vacuna" in said.out and "already in the database" in said.out
    assert not any(secret in said.out + said.err for secret in ("abcd efgh", "key-secret", "editor"))


def test_a_dry_run_only_looks(ready, capsys):

    ready.use(Backend(document()))

    assert app.main(["--dry-run"]) == 0
    assert ready.backend.asked == ["GET /healthz", "POST /imports/site?dry=true"] and ready.order == []
    said = capsys.readouterr().out
    assert "1 new" in said and "would read the sources of 5 topic groups" in said


def test_a_site_that_could_not_be_read_changes_nothing(ready, monkeypatch, capsys):

    ready.use(Backend(document()))

    def unreadable(url, get):
        raise SiteUnreadable("The site gave 100 of its 206 published posts.")

    monkeypatch.setattr(wordpress_site, "read_site", unreadable)

    assert app.main([]) == 1
    assert ready.backend.asked == [] and ready.order == []
    assert "100 of its 206" in capsys.readouterr().err


@pytest.mark.parametrize("shown, says", [
    (document(post(1)), "not shown: Historia 2"),
    (document(post(1), post(2), post(3, title="Retirada")), "not on the site: Retirada"),
])
def test_it_is_not_complete_when_the_app_shows_anything_else(ready, capsys, shown, says):

    ready.use(Backend(shown))

    assert app.main([]) == 1

    said = capsys.readouterr().out
    assert says in said and "NOT complete" in said and "exactly what" not in said
    assert ("MAP_SITE_ONLY=true" in said) == ("not on the site" in says)


def test_a_failed_post_or_photo_or_prototype_is_not_complete(ready, monkeypatch, capsys):

    ready.use(Backend(document(post(1), post(2)), failed=1))
    assert app.main([]) == 1
    assert "FAILED: no Neo4j" in capsys.readouterr().out

    # Photos that fail do not keep the posts out.
    ready.use(Backend(document(post(1), post(2))))
    ready.photos = False
    assert app.main([]) == 1
    assert "POST /imports/site" in ready.backend.asked

    def broken(export, folder):
        raise OSError("disk full")

    monkeypatch.setattr(app, "get_photos", broken)
    assert app.main([]) == 1
    assert "disk full" in capsys.readouterr().out and "POST /imports/site" in ready.backend.asked

    monkeypatch.setattr(app, "get_photos", lambda export, folder: True)
    monkeypatch.setattr(app, "build_prototype", lambda *a: (_ for _ in ()).throw(ValueError("no photos")))
    assert app.main([]) == 1
    assert "the mobile prototype was not rebuilt" in capsys.readouterr().out


@pytest.mark.parametrize("status, says", [
    (404, "up -d --build --no-deps backend"), (409, "(--allow-removals)"), (503, "did not take the posts (503)"), (0, "no answer"),
])
def test_a_backend_that_refuses_is_said_and_nothing_else_is_done(ready, capsys, status, says):

    ready.use(Backend(document(), plan_status=status))

    assert app.main([]) == 1
    assert says in capsys.readouterr().err and ready.order == []


def test_the_options_reach_the_backend_both_times(ready):

    ready.use(Backend(document(post(1), post(2))))
    app.main(["--allow-removals", "--replace-checked"])

    assert [asked for asked in ready.backend.asked if asked.startswith("POST /imports/site")] == [
        "POST /imports/site?dry=true&allowRemovals=true&replaceChecked=true",
        "POST /imports/site?allowRemovals=true&replaceChecked=true",
    ]


# --- the news the pipeline proposes (scripts/update_news.py) ----------------


def test_the_news_options_reach_the_backend_and_no_news_skips_them(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))
    assert app.main(["--groups", "health", "culture", "--per-group", "1", "--min-score", "7.5", "--scorer", "laya"]) == 0
    assert ready.backend.news_sent == {"groups": ["health", "culture"], "perGroup": 1, "minScore": 7.5, "scorer": "laya"}

    ready.use(Backend(document(post(1), post(2))))
    assert app.main(["--no-news"]) == 0
    assert not any("news" in asked for asked in ready.backend.asked)
    assert "skipped (--no-news)" in capsys.readouterr().out


@pytest.mark.parametrize("state, says", [
    (news_state(failed=1), "FAILED: no Neo4j"),
    (news_state(rounds_failed=1), "culture: The AI's selection failed"),
    (news_state(error="inference down"), "The run stopped: inference down"),
])
def test_news_that_were_not_all_brought_in_are_not_complete(ready, capsys, state, says):

    ready.use(Backend(document(post(1), post(2)), news=state))

    assert app.main([]) == 1

    said = capsys.readouterr().out
    assert says in said and "NOT complete" in said


def test_a_backend_without_the_news_step_says_to_rebuild_it(ready, capsys):

    backend = Backend(document(post(1), post(2)))
    ready.use(lambda base, method, path, body=None, timeout=0: (404, {"detail": "Not Found"}) if path == "/imports/news"
              else backend(base, method, path, body, timeout))

    assert app.main([]) == 1
    assert "--build --no-deps backend" in capsys.readouterr().err


def test_what_is_missing_in_the_settings_is_said(ready, capsys):

    ready.use(Backend(document()))
    ready.env.write_text("WORDPRESS_URL=\n", encoding="utf-8")
    assert app.main([]) == 1 and "WORDPRESS_URL" in capsys.readouterr().err

    ready.env.write_text(f"WORDPRESS_URL={SITE}\n", encoding="utf-8")
    assert app.main([]) == 1 and "MAP_IMAGES_DIR" in capsys.readouterr().err
    assert ready.backend.asked == []


def test_one_credential_alone_is_said(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))
    ready.env.write_text(ready.env.read_text().replace("WORDPRESS_USER=editor\n", ""), encoding="utf-8")

    assert app.main([]) == 0
    assert "reading as a visitor" in capsys.readouterr().out


# --- the services ---------------------------------------------------------


def test_only_what_is_missing_is_started_and_nothing_is_stopped(ready):

    ready.use(Backend(document()))
    ready.backend.health = {"neo4j": {"ok": False}, "inference": {"ok": True}}
    ran = []

    def run(command, **options):
        ran.append(command)
        ready.backend.health["neo4j"]["ok"] = True
        return subprocess.CompletedProcess(command, 0, "", "")

    app.start_services(app.LOCAL, run=run)

    assert len(ran) == 1 and ran[0][-4:] == ["up", "-d", "--no-deps", "neo4j"]
    # The search and the language model are not asked for: an update needs neither.
    assert app.missing_services(app.LOCAL) == []


def test_with_no_backend_all_three_are_started(monkeypatch):

    monkeypatch.setattr(app, "call", lambda *a, **k: (0, None))

    assert app.missing_services(app.LOCAL) == ["neo4j", "inference", "backend"]

    with pytest.raises(app.Stop, match="https://elsewhere"):
        app.start_services("https://elsewhere", run=lambda *a, **k: pytest.fail("not this machine's"))

    with pytest.raises(app.Stop, match="no space left"):
        app.start_services(app.LOCAL, run=lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "x\nno space left"))

    with pytest.raises(app.Stop, match="Still not answering"):
        app.start_services(app.LOCAL, run=lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))


def test_a_backend_that_restarts_or_is_lost_is_not_a_success(monkeypatch):

    monkeypatch.setattr(app, "call", lambda *a, **k: (200, {"running": False, "results": []}))
    with pytest.raises(app.Stop, match="restarted"):
        app.follow(app.LOCAL)

    monkeypatch.setattr(app, "call", lambda *a, **k: (0, None))
    with pytest.raises(app.Stop, match="Lost the backend"):
        app.follow(app.LOCAL)


def test_a_setting_is_read_as_the_backend_reads_it(tmp_path, monkeypatch):

    env = tmp_path / ".env"
    env.write_text("# A=no\nA=first\nA='last one'\nEMPTY=\nURL=https://x.org/?a=b\nQUOTE='\n", encoding="utf-8")

    for name in ("A", "EMPTY", "URL", "QUOTE"):
        monkeypatch.delenv(name, raising=False)

    assert app.setting("A", env) == "last one" and app.setting("URL", env) == "https://x.org/?a=b"
    assert app.setting("EMPTY", env) is None and app.setting("NONE", env) is None and app.setting("QUOTE", env) == "'"

    monkeypatch.setenv("A", "environment")
    assert app.setting("A", env) == "environment"


# --- the prototype ----------------------------------------------------------


def photos(folder: Path, *posts) -> dict:

    folder.mkdir(exist_ok=True)
    for p in posts:
        Image.new("RGB", (8, 8)).save(folder / f"{p.wp_id}-medium_large.webp")

    return {p.url: {"images": [{"featured": True, "files": {"medium_large_webp": f"{p.wp_id}-medium_large.webp"}}]} for p in posts}


def test_the_prototype_is_built_from_the_same_posts(tmp_path, monkeypatch):

    folder, out = tmp_path / "images", tmp_path / "prototype"
    out.mkdir()
    (out / "build_stories.py").write_text((ROOT / "mobile" / "prototype" / "build_stories.py").read_text(encoding="utf-8"), encoding="utf-8")
    shown = [post(1), post(2, section="ciencia"), post(3, section="sin-categoria")]
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps({"posts": photos(folder, *shown)}), encoding="utf-8")
    monkeypatch.setattr(app, "PROTOTYPE", out)

    # A post the app does not show is not in the prototype either.
    assert app.build_prototype(listing(*shown, post(4)), document(*shown), folder) == 2

    built = json.loads((out / "stories.json").read_text(encoding="utf-8"))
    assert [(story["t"], story["c"], story["m"]) for story in built] == [("Historia 2", "ciencia", 3), ("Historia 1", "sociedad", 3)]
    # Both name Ada and Vic, and are about space.
    assert sorted(built[0]["n"]) == ["Ada", "Vic"] and built[0]["r"][0][0] == 1
    assert sorted(path.name for path in (out / "img").iterdir()) == ["0.webp", "1.webp"]
    # Each story's words, for listening to it, a paragraph at a time as the site parts them.
    assert sorted(path.name for path in (out / "text").iterdir()) == ["0.json", "1.json"]
    assert json.loads((out / "text" / "0.json").read_text(encoding="utf-8")) == {"p": [" ".join(["Un texto."] * 300)]}
    assert not list(out.glob("*.part"))


def test_the_prototype_is_left_alone_when_there_is_nothing_to_build_it_from(tmp_path):

    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "0.webp").write_bytes(b"old")
    (tmp_path / "stories.json").write_text("old", encoding="utf-8")
    article = {"url": post(1).url, "title": "Uno", "section": "Sociedad", "published": "2026-11-01", "words": 200, "topics": []}

    with pytest.raises(ValueError, match="left as it is"):
        stories.build([article], [], {}, tmp_path / "images", tmp_path)

    assert (tmp_path / "img" / "0.webp").read_bytes() == b"old" and (tmp_path / "stories.json").read_text() == "old"


def test_a_story_s_words_keep_its_paragraphs_and_one_without_any_has_none(tmp_path):

    shown = [post(1), post(2)]
    folder = tmp_path / "images"
    manifest = photos(folder, *shown)
    texts = {shown[0].url: "Primero,\n con un salto.\n\n\n  Segundo.  \n\n", shown[1].url: "  "}
    articles = [{"url": p.url, "title": p.title, "section": "Sociedad", "published": f"2026-11-0{p.wp_id}", "words": 2,
                 "topics": [], "text": texts[p.url]} for p in shown]

    assert stories.build(articles, [], manifest, folder, tmp_path / "out") == 2

    # The newest first: story 0 is post 2, which has no words, so no file and no Escuchar.
    assert [path.name for path in (tmp_path / "out" / "text").iterdir()] == ["1.json"]
    assert json.loads((tmp_path / "out" / "text" / "1.json").read_text(encoding="utf-8")) == {"p": ["Primero, con un salto.", "Segundo."]}


def test_the_prototype_is_the_same_every_time(tmp_path):

    shown = [post(i) for i in range(1, 8)]
    folder = tmp_path / "images"
    manifest = photos(folder, *shown)
    articles = [{"url": p.url, "title": p.title, "section": "Sociedad", "published": "2026-11-01", "words": 200,
                 "topics": ["space", "arts", "nature"][: 1 + p.wp_id % 3]} for p in shown]
    entities = [{"url": p.url, "name": name, "kind": "people"} for p in shown for name in ("Ada", "Bob", "Eva")[: 1 + p.wp_id % 3]]

    made = []
    for order in (articles, articles[::-1]):
        out = tmp_path / f"out{len(made)}"
        stories.build(order, entities, manifest, folder, out)
        made.append((out / "stories.json").read_bytes())

    assert made[0] == made[1]


# --- On the GitHub runner (2026-12-10, .github/workflows/universe.yml) ---------


def test_on_the_updater_it_starts_nothing_and_leaves_the_prototype(ready, monkeypatch, capsys):

    ready.use(Backend(document(post(1), post(2))))
    monkeypatch.setattr(app, "start_services", lambda base, run=None: pytest.fail("--no-start starts nothing"))

    assert app.main(["--no-start", "--no-prototype", "--no-news"]) == 0

    # The photos still come first; the prototype is left as it is.
    assert ready.order == ["photos", "universe"]
    said = capsys.readouterr().out
    assert "skipped (--no-prototype)" in said and "exactly what the site publishes." in said


def test_on_the_updater_a_service_not_answering_stops_it_before_anything_changes(ready, monkeypatch, capsys):

    ready.use(Backend(document(post(1))))
    ready.backend.health = {"neo4j": {"ok": False}, "inference": {"ok": True}}
    monkeypatch.setattr(app, "start_services", lambda base, run=None: pytest.fail("--no-start starts nothing"))

    assert app.main(["--no-start", "--no-news"]) == 1
    assert ready.backend.asked == ["GET /healthz"] and ready.order == []
    assert "neo4j (--no-start" in capsys.readouterr().err


# --- 7. The universe on the site (2026-12-10, scripts/publish_universe.py) --


def test_the_universe_s_own_administrator_is_used_before_the_drafts_editor(ready):

    ready.use(Backend(document(post(1), post(2))))
    ready.env.write_text(ready.env.read_text(encoding="utf-8")
                         + "UNIVERSE_WORDPRESS_USER=admin\nUNIVERSE_WORDPRESS_APP_PASSWORD=wxyz 1234\n", encoding="utf-8")

    assert app.main(["--no-news"]) == 0
    assert ready.published == [("http://localhost:8000/map", SITE, "admin", "wxyz 1234")]


def test_without_a_password_the_universe_is_skipped_and_said(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))
    ready.env.write_text(f"WORDPRESS_URL={SITE}\nMAP_IMAGES_DIR=x\n", encoding="utf-8")

    assert app.main(["--no-news"]) == 0
    assert "universe" not in ready.order
    assert "7. The universe on the site: skipped (no WordPress administrator" in capsys.readouterr().out


def test_no_universe_skips_it(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))

    assert app.main(["--no-news", "--no-universe"]) == 0
    assert "universe" not in ready.order and "skipped (--no-universe)" in capsys.readouterr().out


def test_a_site_without_the_plugin_is_skipped_not_failed(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))
    ready.publish_answer = app.publisher.NotInstalled(f"{SITE} has no Inspiring News Universe plugin active (wordpress/README.md).")

    assert app.main(["--no-news"]) == 0
    assert "Skipped: https://inspiringnews.ai has no Inspiring News Universe plugin" in capsys.readouterr().out


@pytest.mark.parametrize("failure", [
    "publisher.PublishFailed('The release is 9.0 MB and the site takes 2.0 MB at most')",
    "export_universe.ExportFailed('/offline: 404')",
])
def test_a_universe_that_was_not_published_is_not_complete(ready, capsys, failure):

    ready.use(Backend(document(post(1), post(2))))
    ready.publish_answer = eval(failure, {"publisher": app.publisher, "export_universe": app.export_universe})

    assert app.main(["--no-news"]) == 1
    said = capsys.readouterr().out
    assert "FAILED:" in said and "NOT complete" in said


def test_a_universe_of_half_the_posts_is_never_published(ready, capsys):

    # The site publishes two posts and the app shows one.
    ready.use(Backend(document(post(1))))

    assert app.main(["--no-news"]) == 1
    assert "universe" not in ready.order
    assert "Not published: the app and the site do not agree yet (see 6)" in capsys.readouterr().out


def test_a_dry_run_says_where_the_universe_would_go_and_sends_nothing(ready, capsys):

    ready.use(Backend(document(post(1), post(2))))

    assert app.main(["--dry-run", "--no-news"]) == 0
    assert "universe" not in ready.order
    assert f"7. The universe: would be published to {SITE}." in capsys.readouterr().out


# --- The published flow alone: scripts/update_site.py (2026-12-10) ----------


def site_script(monkeypatch):
    """update_site.py over this module's update_app, so the fixtures' fakes reach it."""

    monkeypatch.setitem(sys.modules, "update_app", app)

    return load("update_site_script", ROOT / "scripts" / "update_site.py")


def test_the_published_flow_alone_never_reads_the_news(ready, monkeypatch, capsys):

    site = site_script(monkeypatch)
    ready.use(Backend(document(post(1), post(2))))

    assert site.main([]) == 0

    assert not any("news" in asked for asked in ready.backend.asked)
    assert ready.order == ["photos", "prototype", "universe"]

    said = capsys.readouterr().out
    assert "The published flow" in said and "The discovery flow" not in said
    assert "exactly what the site publishes." in said


def test_the_published_flow_takes_none_of_the_news_options(ready, monkeypatch):

    site = site_script(monkeypatch)

    with pytest.raises(SystemExit):
        site.main(["--groups", "health"])

    with pytest.raises(SystemExit):
        site.main(["--no-news"])


def test_each_flow_has_its_own_command():

    for flow in ("update_site", "update_news"):
        command = ROOT / "scripts" / f"{flow}.sh"
        assert command.stat().st_mode & 0o111, f"{command.name} is not executable"
        assert f'scripts/{flow}.py' in command.read_text(encoding="utf-8")
