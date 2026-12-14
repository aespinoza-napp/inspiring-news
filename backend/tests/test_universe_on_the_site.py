"""
The universe on the site (2026-12-10; docs/decisions/deployment.md, "The
universe on the site"): what the export writes, and that the pieces agree
with each other where nothing else would notice - the plugin
(wordpress/inspiring-news-universe/), the publisher
(scripts/publish_universe.py), the runner (scripts/universe_ci.sh) and the
workflow (.github/workflows/universe.yml). No network, no Docker, no PHP:
the plugin on a real WordPress is scripts/e2e_wordpress.py
(./scripts/check.sh wordpress).
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import src.api.map_routes as map_routes
from src.main import app
from src.services.news_map.graph_source import GraphMapIndex
from tests.services.news_map.site_stories import files, reads  # noqa: F401 - files is a fixture

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "wordpress" / "inspiring-news-universe" / "inspiring-news-universe.php"
WORKFLOW = ROOT / ".github" / "workflows" / "universe.yml"
RUNNER = ROOT / "scripts" / "universe_ci.sh"


def load_script(name: str, path: Path):

    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)

    return module


export_universe = load_script("export_universe_script", ROOT / "scripts" / "export_universe.py")
publisher = load_script("publish_universe_for_site", ROOT / "scripts" / "publish_universe.py")


def php_constant(name: str) -> str:
    """A constant's value as the plugin declares it (`const NAME = ...;`)."""

    found = re.search(rf"^const {name}\s*=\s*(.+?);", PLUGIN.read_text(encoding="utf-8"), re.M | re.S)
    assert found, name

    return found.group(1).strip()


def php_regex(name: str) -> re.Pattern:
    """A PCRE the plugin declares as '/.../', as Python reads the same pattern."""

    return re.compile(php_constant(name).strip("'")[1:-1])


def php_list(name: str) -> set[str]:
    return set(re.findall(r"'([^']*)'", php_constant(name)))


# ----------------------------------------------------------------------
# scripts/export_universe.py: the backend's answers, as files
# ----------------------------------------------------------------------


@pytest.fixture
def backend(files, tmp_path, monkeypatch):  # noqa: F811 - the fixture
    """The backend's map routes over the test stories, with one photo on disk, as `get` reaches them."""

    site, labels = files
    images = tmp_path / "images"
    images.mkdir()
    (images / "7-thumbnail.webp").write_bytes(b"RIFF-a-photo")
    (images / "manifest.json").write_text(json.dumps({"posts": {
        "https://inspiringnews.ai/medio-ambiente/lobos/": {"images": [
            {"url": "https://inspiringnews.ai/wp-content/7.webp", "featured": True, "files": {"thumbnail_webp": "7-thumbnail.webp"}},
        ]},
    }}), encoding="utf-8")

    index = GraphMapIndex(reads(), labels_path=labels, images_dir=str(images), site_path=site, site_only=True)
    monkeypatch.setattr(map_routes, "get_map_index", lambda: index)
    client = TestClient(app)

    def get(base, path):
        answer = client.get(base + path, headers={"Accept-Encoding": "identity"})
        if answer.status_code == 404:
            return None
        assert answer.status_code == 200, (path, answer.status_code)
        return answer.content

    return client, get


def test_the_export_writes_exactly_what_the_backend_serves(backend, tmp_path):

    client, get = backend
    out = tmp_path / "public"

    summary = export_universe.export("/map", out, get=get, log=lambda line: None)

    document = client.get("/map/articles").json()
    ids = document["articles"]["id"]
    assert summary["stories"] == len(ids) == 5

    assert json.loads((out / "data" / "articles.json").read_bytes()) == document
    for article_id in ids:
        served = client.get(f"/map/articles/{article_id}/links").content
        assert (out / "data" / "links" / f"{article_id}.json").read_bytes() == served

    # What the search and For you read in the browser: the backend's own context.
    assert json.loads((out / "data" / "search.json").read_bytes()) == client.get("/map/offline").json()

    # Every site post has its words; a story with none has no file, so a 404.
    assert summary["texts"] == len(list((out / "data" / "text").iterdir())) == 5
    assert json.loads((out / "data" / "text" / f"{ids[0]}.json").read_bytes())["paragraphs"]

    # The photo the map names, under the path the static universe asks for.
    assert (out / "images" / "7-thumbnail.webp").read_bytes() == b"RIFF-a-photo" and summary["photos"] == 1
    assert summary["photoNames"] == ["7-thumbnail.webp"]
    assert json.loads((out / "data" / "export.json").read_bytes())["stories"] == 5


