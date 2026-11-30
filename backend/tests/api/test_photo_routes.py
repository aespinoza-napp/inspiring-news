"""
/photos (src/api/photo_routes.py): the whole flow over HTTP, with the
studio over tmp_path, its LLM and its Modal app faked, and its background
steps run in the request's thread.
"""

import json

import pytest
from fastapi.testclient import TestClient

import src.container as container
from src.main import app
from src.models.writer.draft import ArticleDraft, DraftContent
from tests.services.photos.photo_fakes import FakePainter, make_studio, run_inline

client = TestClient(app)


@pytest.fixture
def studio(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path, painter=FakePainter()), monkeypatch)
    monkeypatch.setattr(container, "_photo_studio", studio)

    return studio


def test_config_names_what_can_be_asked(studio):

    body = client.get("/photos/config").json()

    assert body["configured"] is True
    assert body["defaults"] == {"model": "sd35-large", "gpu": "A10", "aspect": "16:9", "count": 1}
    assert {"gpu": "L4", "memoryGb": 24, "usdPerSecond": 0.000222} in body["gpus"]
    assert [(model["model"], model["steps"], model["guidance"]) for model in body["models"]] == [
        ("sd35-large", 28, 3.5), ("sd35-large-turbo", 4, None), ("sd35-medium", 40, 4.5),
        ("flux-dev", 20, 3.5), ("flux-schnell", 4, None),
    ]
    assert {"aspect": "16:9", "width": 1344, "height": 768} in body["aspects"]
    assert [verdict["verdict"] for verdict in body["verdicts"]] == ["use", "almost", "reject"]
    assert {"id": "misleading", "label": "Misleading for the news", "part": "prompt"} in body["reasons"]


def test_from_text_to_a_judged_photo(studio):

    created = client.post("/photos/sessions", json={"text": "Volunteers planted 40,000 oaks.", "title": "Un bosque"})

    assert created.status_code == 202

    session = created.json()
    session_id = session["id"]

    assert session["prompts"][0]["origin"] == "model"
    assert session["prompts"][0]["prompt"].startswith("Three volunteers")

    painted = client.post(f"/photos/sessions/{session_id}/photos", json={"aspect": "3:2", "steps": 20, "seed": 5})

    assert painted.status_code == 202

    photo = painted.json()["photos"][0]

    assert (photo["width"], photo["height"], photo["seed"], photo["steps"]) == (1216, 832, 5, 20)
    assert (photo["gpu"], photo["variant"]) == ("A10", "sd35-large")

    # The model's own defaults when none are sent, on the GPU asked for.
    schnell = client.post(f"/photos/sessions/{session_id}/photos", json={"model": "sd35-large-turbo", "gpu": "L4"}).json()["photos"][-1]

    assert (schnell["variant"], schnell["gpu"], schnell["steps"], schnell["guidance"]) == ("sd35-large-turbo", "L4", 4, 0.0)

    # By its Hugging Face repository, as .env_global may name it.
    by_repo = client.post(f"/photos/sessions/{session_id}/photos", json={"model": "black-forest-labs/FLUX.1-schnell"}).json()["photos"][-1]

    assert (by_repo["variant"], by_repo["steps"]) == ("flux-schnell", 4)

    image = client.get(f"/photos/sessions/{session_id}/photos/{photo['id']}/image")

    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert image.content[:2] == b"\xff\xd8"

    judged = client.put(
        f"/photos/sessions/{session_id}/photos/{photo['id']}/judgement",
        json={"verdict": "almost", "reasons": ["faces-hands"], "note": "Six fingers"},
    )

    assert judged.status_code == 200
    assert judged.json()["photos"][0]["judgement"]["verdict"] == "almost"

    listed = client.get("/photos/sessions").json()["sessions"]

    assert listed[0]["id"] == session_id
    assert listed[0]["verdicts"] == {"use": 0, "almost": 1, "reject": 0}

    rows = [json.loads(line) for line in client.get("/photos/dataset").text.splitlines()]

    assert rows[0]["note"] == "Six fingers" and rows[0]["seed"] == 5

    csv = client.get("/photos/dataset?format=csv")

    assert csv.headers["content-type"].startswith("text/csv")
    assert "faces-hands" in csv.text

    assert client.get("/photos/summary").json()["notUsed"]["namingImage"] == 1


def test_a_session_from_a_draft_reads_its_text(studio, draft_store):

    draft = ArticleDraft(
        id="0123456789abcdef",
        source_article_id="fedcba9876543210",
        language="es",
        content=DraftContent(title="Un bosque vuelve", subtitle="Robles", body="Plantaron robles [1]."),
        created_at="2026-11-26T10:00:00+00:00",
        updated_at="2026-11-26T10:00:00+00:00",
    )
    draft_store.save(draft)

    session = client.post("/photos/sessions", json={"draftId": draft.id}).json()

    assert session["title"] == "Un bosque vuelve"
    assert session["draftId"] == draft.id
    assert session["text"].endswith("Plantaron robles.")

    assert client.post("/photos/sessions", json={"draftId": "ffffffffffffffff"}).status_code == 404


def test_the_pre_prompt_is_saved_as_a_version(studio):

    before = client.get("/photos/preprompt").json()

    assert before["current"]["id"] == before["defaultId"]
    assert "No real person's likeness" in before["fixedRules"]

    after = client.put("/photos/preprompt", json={"text": "Only landscapes.", "note": "try"}).json()

    assert after["current"]["text"] == "Only landscapes."
    assert [version["note"] for version in after["versions"]] == ["try"]


@pytest.mark.parametrize(
    ("path", "body", "status"),
    [
        ("/photos/sessions", {"text": "   "}, 422),
        ("/photos/sessions/0123456789abcdef/photos", {}, 404),
        # Not an id at all: refused by the path pattern, before any lookup.
        ("/photos/sessions/not-an-id", None, 422),
    ],
)
def test_refusals(studio, path, body, status):

    response = client.post(path, json=body) if body is not None else client.get(path)

    assert response.status_code == status


def test_out_of_range_settings_are_refused_before_any_gpu(studio):

    session_id = client.post("/photos/sessions", json={"text": "Text."}).json()["id"]

    for body in ({"steps": 200}, {"count": 9}, {"guidance": 11}, {"aspect": "2:1"}, {"gpu": "T4"},
                 {"model": "sd35-large-turbo", "steps": 20}, {"model": "pro"}):
        assert client.post(f"/photos/sessions/{session_id}/photos", json=body).status_code == 422

    assert studio.painter.calls == []


def test_unconfigured_modal_is_a_422_naming_the_settings(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path, painter=FakePainter(configured=False)), monkeypatch)
    monkeypatch.setattr(container, "_photo_studio", studio)

    session_id = client.post("/photos/sessions", json={"text": "Text."}).json()["id"]

    response = client.post(f"/photos/sessions/{session_id}/photos", json={})

    assert response.status_code == 422
    assert "MODAL_TOKEN_ID" in response.json()["detail"]
    assert client.get("/photos/config").json()["configured"] is False
