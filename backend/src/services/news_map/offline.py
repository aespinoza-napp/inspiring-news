"""
What the universe's search and For you read, as one document, so a
universe served as plain files answers them in the reader's browser
(2026-12-10; universe/src/scripts/offline.ts; docs/decisions/deployment.md,
"The universe on the site").

Both are computed in memory from the map index's SearchContext and nothing
else: names and words (search.py), and the walks over what stories share
(for_you.py, walk.py). Reading the graph, the context holds no embeddings,
so the search is by name and word and For you has no "meaning" part - on
the backend too. This document is that context, the same articles in the
same order, with what each one shares and the settings both use, so the
browser's port gives the backend's answers: held to it by
tests/services/news_map/test_offline.py, against the TypeScript itself.

Names, titles and topic terms are folded here, by search.fold, so the
browser folds only what the reader types. Claims and evidence pages are
numbered, not written out: the walk needs to know which stories share one,
not what it says or where it is.
"""

from __future__ import annotations

from src.config import for_you as config
from src.config.topics import GROUP_OF, TOPIC_GROUP_NAMES
from src.services.news_map.index import WALK_STRENGTHS
from src.services.news_map.layout import anchors
from src.services.news_map.search import (
    MAX_ARTICLES,
    MAX_ENTITIES,
    MAX_QUERY,
    TOPIC_TERMS,
    TRIGRAM_FLOOR,
    fold,
)
from src.services.news_map.walk import MAX_STEPS, SETTLED

# Bumped when the document's shape changes, so a universe built for one
# never misreads another (offline.ts refuses a version it does not know).
OFFLINE_VERSION = 1


def offline_document(context) -> dict:
    """`context` is a news_map.search.SearchContext."""

    entity_at: dict[str, int] = {}
    entities: list[list] = []

    def entity_index(entity) -> int:
        if entity.key not in entity_at:
            entity_at[entity.key] = len(entities)
            entities.append([entity.key, entity.name, entity.type, fold(entity.name)])
        return entity_at[entity.key]

    # The context's own order of names first: the search goes down it.
    mentions = [[entity_index(entity), ids] for entity, ids in context.entity_rows]

    claim_at: dict[str, int] = {}
    page_at: dict[str, int] = {}
    article_at = {article.id: i for i, article in enumerate(context.articles)}
    articles = []

    for article in context.articles:
        articles.append({
            "id": article.id,
            "title": article.title,
            "words": fold(article.title).split(),
            "x": article.x,
            "y": article.y,
            "sortAt": article.sort_at,
            "day": article.day,
            "source": article.source,
            "verdict": article.verdict,
            "group": article.group,
            "topics": [[key, confidence] for key, confidence in article.topics],
            "entities": [entity_index(entity) for entity in article.entities],
            # In the walk's own order (walk._connections): claims as the
            # article lists them, evidence pages sorted.
            "claims": [claim_at.setdefault(claim, len(claim_at)) for claim in article.claims],
            "evidence": [page_at.setdefault(url, len(page_at)) for url in sorted(article.evidence)],
        })

    return {
        # Not the index's version: that moves with files' timestamps (the
        # labels, the photos' manifest, site.json), and a file that changes
        # when nothing a reader sees did would publish the universe again
        # after every update (scripts/publish_universe.py compares content).
        "offline": OFFLINE_VERSION,
        "articles": articles,
        "entities": entities,
        # Each name with its stories, by index: the context's ids, sorted.
        "mentions": [[e, [article_at[i] for i in ids if i in article_at]] for e, ids in mentions],
        "topicNames": {key: anchor.name for key, anchor in anchors().items()},
        "groupNames": dict(TOPIC_GROUP_NAMES),
        "groupOf": dict(GROUP_OF),
        "topicTerms": [[term, key, stem] for term, key, stem in TOPIC_TERMS],
        "search": {
            "maxQuery": MAX_QUERY,
            "maxEntities": MAX_ENTITIES,
            "maxArticles": MAX_ARTICLES,
            "trigramFloor": TRIGRAM_FLOOR,
        },
        "forYou": {
            "weights": dict(config.FOR_YOU_WEIGHTS),
            "walked": list(config.WALKED_PARTS),
            "restart": config.WALK_RESTART,
            "divided": config.WALK_DIVIDED,
            "strengths": dict(WALK_STRENGTHS),
            "settled": SETTLED,
            "maxSteps": MAX_STEPS,
            "topicFullConfidence": config.TOPIC_FULL_CONFIDENCE,
            "groupShare": config.GROUP_SHARE,
            "freshnessHalfLifeDays": config.FRESHNESS_HALF_LIFE_DAYS,
            "diversityWindow": config.DIVERSITY_WINDOW,
            "maxFromAFollowedTopic": config.MAX_FROM_A_FOLLOWED_TOPIC,
            "maxFromAnotherTopic": config.MAX_FROM_ANOTHER_TOPIC,
            "sameOutletSeconds": config.SAME_OUTLET_SECONDS,
            "notInterestedFloor": config.NOT_INTERESTED_FLOOR,
        },
    }
