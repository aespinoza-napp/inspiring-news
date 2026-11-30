"""PhotoPromptWriter: an article and the pre-prompt to a FLUX prompt, one LLM call."""

import pytest

from src.services.llms import LLMUnavailableError
from src.services.photos.preprompt import DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID, FIXED_RULES
from src.services.photos.prompt_writer import MAX_ARTICLE_CHARS, MAX_PROMPT_CHARS, PhotoPromptWriter, PromptNotWritten
from tests.services.fact_checker.fakes import FakeLLMClient
from tests.services.photos.photo_fakes import prompt_answer


def test_the_model_reads_the_rules_the_brief_and_the_article():

    llm = FakeLLMClient(prompt_answer())

    prompt = PhotoPromptWriter(llm).write(
        "Volunteers planted 40,000 oaks in the valley.",
        DEFAULT_PREPROMPT,
        DEFAULT_PREPROMPT_ID,
        title="Un bosque vuelve al valle",
        indications="Close on the hands.",
    )

    system, user = llm.calls[0]

    # The fixed rules first, then the brief: the rules hold whatever the brief says.
    assert system.startswith(FIXED_RULES)
    assert system.index(FIXED_RULES) < system.index(DEFAULT_PREPROMPT.splitlines()[0])
    assert "HEADLINE: Un bosque vuelve al valle" in user
    assert "Close on the hands." in user
    assert "40,000 oaks" in user

    assert prompt.origin == "model"
    assert prompt.preprompt_id == DEFAULT_PREPROMPT_ID
    assert prompt.prompt.startswith("Three volunteers")
    assert prompt.alt.startswith("Ilustración:")
    assert prompt.language == "es"
    assert prompt.avoid == ["the mayor's face: a real person"]
    assert prompt.indications == "Close on the hands."


def test_a_long_article_is_cut_to_its_opening_and_the_record_says_how_much():

    llm = FakeLLMClient(prompt_answer())
    article = "word " * (MAX_ARTICLE_CHARS // 2)

    prompt = PhotoPromptWriter(llm).write(article, DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID)

    _, user = llm.calls[0]

    assert "THE ARTICLE (its opening):" in user
    assert prompt.read_chars == MAX_ARTICLE_CHARS


def test_an_answer_without_a_prompt_is_refused_not_painted():

    with pytest.raises(PromptNotWritten):
        PhotoPromptWriter(FakeLLMClient(prompt_answer(prompt="  "))).write("Text.", DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID)

    with pytest.raises(PromptNotWritten):
        PhotoPromptWriter(FakeLLMClient(None)).write("Text.", DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID)


def test_no_model_reached_is_its_own_failure():

    with pytest.raises(LLMUnavailableError):
        PhotoPromptWriter(FakeLLMClient(LLMUnavailableError("down"))).write("Text.", DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID)


def test_an_overlong_prompt_is_cut_at_a_sentence_and_odd_fields_are_tolerated():

    sentence = "A volunteer kneels to plant an oak sapling in dark soil. "
    answer = prompt_answer(prompt=sentence * 60, avoid="not a list", language=None)

    prompt = PhotoPromptWriter(FakeLLMClient(answer)).write("Text.", DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID)

    assert len(prompt.prompt) <= MAX_PROMPT_CHARS
    assert prompt.prompt.endswith(".")
    assert prompt.avoid == []
    assert prompt.language is None


@pytest.mark.parametrize(
    ("written", "kept"),
    [
        # gpt-oss-120b's own two answers on 2026-11-26, before and after the brief said not to.
        (
            "hopeful and quiet atmosphere, space on the right side for a headline.",
            "hopeful and quiet atmosphere, space on the right side.",
        ),
        (
            "gentle film grain, hopeful atmosphere, open sky in background for headline space",
            "gentle film grain, hopeful atmosphere, open sky in background",
        ),
        ("soft light, leaving copy space at the top", "soft light, leaving empty space at the top"),
        ("a plain wall with room for text on the left.", "a plain wall on the left."),
        # Not about the frame's purpose: left alone.
        ("a teacher writes on a blackboard, children read a textbook", "a teacher writes on a blackboard, children read a textbook"),
    ],
)
def test_no_words_say_a_part_of_the_frame_is_for_text(written, kept):

    from src.services.photos.prompt_writer import without_lettering_cues

    assert without_lettering_cues(written) == kept


def test_the_cleanup_runs_on_the_models_prompt():

    answer = prompt_answer(prompt="Volunteers plant oaks at dawn, open sky in background for headline space.")

    prompt = PhotoPromptWriter(FakeLLMClient(answer)).write("Text.", DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID)

    assert prompt.prompt == "Volunteers plant oaks at dawn, open sky in background."
