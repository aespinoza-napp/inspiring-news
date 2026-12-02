"""The news the pipeline proposes, into the database (services/imports/news_sync.py)."""

import json
import time

import pytest

from src.database.neo4j_client import GraphUnavailable, ReadResult
from src.models.core.news import News
from src.services.imports.news_sync import NewsRefused, NewsSync
from src.services.selection.selection_service import SelectionBusy


def candidate(n, group="health"):
    return {"url": f"https://example.org/{group}/story-{n}", "title": f"Story {n} of {group}", "source": "example"}


class Rounds:

    def __init__(self):
        self.saved = []

    def save(self, round_):
        self.saved.append(dict(round_))


class Selection:
    """SelectionService as the step uses it: a round per group, then the AI's choice of it."""

    def __init__(self, candidates=None, scores=None, failing=(), busy=0, unreadable=()):
        self.candidates = candidates or {}
        self.scores = scores or {}
        self.failing = set(failing)
        self.unreadable = set(unreadable)
        self.busy = busy
        self.rounds = Rounds()
        self.made = {}
        self.asked = []

    def create_round(self, groups, source_ids, per_source):
        (group,) = groups
        if group in self.unreadable:
            raise RuntimeError("feeds down")
        round_ = {"id": f"round-{group}", "groups": groups, "candidates": list(self.candidates.get(group, [])), "aiSelection": None}
        self.made[round_["id"]] = round_
        return round_

    def start_ai_selection(self, round_id, limit=20, min_score=6.0, scorer="llm"):
        if self.busy:
            self.busy -= 1
            raise SelectionBusy("another")
        self.asked.append((round_id, limit, min_score, scorer))
        round_ = self.made[round_id]
        group = round_["groups"][0]
        if group in self.failing:
            round_["aiSelection"] = {"status": "failed", "error": "LLM down"}
            return
        # Scored, then the best `limit` at the score or more: worst first here,
        # so the step's own order is what is tested.
        picks = [{"url": c["url"], "score": self.scores.get(c["url"], 7), "reason": "good"} for c in round_["candidates"]]
        picks = sorted(picks, key=lambda p: p["score"])[-limit:]
        round_["aiSelection"] = {"status": "done", "picks": picks, "model": "fake-model"}

    def get(self, round_id):
        return self.made[round_id]


class Analysis:

    def __init__(self, reaches_the_graph=True):
        self.asked = []
        self.reaches_the_graph = reaches_the_graph

    def analyze_news(self, news, thresholds=None, on_phase=None, **options):
        self.asked.append((news, options))
        on_phase("graph_stored" if self.reaches_the_graph else "graph_failed", {"error": "Neo4j down"})
        return {"title": news.title, "validity": {"isValid": True}, "topics": [{"topic": "public_health"}],
                "entities": {"person": ["Ada"], "city": ["Vic"]}, "storage": {"runId": "run-1"}}


class Graph:

    def __init__(self, urls=(), down=False):
        self.urls = list(urls)
        self.down = down

    def read(self, query, params=None, timeout=None, max_rows=None):
        if self.down:
            raise GraphUnavailable("Neo4j is down (fake)")
        return ReadResult(["url"], [{"url": url} for url in self.urls], False, [])


def page(url, canonical=None):
    return News(source_id="example", url=canonical or url, title=f"Fetched {url}", content="Words. " * 200)


class Made:

    def __init__(self, tmp_path, selection, lake=(), graph=None, analysis=None, fetch=None, busy=()):
        self.selection = selection
        self.analysis = analysis or Analysis()
        self.graph = graph or Graph()
        self.fetched = []
        self.folder = tmp_path / "news"

        def fetching(url):
            self.fetched.append(url)
            return (fetch or page)(url)

        self.busy = set(busy)
        self.sync = NewsSync(selection, self.analysis, self.graph, lambda: set(lake), self.folder,
                             fetch=fetching, busy_urls=lambda: set(self.busy), pause=lambda seconds: None)

    def run(self, groups=("health",), **options):
        self.sync.start(list(groups), **options)
        for _ in range(500):
            if not self.sync.state()["running"]:
                return self.sync.state()
            time.sleep(0.01)
        raise AssertionError("the run did not end")