def test_the_photos_can_go_to_a_folder_of_their_own(backend, tmp_path):

    _, get = backend

    export_universe.export("/map", tmp_path / "release", get=get, log=lambda line: None, photos_dir=tmp_path / "shared")

    # On the site every release shares one folder of photos; none is in the release.
    assert (tmp_path / "shared" / "7-thumbnail.webp").exists() and not (tmp_path / "release" / "images").exists()


def test_a_photo_the_site_has_is_named_at_its_address_and_never_fetched(backend, tmp_path):

    client, get = backend
    out = tmp_path / "release"
    address = "https://inspiringnews.ai/wp-content/uploads/2026/11/7-150x150.webp"
    asked = []

    def counting(base, path):
        asked.append(path)
        return get(base, path)

    summary = export_universe.export("/map", out, get=counting, log=lambda line: None, at_site={"7-thumbnail.webp": address})

    # The map and the links name the site's own file where they named the copy; nothing else changed.
    served = client.get("/map/articles").json()
    written = json.loads((out / "data" / "articles.json").read_bytes())
    assert export_universe.pointed(served, {"7-thumbnail.webp": address}) == written

    for article_id in served["articles"]["id"]:
        links = client.get(f"/map/articles/{article_id}/links").json()
        assert json.loads((out / "data" / "links" / f"{article_id}.json").read_bytes()) == export_universe.pointed(links, {"7-thumbnail.webp": address})

    every = "".join(path.read_text(encoding="utf-8") for path in (out / "data").rglob("*.json"))
    assert address in every and "/images/7-thumbnail.webp" not in every

    # Never asked for, never written, counted apart.
    assert "/images/7-thumbnail.webp" not in asked and not (out / "images").exists()
    assert summary["photos"] == 0 and summary["photoNames"] == [] and summary["photosAtSite"] == 1


def test_without_addresses_the_bytes_are_the_backend_s_own():

    body = b'{"img": ["/images/a.webp"]}'
    used = set()

    assert export_universe.at_the_site(body, None, used) is body and export_universe.at_the_site(body, {}, used) is body
    # Addresses for photos the payload does not name leave it as the backend wrote it, too.
    assert export_universe.at_the_site(body, {"b.webp": "https://site/b.webp"}, used) is body and not used
    assert json.loads(export_universe.at_the_site(body, {"a.webp": "https://site/a.webp"}, used)) == {"img": ["https://site/a.webp"]}
    assert used == {"a.webp"}


def test_an_empty_map_a_photo_not_served_or_an_old_backend_is_never_exported(backend, tmp_path):

    _, get = backend

    with pytest.raises(export_universe.ExportFailed, match="no story"):
        export_universe.export("/map", tmp_path / "a", get=lambda base, path: b'{"articles": {"id": []}}')

    def without_photos(base, path):
        return None if path.startswith("/images/") else get(base, path)

    with pytest.raises(export_universe.ExportFailed, match="photos"):
        export_universe.export("/map", tmp_path / "b", get=without_photos, log=lambda line: None)

    # A backend from before the browser answered the search: a universe without it would not search.
    def without_offline(base, path):
        return None if path == "/offline" else get(base, path)

    with pytest.raises(export_universe.ExportFailed, match="/offline"):
        export_universe.export("/map", tmp_path / "c", get=without_offline, log=lambda line: None)


def test_only_a_photo_name_the_backend_would_serve_is_taken():

    found = export_universe.photos_in(
        {"img": ["/images/1-a.webp", "/images/../../etc/passwd", "/images/x/y.png", "https://site/2.png", None]}, set())

    assert found == {"1-a.webp"}


