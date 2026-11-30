"""PhotoStudio and PhotoStore: sessions, prompts, painting, verdicts, the pre-prompt's versions and the summary."""

import inspect

import pytest

from src.models.photos.photo import ASPECTS
from src.services.photos.painter import GPUS, ModalPainter
from src.services.photos.preprompt import DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID
from src.services.photos.store import INTERRUPTED, PhotoStore, SessionBusy
from src.services.photos.studio import InvalidRequest, draft_text
from tests.services.fact_checker.fakes import FakeLLMClient
from tests.services.photos.photo_fakes import FakePainter, make_studio, prompt_answer, run_inline


def test_the_fake_painter_takes_what_the_real_one_takes():

    assert inspect.signature(FakePainter.paint) == inspect.signature(ModalPainter.paint)
    assert inspect.signature(FakePainter.configured) == inspect.signature(ModalPainter.configured)


def test_a_session_gets_its_prompt_then_photos_each_recording_what_made_it(tmp_path, monkeypatch):

    flux = FakePainter()
    studio = run_inline(make_studio(tmp_path, painter=flux), monkeypatch)

    session = studio.create("Volunteers planted 40,000 oaks.", title="Un bosque")

    assert session.busy is None and session.error is None
    assert len(session.prompts) == 1

    session = studio.paint(session.id, aspect="4:5", steps=24, guidance=3.5, seed=100, count=2)

    assert [call["seed"] for call in flux.calls] == [100, 101]
    assert (flux.calls[0]["width"], flux.calls[0]["height"]) == ASPECTS["4:5"]

    first = session.photos[0]

    assert first.prompt == session.prompts[0].prompt
    assert first.preprompt_id == DEFAULT_PREPROMPT_ID
    assert first.prompt_origin == "model"
    assert first.steps == 24 and first.seed == 100
    assert (first.gpu, first.variant, first.device) == ("A10", "sd35-large", "NVIDIA A10")
    assert first.cost_usd == pytest.approx(50.0 * GPUS["A10"]["usdPerSecond"])
    assert studio.store.image_path(session.id, first.file).read_bytes()[:2] == b"\xff\xd8"


def test_a_failure_halfway_keeps_the_photos_before_it_and_says_why(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path, painter=FakePainter(fail_on=2)), monkeypatch)
    session = studio.create("Text.")

    session = studio.paint(session.id, aspect="16:9", steps=28, guidance=3.5, count=3)

    assert len(session.photos) == 1
    assert "out of memory" in session.error
    assert session.busy is None


def test_a_persons_edit_is_a_prompt_of_its_own_and_the_models_stays(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path), monkeypatch)
    session = studio.create("Text.")

    session = studio.edit_prompt(session.id, "  Hands   pressing soil around an oak sapling, macro, morning light. ")

    assert [prompt.origin for prompt in session.prompts] == ["model", "person"]
    assert session.prompts[1].prompt == "Hands pressing soil around an oak sapling, macro, morning light."
    assert session.prompts[1].preprompt_id == session.prompts[0].preprompt_id

    with pytest.raises(InvalidRequest):
        studio.edit_prompt(session.id, session.prompts[1].prompt)

    session = studio.paint(session.id, aspect="1:1", steps=20, guidance=3.5, prompt_index=0)

    assert session.photos[0].prompt_origin == "model"


def test_no_photo_is_asked_for_without_modal_set_up(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path, painter=FakePainter(configured=False)), monkeypatch)
    session = studio.create("Text.")

    with pytest.raises(InvalidRequest, match="MODAL_TOKEN_ID"):
        studio.paint(session.id, aspect="16:9", steps=28, guidance=3.5)


def test_a_failed_prompt_is_the_sessions_error(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path, llm=FakeLLMClient(None)), monkeypatch)

    session = studio.create("Text.")

    assert session.prompts == []
    assert "not the JSON object" in session.error