def test_the_ais_picks_are_brought_in_unchecked_and_kept(tmp_path):

    made = Made(tmp_path, Selection({"health": [candidate(1), candidate(2)]}))
    state = made.run()

    assert made.fetched == [candidate(1)["url"], candidate(2)["url"]]
    news, options = made.analysis.asked[0]
    # As the site's posts: checked by nobody, never evidence, and with their names.
    assert options["verify"] is False and options["remember"] is False and options["unchecked_entities"] is True
    assert news.metadata["discovered_by"] == "news_sync" and news.metadata["round_id"] == "round-health"
    assert news.metadata["group"] == "health" and news.metadata["ai_score"] == 7

    assert state["summary"] == {"broughtIn": 2, "alreadyStored": 0, "beingAnalysed": 0, "failed": 0, "roundsFailed": 0,
                                "byGroup": {"health": 2}}
    assert [line["kind"] for line in state["results"]] == ["new", "new"]
    assert state["results"][0]["entities"] == 2 and state["results"][0]["topics"] == ["public_health"]

    # The round is /discover's, marked as the preset's, and a person can still send it.
    assert made.selection.rounds.saved[0]["preset"] == "news"

    (kept,) = made.folder.glob("*.json")
    assert json.loads(kept.read_text(encoding="utf-8"))["summary"]["broughtIn"] == 2


def test_what_the_database_has_is_never_fetched_or_written_again(tmp_path):

    one, two, three = candidate(1), candidate(2), candidate(3, "culture")
    made = Made(
        tmp_path, Selection({"health": [one, two], "culture": [three]}),
        # Held by host and path: a trailing slash or a tracking query is the same article.
        lake={"example.org/health/story-1"}, graph=Graph([two["url"] + "/?utm_source=x"]),
    )
    state = made.run(groups=("health", "culture"))

    assert made.fetched == [three["url"]] and len(made.analysis.asked) == 1
    assert [(line["url"], line["kind"]) for line in state["results"]] == [
        (one["url"], "stored"), (two["url"], "stored"), (three["url"], "new"),
    ]
    assert state["summary"]["alreadyStored"] == 2 and state["summary"]["broughtIn"] == 1


def test_a_page_that_names_a_stored_address_is_not_written(tmp_path):

    made = Made(tmp_path, Selection({"health": [candidate(1)]}), lake={"example.org/the-original"},
                fetch=lambda url: page(url, canonical="https://example.org/the-original"))
    state = made.run()

    assert made.analysis.asked == []
    assert state["results"][0]["kind"] == "stored" and state["results"][0]["storedAs"] == "https://example.org/the-original"


def test_an_article_a_person_is_checking_is_left_to_that_check(tmp_path):

    one, two = candidate(1), candidate(2)
    made = Made(tmp_path, Selection({"health": [one, two]}), busy={"example.org/health/story-1"})

    def fetch(url):
        # Sent to a full check while its page was being fetched.
        made.busy.add("example.org/health/story-2")
        return page(url)

    made.sync.fetch = lambda url: made.fetched.append(url) or fetch(url)
    state = made.run()

    assert made.fetched == [two["url"]] and made.analysis.asked == []
    assert [line["kind"] for line in state["results"]] == ["analysing", "analysing"]
    assert state["summary"]["beingAnalysed"] == 2 and state["summary"]["broughtIn"] == 0


