"""
Two requests at once never use one model's tokenizer together (loading.py:
"RuntimeError: Already borrowed", 2026-11-26). Fakes, not the real models:
the real race needs the right microsecond, and these raise what it raised
whenever two calls overlap.
"""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy
import torch

from src.embeddings import EmbeddingModel
from src.entities import EntityModel
from src.grounding import GroundingModel
from src.sentiment import SentimentModel
from src.translation import Translator

CALLS = 6


class Borrowed:
    """What a shared tokenizer does: refuses a call that overlaps another."""

    def __init__(self):
        self._busy = threading.Lock()
        self.calls = 0

    def __call__(self):

        if not self._busy.acquire(blocking=False):
            raise RuntimeError("Already borrowed")

        try:
            self.calls += 1
            time.sleep(0.02)
        finally:
            self._busy.release()


def at_once(call) -> list:

    start = threading.Barrier(CALLS)

    def run(_):
        start.wait()
        return call()

    with ThreadPoolExecutor(max_workers=CALLS) as pool:
        return list(pool.map(run, range(CALLS)))


def embedding_model() -> tuple[EmbeddingModel, Borrowed]:

    shared = Borrowed()

    def tokenizer(text, **_):
        shared()
        return {"input_ids": text.split()}

    def encode(texts, **_):
        shared()
        return numpy.ones(2) if isinstance(texts, str) else numpy.ones((len(texts), 2))

    model = EmbeddingModel()
    model._model = SimpleNamespace(tokenizer=tokenizer, encode=encode, max_seq_length=512)

    return model, shared


def test_single_texts_are_embedded_one_at_a_time():

    model, shared = embedding_model()

    assert at_once(lambda: model.encode("a text")) == [[1.0, 1.0]] * CALLS
    assert shared.calls == CALLS


def test_counting_a_lists_tokens_waits_its_turn_too():

    model, _ = embedding_model()

    assert at_once(lambda: model.encode_many(["one", "two words"])) == [[[1.0, 1.0]] * 2] * CALLS


def test_entities_are_extracted_one_at_a_time():

    shared = Borrowed()

    def inference(pieces, **_):
        shared()
        return [[{"label": "city", "text": "Girona"}] for _ in pieces]

    model = EntityModel()
    model._model = SimpleNamespace(inference=inference)

    assert at_once(lambda: model.extract("Girona is a city.")) == [{"city": ["Girona"]}] * CALLS
    assert shared.calls == CALLS


def test_sentiment_is_read_one_at_a_time():

    shared = Borrowed()

    def tokenizer(*_, **__):
        shared()
        return {}

    model = SentimentModel()
    model._tokenizer = tokenizer
    model._model = lambda **_: SimpleNamespace(logits=torch.tensor([[0.0, 0.0, 5.0]]))

    assert [result.label for result in at_once(lambda: model.analyze("Good news."))] == ["positive"] * CALLS
    assert shared.calls == CALLS


class FakeTokenizer:
    """Refuses to overlap, like the rest; what it returns is only shaped right."""

    eos_token = "</s>"

    def __init__(self, shared: Borrowed):
        self.shared = shared

    def __call__(self, texts, **_):
        self.shared()
        if isinstance(texts, str):
            return {"input_ids": texts.split()}
        return {"input_ids": torch.ones((len(texts), 2), dtype=torch.long)}

    def batch_decode(self, generated, **_):
        self.shared()
        return ["in English"] * generated.size(0)


def test_pairs_are_scored_one_batch_at_a_time():
    """Counting a document's tokens, to cut it into chunks, included."""

    shared = Borrowed()

    model = GroundingModel()
    model._tokenizer = FakeTokenizer(shared)
    model._model = lambda input_ids: SimpleNamespace(logits=torch.zeros((input_ids.size(0), 2)))

    results = at_once(lambda: model.score_many([("One sentence. Another one.", "A claim.")]))

    assert [[score.support for score in scores] for scores in results] == [[0.5]] * CALLS
    assert shared.calls >= CALLS * 2


def test_texts_are_translated_one_batch_at_a_time():

    shared = Borrowed()

    translator = Translator()
    translator._models["es"] = (
        FakeTokenizer(shared),
        SimpleNamespace(generate=lambda input_ids, **_: input_ids),
    )

    assert at_once(lambda: translator.to_english(["Una frase."], "es")) == [["in English"]] * CALLS
    assert shared.calls == CALLS * 2