def test_a_busy_session_refuses_a_second_step(tmp_path):

    studio = make_studio(tmp_path)
    # The first prompt written inline, so no thread of its own is left to
    # release the session behind the test's back (it did, in the full suite).
    original = studio.store.run_in_background
    studio.store.run_in_background = lambda *args, **kwargs: original(*args, **{**kwargs, "wait": True})
    session = studio.create("Text.")
    studio.store.run_in_background = original

    # Busy as a running step would leave it.
    studio.store.claim(session.id, "generating")

    with pytest.raises(SessionBusy):
        studio.write_prompt(session.id)

    # A restart releases it, saying so.
    reopened = PhotoStore(tmp_path / "photos")

    assert reopened.get(session.id).busy is None
    assert reopened.get(session.id).error == INTERRUPTED


def test_the_pre_prompts_versions_are_its_texts(tmp_path):

    store = PhotoStore(tmp_path / "photos")

    assert store.current_preprompt().id == DEFAULT_PREPROMPT_ID
    assert store.preprompt_versions() == []

    first = store.save_preprompt("Only landscapes, no people.", note="landscapes")
    second = store.save_preprompt("Close-ups of hands at work.")
    again = store.save_preprompt("  Only landscapes, no people.  ")

    assert again.id == first.id and again.note == "landscapes"
    assert [version.id for version in store.preprompt_versions()] == [second.id, first.id]
    assert store.current_preprompt().id == first.id

    store.save_preprompt(DEFAULT_PREPROMPT)

    assert store.current_preprompt().id == DEFAULT_PREPROMPT_ID


def test_verdicts_are_counted_per_pre_prompt_and_split_by_the_part_they_blame(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path), monkeypatch)

    session = studio.create("Text.")
    session = studio.paint(session.id, aspect="16:9", steps=28, guidance=3.5, count=2)

    studio.store.save_preprompt("Close-ups of hands at work.")
    session = studio.write_prompt(session.id)
    session = studio.paint(session.id, aspect="16:9", steps=28, guidance=3.5)

    one, two, three = (photo.id for photo in session.photos)

    studio.judge(session.id, one, "use", ["fits-story", "looks-real"])
    studio.judge(session.id, two, "reject", ["wrong-subject", "artifacts"], note="Not the valley")
    studio.judge(session.id, three, "almost", ["faces-hands"])

    with pytest.raises(InvalidRequest):
        studio.judge(session.id, one, "maybe", [])

    with pytest.raises(InvalidRequest):
        studio.judge(session.id, one, "use", ["nice"])

    summary = studio.summary()
    by_id = {row["id"]: row for row in summary["preprompts"]}

    assert summary["preprompts"][0]["id"] == DEFAULT_PREPROMPT_ID
    assert by_id[DEFAULT_PREPROMPT_ID]["photos"] == 2
    assert by_id[DEFAULT_PREPROMPT_ID]["use"] == 1 and by_id[DEFAULT_PREPROMPT_ID]["reject"] == 1
    assert by_id[DEFAULT_PREPROMPT_ID]["useRate"] == 0.5
    assert [row["current"] for row in summary["preprompts"]] == [False, True]
    assert summary["notUsed"] == {"photos": 2, "namingPrompt": 1, "namingImage": 2, "namingNeither": 0}
    assert summary["cost"]["photos"] == 3 and summary["cost"]["gpuSeconds"] == 150.0

    rows = studio.dataset()

    assert [row["verdict"] for row in rows] == ["use", "reject", "almost"]
    assert rows[1]["note"] == "Not the valley"
    assert studio.as_csv(rows).splitlines()[2].count("wrong-subject|artifacts") == 1


def test_a_drafts_text_is_its_words_without_its_citations():

    class Content:
        title = "Un bosque vuelve"
        subtitle = "Cuarenta mil robles"
        body = "Los vecinos plantaron robles [1]. El río volvió [2, 3]."

    class Draft:
        content = Content()

    title, text = draft_text(Draft())

    assert title == "Un bosque vuelve"
    assert text == "Un bosque vuelve\n\nCuarenta mil robles\n\nLos vecinos plantaron robles. El río volvió."