def test_an_article_the_graph_took_meanwhile_is_never_written_over(tmp_path):

    made = Made(tmp_path, Selection({"health": [candidate(1)]}))

    def fetch(url):
        # A person's check finished while this one was fetching.
        made.graph.urls.append(url)
        return page(url)

    made.sync.fetch = fetch
    state = made.run()

    assert made.analysis.asked == [] and state["results"][0]["kind"] == "stored"


def test_the_best_picks_first_and_no_more_than_asked_a_group(tmp_path):

    found = [candidate(n) for n in range(1, 6)]
    scores = {found[0]["url"]: 6, found[1]["url"]: 9, found[2]["url"]: 8, found[3]["url"]: 7, found[4]["url"]: 10}
    made = Made(tmp_path, Selection({"health": found}, scores=scores))
    state = made.run(per_group=2)

    assert made.fetched == [found[4]["url"], found[1]["url"]]
    assert state["rounds"][0]["picks"] == 2 and made.selection.asked[0][1] == 2


def test_a_round_that_fails_is_said_and_the_other_groups_go_on(tmp_path):

    made = Made(tmp_path, Selection({"health": [candidate(1)], "culture": [candidate(2, "culture")]}, failing={"health"},
                                    unreadable={"science"}))
    state = made.run(groups=("science", "health", "culture"))

    errors = {round_["group"]: round_["error"] for round_ in state["rounds"]}
    assert "feeds down" in errors["science"] and "LLM down" in errors["health"] and errors["culture"] is None
    assert made.fetched == [candidate(2, "culture")["url"]]
    assert state["summary"]["roundsFailed"] == 2 and state["summary"]["byGroup"] == {"culture": 1}


def test_a_person_selection_on_discover_is_waited_for(tmp_path):

    made = Made(tmp_path, Selection({"health": [candidate(1)]}, busy=3))
    state = made.run()

    assert state["summary"]["broughtIn"] == 1 and len(made.selection.asked) == 1


def test_a_group_with_nothing_new_asks_no_ai(tmp_path):

    made = Made(tmp_path, Selection({}))
    state = made.run()

    assert made.selection.asked == [] and state["rounds"][0]["candidates"] == 0 and state["summary"]["broughtIn"] == 0


@pytest.mark.parametrize("fetch, analysis, says", [
    (lambda url: None, None, "Could not extract"),
    (None, Analysis(reaches_the_graph=False), "not written to Neo4j"),
])
def test_an_article_that_is_not_in_the_graph_failed(tmp_path, fetch, analysis, says):

    made = Made(tmp_path, Selection({"health": [candidate(1)]}), fetch=fetch, analysis=analysis)
    state = made.run()

    assert says in state["results"][0]["error"] and state["summary"]["failed"] == 1 and state["summary"]["broughtIn"] == 0


def test_the_request_is_checked_before_anything_runs(tmp_path):

    made = Made(tmp_path, Selection({}))

    with pytest.raises(NewsRefused, match="Unknown topic groups: violence"):
        made.sync.start(["health", "violence"])
    with pytest.raises(NewsRefused):
        # The AI proposes at most two from one topic group (ai_selector.AI_PICKS_PER_TOPIC).
        made.sync.start(["health"], per_group=3)
    with pytest.raises(NewsRefused):
        made.sync.start(["health"], scorer="claude")

    made.graph.down = True
    with pytest.raises(GraphUnavailable):
        made.sync.start(["health"])

    assert made.selection.made == {} and made.sync.state() == {"running": False, "rounds": [], "results": []}


def test_every_group_by_default_and_one_run_at_a_time(tmp_path):

    selection = Selection({})
    made = Made(tmp_path, selection)
    started = made.sync.start()

    assert started["groups"] == ["society", "science", "environment", "culture", "health"]

    if made.sync.state()["running"]:
        with pytest.raises(RuntimeError):
            made.sync.start()

    for _ in range(500):
        if not made.sync.state()["running"]:
            break
        time.sleep(0.01)

    assert [round_["group"] for round_ in made.sync.state()["rounds"]] == started["groups"]