def test_the_universe_reads_the_files_the_export_writes():

    data = (ROOT / "universe" / "src" / "scripts" / "data.ts").read_text(encoding="utf-8")

    # Under the release's own folder (astro build --base), whatever it is on the site.
    for path in ("`${BASE}data/articles.json`", "`${BASE}data/links/${id}.json`", "`${BASE}data/text/${id}.json`",
                 "`${BASE}data/search.json`"):
        assert path in data, path
    assert 'import.meta.env.PUBLIC_UNIVERSE_STATIC === "1"' in data and "PUBLIC_UNIVERSE_IMAGES" in data

    script = (ROOT / "scripts" / "export_universe.py").read_text(encoding="utf-8")
    assert 'data / "articles.json"' in script and 'data / "links" / f"{article_id}.json"' in script
    assert 'data / "text" / f"{article_id}.json"' in script and 'data / "search.json"' in script


# ----------------------------------------------------------------------
# The plugin and the publisher: the same names, the same rules
# ----------------------------------------------------------------------


def test_the_plugin_never_takes_a_file_a_server_would_run():

    kinds = php_list("INU_RELEASE_TYPES") | php_list("INU_PHOTO_TYPES")

    assert not kinds & {"php", "phtml", "phar", "php3", "php4", "php5", "php7", "pht", "cgi", "pl", "py", "sh", "asp",
                        "aspx", "jsp", "htaccess", "shtml", "svgz", "exe"}
    # And no hidden file, so never an .htaccess: every part of a path starts with a letter, digit or _.
    assert "[A-Za-z0-9_][A-Za-z0-9._@-]*" in PLUGIN.read_text(encoding="utf-8")


def test_a_release_the_publisher_makes_is_one_the_plugin_takes(tmp_path):

    release = tmp_path / "release"
    (release / "data" / "links").mkdir(parents=True)
    (release / "_astro").mkdir()
    for name in ("index.html", "favicon.svg", "data/articles.json", "data/search.json", "data/links/0123456789abcdef.json",
                 "_astro/index.B5cWvsvw.css", "_astro/hoisted.Dk-1_x2Q.js"):
        (release / name).write_text("x", encoding="utf-8")

    archive = publisher.release_zip(release, {"id": "20261210T120445Z-6dd83487"})

    import io
    import zipfile

    names = zipfile.ZipFile(io.BytesIO(archive)).namelist()
    needed = {"index.html", "data/articles.json", "data/search.json", "release.json"}
    assert needed <= set(names)
    # The plugin asks for the same four.
    assert all(f"'{name}'" in PLUGIN.read_text(encoding="utf-8") for name in needed)

    kinds = php_list("INU_RELEASE_TYPES")
    for name in names:
        assert all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._@-]*", part) for part in name.split("/")), name
        assert name.rsplit(".", 1)[-1].lower() in kinds, name

    # The id the publisher gives is one the plugin accepts.
    assert php_regex("INU_RELEASE_ID").fullmatch("20261210T120445Z-6dd83487")


@pytest.mark.parametrize("name", ["7-thumbnail.webp", "a.b-c_d.JPG", "1.png", "x.avif", "../x.webp", ".hidden.webp",
                                  "x.php", "x.webp.php", "x y.webp", "x.svg", "a" * 130 + ".webp"])
def test_a_photo_the_export_takes_is_one_the_plugin_takes(name):

    exported = bool(export_universe.IMAGE_FILE.match(name))
    taken = bool(php_regex("INU_PHOTO_NAME").fullmatch(name))

    assert exported == taken, name


def test_the_publisher_talks_to_the_plugin_s_api():

    assert php_constant("INU_NS") == f"'{publisher.API}'"
    assert publisher.PHOTO_TYPES.keys() == php_list("INU_PHOTO_TYPES")


# ----------------------------------------------------------------------
# The workflow and its runner
# ----------------------------------------------------------------------


def workflow() -> dict:
    # PyYAML reads the key `on` as True.
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def test_the_site_starts_the_workflow_the_repository_holds():

    plugin = PLUGIN.read_text(encoding="utf-8")
    triggers = workflow()[True]

    assert f"'workflow' => '{WORKFLOW.name}'" in plugin and "'ref'      => 'main'" in plugin
    assert "workflow_dispatch" in triggers and triggers["schedule"]
    assert "/actions/workflows/%s/dispatches" in plugin


