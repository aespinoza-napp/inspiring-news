"""
The universe laid out by the site's own sections (2026-12-14), when the map
shows only what inspiringnews.ai publishes (MAP_SITE_ONLY).

Asked for by the author: the universe "aligned according to the topic of the
actual web ... and it should have the same labels in the map". Until then its
sections were our classifier's five groups (Society, Science, Environment,
Culture, Health), which the site does not have, and Technology was a topic of
Science where the site has a section of its own. So here:

- **A story's section is the site's**: the first part of its address, which
  is the category WordPress files it under (`/salud/...`); its other
  categories do not move it. 157 posts on 14 Dec: sociedad 43, cultura 27,
  medio-ambiente 26, buenas-de-la-semana 24, salud 18, ciencia 14,
  tecnologia 5.
- **The six sections are equal sectors**, in SECTIONS' order clockwise from
  the top, not as wide as their number of posts: a new post would move every
  other one, and the layout's rule is that positions are stable (layout.py).
- **The week's good news sit in the centre.** "Buenas de la semana" gathers
  five stories of different sections each week (the author: "a little
  ambiguous because it is done based on different" news), so it is not one
  more sector: its posts are a hub within HUB_RADIUS of the centre, between
  every section, and the map says so (`hub: true`).
- **Inside a section, our topics only cluster.** Each of our 23 topics is in
  one section, so its anchor and its key are one; a story sits at the anchor
  of its best topic its section lists, else at the section's first (the
  site's category's own topic, CATEGORY_TOPICS). The map draws the sections'
  names, the site's, and no topic's (`site: true`).

Everything is a function of one story, like layout.place: no corpus
statistic, so a new post never moves another.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit

from src.config.topics import TOPICS
from src.config.wordpress_labels import SECTION_NAMES
from src.services.news_map.layout import (
    CLUSTER_RADIUS, DEPTH, INNER_RADIUS, LAYOUT_VERSION, OUTER_RADIUS, RIM_RADIUS, Placement, _hash_offset,
    ranked_topics,
)

# The site's sections, clockwise from the top, each with the topics of ours
# that cluster its posts, its category's own topic first. Neighbours chosen
# so that the sections nearest in subject sit side by side: Ciencia between
# Sociedad and Tecnología, Salud beside Medio ambiente, Cultura back beside
# Sociedad.
SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("sociedad", ("community", "education", "employment", "cities", "inspiration")),
    ("ciencia", ("biology", "research", "space")),
    ("tecnologia", ("technology", "energy")),
    ("salud", ("medicine", "public_health", "mental_health", "nutrition", "fitness")),
    ("medio-ambiente", ("nature", "climate", "sustainability", "food")),
    ("cultura", ("entertainment", "arts", "heritage", "literature")),
)

HUB = "buenas-de-la-semana"

# The empty space between two sections, in radians (a sector is 60 degrees).
SECTION_GAP = 0.12

# The hub's reach: inside the inner ring's clusters (0.60 - 0.075).
HUB_RADIUS = 0.3

_SECTION_KEYS = frozenset(key for key, _ in SECTIONS)

# The site's categories, as its posts list them ("MEDIO AMBIENTE") or as
# labels_of names them ("Medio ambiente"), for a post whose address names no
# section. "Sin categoría" is WordPress's own, no section.
_SECTION_OF_CATEGORY = {SECTION_NAMES[key].casefold(): key for key in (*_SECTION_KEYS, HUB)}


@dataclass(frozen=True)
class SiteAnchor:
    topic: str
    section: str
    x: float
    y: float


def _span() -> float:
    return 2 * math.pi / len(SECTIONS) - SECTION_GAP


def section_angle(index: int) -> float:
    """The centre of the index-th section, in radians: the first at the top, then clockwise."""

    return math.pi / 2 - index * 2 * math.pi / len(SECTIONS)


@lru_cache(maxsize=1)
def site_anchors() -> dict[str, SiteAnchor]:
    """Every topic's anchor in its section, by topic key, in SECTIONS' order."""

    placed: dict[str, SiteAnchor] = {}
    span = _span()

    for index, (section, topics) in enumerate(SECTIONS):

        start = section_angle(index) + span / 2
        slot = span / len(topics)

        for j, topic in enumerate(topics):
            # Clockwise from the section's start, on alternating rings.
            angle = start - (j + 0.5) * slot
            radius = OUTER_RADIUS if j % 2 == 0 else INNER_RADIUS
            placed[topic] = SiteAnchor(topic=topic, section=section, x=radius * math.cos(angle), y=radius * math.sin(angle))

    return placed


def site_frame() -> dict:
    """The fixed part of the site's map: its sections, the hub last, and the anchors that cluster them."""

    span = _span()

    return {
        "layout": LAYOUT_VERSION,
        "site": True,
        "groups": [
            *({"key": key, "name": SECTION_NAMES[key], "angle": round(section_angle(i), 6), "span": round(span, 6)}
              for i, (key, _) in enumerate(SECTIONS)),
            {"key": HUB, "name": SECTION_NAMES[HUB], "angle": 0.0, "span": 0.0, "hub": True},
        ],
        "topics": [
            {"key": a.topic, "name": TOPICS[a.topic].name, "group": a.section, "x": round(a.x, 4), "y": round(a.y, 4)}
            for a in site_anchors().values()
        ],
    }


def section_of_post(url: str, categories=()) -> str | None:
    """The site's section of a post: the one its address names, else its first category's; None for neither."""

    first = urlsplit(str(url)).path.strip("/").split("/")[0]

    if first in _SECTION_KEYS or first == HUB:
        return first

    for category in categories or ():
        found = _SECTION_OF_CATEGORY.get(str(category).strip().casefold())
        if found:
            return found

    return None


@dataclass(frozen=True)
class SitePlacement:
    placement: Placement
    # The topic whose anchor placed it; None in the hub or on the rim.
    anchor: str | None


def place_post(article_id: str, section: str | None, topics) -> SitePlacement:
    """
    Where one of the site's posts goes: in its section, at the anchor of its
    best topic the section lists (else the section's first); in the centre
    for the week's good news; on the rim, unplaced, with no section.
    `topics` as the graph gives them ([{"topic", "confidence"}]).
    """

    ranked = tuple(key for key, _ in ranked_topics(topics))
    depth = _hash_offset(f"z:{article_id}", DEPTH)[0]

    if section == HUB:
        dx, dy = _hash_offset(article_id, HUB_RADIUS)
        return SitePlacement(Placement(x=dx, y=dy, group=HUB, topics=ranked, approximate="no_vector", z=depth), None)

    listed = dict(SECTIONS).get(section or "")

    if not listed:
        dx, dy = _hash_offset(article_id, 1.0)
        angle = math.atan2(dy, dx)
        return SitePlacement(Placement(x=RIM_RADIUS * math.cos(angle), y=RIM_RADIUS * math.sin(angle), group=None,
                                       topics=ranked, approximate="no_topic", z=depth), None)

    topic = next((key for key in ranked if key in listed), listed[0])
    anchor = site_anchors()[topic]
    # No vector in the graph: a fixed offset by its id, as layout.place gives one.
    dx, dy = _hash_offset(article_id, CLUSTER_RADIUS)

    return SitePlacement(
        Placement(x=anchor.x + dx, y=anchor.y + dy, group=section, topics=ranked, approximate="no_vector", z=depth),
        topic,
    )