def test_the_prompt_writer_sees_the_current_pre_prompt(tmp_path, monkeypatch):

    llm = FakeLLMClient(prompt_answer())
    studio = run_inline(make_studio(tmp_path, llm=llm), monkeypatch)

    studio.store.save_preprompt("Only landscapes, no people.")
    session = studio.create("Text.")

    system, _ = llm.calls[0]

    assert system.endswith("Only landscapes, no people.")
    assert session.prompts[0].preprompt_id == studio.store.current_preprompt().id


def test_the_gpu_and_model_are_chosen_per_photo_and_priced_by_the_gpu(tmp_path, monkeypatch):

    flux = FakePainter()
    studio = run_inline(make_studio(tmp_path, painter=flux), monkeypatch)
    session = studio.create("Text.")

    session = studio.paint(session.id, aspect="16:9", steps=4, guidance=3.5, gpu="L4", variant="sd35-large-turbo")

    photo = session.photos[0]

    # A distilled model takes no guidance: none is sent, and the record says so.
    assert (flux.calls[0]["gpu"], flux.calls[0]["model"], flux.calls[0]["guidance"]) == ("L4", "sd35-large-turbo", 0.0)
    assert (photo.gpu, photo.variant, photo.guidance) == ("L4", "sd35-large-turbo", 0.0)
    assert photo.cost_usd == pytest.approx(50.0 * GPUS["L4"]["usdPerSecond"])

    rates = studio.summary()["cost"]["rates"]

    assert [(rate["variant"], rate["gpu"], rate["photos"]) for rate in rates] == [("sd35-large-turbo", "L4", 1)]


def test_steps_outside_the_models_range_and_unknown_gpus_are_refused(tmp_path, monkeypatch):

    flux = FakePainter()
    studio = run_inline(make_studio(tmp_path, painter=flux), monkeypatch)
    session = studio.create("Text.")

    with pytest.raises(InvalidRequest, match="1 to 8 steps"):
        studio.paint(session.id, aspect="16:9", steps=20, guidance=0, variant="flux-schnell")

    with pytest.raises(InvalidRequest, match="Unknown GPU"):
        studio.paint(session.id, aspect="16:9", steps=20, guidance=3.5, gpu="T4")

    assert flux.calls == []


def test_an_unknown_default_in_env_falls_back_rather_than_stopping(tmp_path):

    from src.services.photos.studio import PhotoStudio

    studio = PhotoStudio(make_studio(tmp_path).store, None, FakePainter(), default_gpu="RTX", default_model="pro")

    assert (studio.default_gpu, studio.default_model) == ("A10", "sd35-large")


def test_a_model_named_by_its_hugging_face_repository_is_that_model(tmp_path, monkeypatch):
    """.env_global named PHOTO_MODEL=black-forest-labs/FLUX.1-schnell (2026-11-26) and was taken for the default."""

    from src.services.photos.painter import resolve_model
    from src.services.photos.studio import PhotoStudio

    assert resolve_model("black-forest-labs/FLUX.1-schnell") == "flux-schnell"
    assert resolve_model("STABILITYAI/stable-diffusion-3.5-large-turbo") == "sd35-large-turbo"
    assert resolve_model("flux-dev") == "flux-dev"
    assert resolve_model("FLUX.1-schnell") is None

    flux = FakePainter()
    base = make_studio(tmp_path)
    studio = PhotoStudio(base.store, base.writer, flux,
                         default_model="black-forest-labs/FLUX.1-schnell")

    assert studio.default_model == "flux-schnell"

    run_inline(studio, monkeypatch)
    session = studio.create("Text.")
    studio.paint(session.id, aspect="16:9", steps=4, guidance=3.5)

    assert flux.calls[0]["model"] == "flux-schnell"


def test_a_failure_says_which_step_it_came_from(tmp_path, monkeypatch):

    studio = run_inline(make_studio(tmp_path, painter=FakePainter(fail_on=1)), monkeypatch)
    session = studio.create("Text.")

    assert session.error_step is None

    session = studio.paint(session.id, aspect="16:9", steps=20, guidance=3.5)

    assert (session.error_step, "out of memory" in session.error) == ("generating", True)

    prompted = run_inline(make_studio(tmp_path / "other", llm=FakeLLMClient(None)), monkeypatch).create("Text.")

    assert prompted.error_step == "prompting"