def test_one_run_at_a_time_never_cancelled_and_reading_only_the_repository():

    flow = workflow()

    assert flow["concurrency"] == {"group": "universe", "cancel-in-progress": False}
    assert flow["permissions"] == {"contents": "read"}


def test_it_asks_the_site_before_starting_anything():

    steps = workflow()["jobs"]["update"]["steps"]
    check = next(i for i, step in enumerate(steps) if step.get("id") == "changed")

    assert "publish_universe.py --check" in steps[check]["run"]
    # Everything after it waits for its answer, but stopping and the logs.
    for step in steps[check + 1:]:
        assert "steps.changed.outputs.update == 'true'" in step.get("if", "") or step.get("if") == "failure()", step


@pytest.mark.parametrize("force", ["false", "true"])
def test_without_its_secrets_it_stops_and_says_so_rather_than_failing(tmp_path, force):

    # Pushed to main before the site is set up, the daily run would otherwise
    # fail every morning: the plugin refuses an unsigned --check (10 Dec).
    step = next(step for step in workflow()["jobs"]["update"]["steps"] if step.get("id") == "changed")
    output = tmp_path / "output"
    env = {"PATH": os.environ["PATH"], "GITHUB_OUTPUT": str(output), "FORCE": force,
           "UNIVERSE_WORDPRESS_USER": "", "UNIVERSE_WORDPRESS_APP_PASSWORD": ""}

    ran = subprocess.run(["bash", "-e", "-c", step["run"]], env=env, cwd=tmp_path, capture_output=True, text=True)

    assert ran.returncode == 0, ran.stderr
    assert output.read_text() == "update=false\n"
    assert "::notice::Not set up" in ran.stdout


def test_the_secrets_are_the_ones_the_publisher_reads():

    names = set(workflow()["jobs"]["update"]["env"])
    publisher_reads = set(re.findall(r'setting\("([A-Z_]+)"\)', (ROOT / "scripts" / "publish_universe.py").read_text(encoding="utf-8")))

    assert {"UNIVERSE_WORDPRESS_USER", "UNIVERSE_WORDPRESS_APP_PASSWORD", "WORDPRESS_URL"} <= names & publisher_reads


def test_the_state_kept_is_the_state_the_runner_writes_and_git_never_holds():

    steps = workflow()["jobs"]["update"]["steps"]
    restored = next(step for step in steps if step.get("uses", "").startswith("actions/cache/restore"))
    saved = next(step for step in steps if step.get("uses", "").startswith("actions/cache/save"))
    paths = restored["with"]["path"].split()

    assert paths == saved["with"]["path"].split() and restored["with"]["key"] == saved["with"]["key"]

    runner = RUNNER.read_text(encoding="utf-8")
    assert 'STATE="$ROOT/.universe-state"' in runner and "MAP_IMAGES_DIR=../.universe-state/images" in runner
    for path in paths[1:]:
        assert f'"$ROOT/{path}"' in runner, path

    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/.universe-state/" in ignored and "/.universe-logs/" in ignored and "/backend/data/imports/" in ignored


def test_the_runner_listens_on_this_machine_only_and_writes_no_password_to_a_file():

    runner = RUNNER.read_text(encoding="utf-8")

    assert runner.count("uv run uvicorn") == runner.count("--host 127.0.0.1") == 1 and '-p "127.0.0.1:$NEO4J_PORT:7687"' in runner
    assert 'start_service inference "$INFERENCE_PORT"' in runner and 'start_service backend "$BACKEND_PORT"' in runner
    # The WordPress password reaches the scripts from the environment, never backend/.env.
    env_file = runner.split("cat > \"$ROOT/backend/.env\" <<EOF", 1)[1].split("\nEOF", 1)[0]
    assert "WORDPRESS" not in env_file
    # And it never overwrites a backend/.env it did not write.
    assert 'if [ -e "$ROOT/backend/.env" ]' in runner
