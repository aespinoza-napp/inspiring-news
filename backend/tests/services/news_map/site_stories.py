"""
The site's posts as the graph holds them and as site.json lists them: a few
stories for the tests of the universe's map (the snapshot, the export, the
universe on the site), with one post at two addresses, a copy with a
tracking query, another outlet and a news import. Against
RecordingGraphClient: no database.
"""

import json

import pytest

from src.database.neo4j_client import ReadResult

from tests.services.graph.fake_graph_client import RecordingGraphClient
from tests.services.news_map.test_graph_source import row

SITE = "https://inspiringnews.ai"


def graph_rows() -> list[dict]:
    """The site's posts, one at two addresses, a copy with a tracking query, another outlet and a news import."""

    unicef = ("UNICEF", "organization")
    return [
        row("lobos", entities=[("Asturias", "location"), ("Fundación Oso", "organization")],
            claims=["Los lobos vuelven a Asturias.", "La Fundación Oso los cuenta."]),
        row("osos", topic="nature", entities=[("Asturias", "location"), ("Fundación Oso", "organization")],
            claims=["Hay 370 osos en la cordillera."], published_at="2025-03-02T09:00:00+00:00"),
        row("vacunas", topic="public_health", entities=[unicef, ("Brasil", "location")],
            claims=["UNICEF vacuna en Brasil."], verdict="FALSE"),
        row("escuelas", topic=None, entities=[unicef, ("Colombia", "location")],
            claims=["UNICEF abre escuelas en Colombia."]),
        # Moved: the site now publishes it under /cultura/; the old node stays.
        row("teatro", topic="arts", title="En su dirección vieja"),
        {**row("teatro", topic="arts", title="En su nueva dirección", analyzed_at="2026-11-20T10:00:00"),
         "url": f"{SITE}/cultura/teatro/", "graph_id": "g-teatro-2"},
        # The same host and path with a tracking query: one story, the later analysis.
        {**row("lobos", title="Lobos, analizado otra vez", analyzed_at="2026-12-01T08:00:00"),
         "url": f"{SITE}/medio-ambiente/lobos/?utm_source=x", "graph_id": "g-lobos-2"},
        {**row("otra", entities=[unicef]), "url": "https://www.theguardian.com/una-historia", "source_id": None,
         "title": "De otro medio"},
        {**row("noticia", entities=[unicef]), "url": "https://news.un.org/es/story/1", "source_id": "un_news",
         "title": "Una noticia que propone el pipeline"},
    ]


def site_posts() -> dict:

    def post(path, categories, tags, text):
        return {"url": f"{SITE}{path}", "title": path, "categories": categories, "tags": tags,
                "text": text, "sources": [{"text": "Fuente", "url": "https://example.org/a"}], "fingerprint": path}

    return {"site": "inspiringnews.ai", "posts": {
        "1": post("/medio-ambiente/lobos/", ["MEDIO AMBIENTE"], ["Lobos", "Asturias"], "Los lobos.\n\nVuelven."),
        "2": post("/medio-ambiente/osos/", ["MEDIO AMBIENTE"], ["Osos"], "Los osos."),
        "3": post("/medio-ambiente/vacunas/", ["SALUD"], ["UNICEF"], "Vacunas."),
        "4": post("/medio-ambiente/escuelas/", ["SOCIEDAD"], ["UNICEF", "Educación"], "Escuelas."),
        "5": post("/cultura/teatro/", ["CULTURA"], [], "Teatro."),
    }}


@pytest.fixture
def files(tmp_path):

    site = tmp_path / "site.json"
    site.write_text(json.dumps(site_posts()), encoding="utf-8")

    labels = tmp_path / "wordpress-labels.json"
    labels.write_text(json.dumps({"articles": {
        "https://www.theguardian.com/una-historia": {"closest_topic": "arts", "tags": ["otra"]},
    }}), encoding="utf-8")

    return site, str(labels)


def reads(times: int = 4) -> RecordingGraphClient:
    return RecordingGraphClient([ReadResult(["url"], graph_rows(), False, []) for _ in range(times)])
