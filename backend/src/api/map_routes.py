"""
The news map (docs/goals.md, "News map"): every published article as a
point, its topics in sections, its entities and related articles.

Open, like /reader, and for the same reason: each route returns what the
public reader page already shows anyone - publishable articles, their
title, outlet, day, topics, entities and verdict - and nothing of a body,
a lineage or a scraped page (src/services/news_map/index.py). A key the
frontend attaches for every visitor would protect nothing. The one body
served is the site's own post's, which the site shows anyone (2026-12-02,
GET /map/articles/{id}/text).

The articles come gzipped with an ETag that changes only when the set of
published articles or the layout does, so a reader's browser revalidates
for a 304 rather than downloading the map again.
"""

from __future__ import annotations

import gzip
import re
from contextlib import contextmanager

from fastapi import APIRouter, Header, HTTPException, Path, Query, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.container import get_map_index, get_map_search
from src.services.news_map.for_you import ReaderProfile, rank
from src.services.news_map.offline import offline_document
from src.services.news_map.search import MAX_QUERY
from src.services.rate_limit import RateLimited, RateLimiter

router = APIRouter(prefix="/map")

DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@contextmanager
def graph_reachable():
    """
    With MAP_SOURCE=graph the map reads Neo4j (news_map/graph_source.py).
    Down before its first read, that is a 503, as /graph/* answers: an
    empty map would read as "nothing was imported". Once read, the index
    serves its last read and never raises this.
    """

    from src.database.neo4j_client import GraphUnavailable
    from src.services.news_map.graph_source import SiteNotRead

    try:
        yield
    except SiteNotRead as exc:
        raise HTTPException(status_code=503, detail=f"{exc} Run ./scripts/update_app.sh (MAP_SITE_ONLY).")
    except GraphUnavailable as exc:
        from src.config.settings import settings

        # MAP_SOURCE=snapshot (news_map/snapshot.py) reads a file, not Neo4j.
        if settings.MAP_SOURCE == "snapshot":
            raise HTTPException(status_code=503, detail=f"The news map reads its snapshot (MAP_SOURCE=snapshot): {exc}")

        raise HTTPException(
            status_code=503,
            detail=f"The news map reads the graph (MAP_SOURCE=graph), and Neo4j is not reachable: {exc}",
        )


def _send(tag: str, body: bytes, if_none_match: str | None, accept_encoding: str | None) -> Response:
    """The cached gzip as is when the client takes it, else decompressed; 304 when unchanged."""

    headers = {"ETag": tag, "Cache-Control": "no-cache", "Vary": "Accept-Encoding"}

    if if_none_match and tag in [part.strip() for part in if_none_match.split(",")]:
        return Response(status_code=304, headers=headers)

    if "gzip" in (accept_encoding or "").lower():
        return Response(
            content=body,
            media_type="application/json",
            headers={**headers, "Content-Encoding": "gzip"},
        )

    return Response(content=gzip.decompress(body), media_type="application/json", headers=headers)


@router.get("/articles")
def map_articles(
    day: str | None = Query(default=None, pattern=DAY.pattern),
    if_none_match: str | None = Header(default=None),
    accept_encoding: str | None = Header(default=None),
):
    """
    Every published article's place, as columns (one list per field, the
    same index across them), with the map's frame: the five group sectors
    and the 23 topic anchors. `day` (YYYY-MM-DD, Madrid's) keeps one day.
    """

    index = get_map_index()

    with graph_reachable():
        tag, body = index.payload("articles", lambda: index.articles_document(day), day or "")

    return _send(tag, body, if_none_match, accept_encoding)


@router.get("/entities")
def map_entities(
    limit: int = Query(default=500, ge=1, le=5000),
    if_none_match: str | None = Header(default=None),
    accept_encoding: str | None = Header(default=None),
):
    """The entities of more than one published article, most mentioned first, each where its articles are."""

    index = get_map_index()

    with graph_reachable():
        tag, body = index.payload("entities", lambda: index.entities_document(limit), str(limit))

    return _send(tag, body, if_none_match, accept_encoding)


@router.get("/articles/{article_id}/links")
def map_article_links(
    article_id: str = Path(pattern=r"^[0-9a-f]{16}$"),
    limit: int = Query(default=10, ge=1, le=30),
):
    """
    One article's topics, entities and related articles, each related one
    with what joins them and how much it counts (the weights of
    /graph/related, computed from the lake).
    """

    with graph_reachable():
        links = get_map_index().links(article_id, limit)

    if links is None:
        raise HTTPException(status_code=404, detail="No published article with this id.")

    return links


@router.get("/articles/{article_id}/text")
def map_article_text(article_id: str = Path(pattern=r"^[0-9a-f]{16}$")):
    """
    The story's own words, for the app to show it (2026-12-02): the text and
    list of sources of one of the site's own posts, as the site publishes
    them (site.json, kept by ./scripts/update_app.sh). 404 for any other
    story: another outlet's body never leaves the server, as the module
    says. Open like the rest of the map: the site shows these posts to anyone.
    """

    with graph_reachable():
        found = get_map_index().text(article_id)

    if found is None:
        raise HTTPException(status_code=404, detail="No text of ours for this story.")

    return found


@router.get("/images/{name}")
def map_image(name: str = Path(max_length=128)):
    """
    A story's photo, downloaded from its own site (scripts/wordpress_images.py,
    MAP_IMAGES_DIR): only a file the images manifest lists, by its name, so
    nothing else in the folder - nor outside it - can be asked for. Open,
    like the map: the photos are of posts the site shows anyone. A file's
    name is its attachment and size, so it never changes: cached a week.
    """

    with graph_reachable():
        path = get_map_index().image_path(name)

    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="No such photo.")

    # Named, not guessed: the backend image's Python has no type for .webp,
    # and FileResponse then sent the WebP copies as text/plain (2026-11-23).
    return FileResponse(path, media_type=IMAGE_TYPES.get(path.suffix.lower(), "application/octet-stream"),
                        headers={"Cache-Control": "public, max-age=604800, immutable"})


# What a photo's extension is served as; graph_source.IMAGE_FILE admits no other.
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
               ".gif": "image/gif", ".avif": "image/avif"}


def client_of(request: Request) -> str:
    """
    Who is searching, for the per-client limit. Every request reaches the
    backend from the frontend's server, so the address is the first in
    X-Forwarded-For: Caddy sets it from the connection (it ignores a
    client's own unless told to trust a proxy) and the map's proxy passes
    it on. Without it, as on localhost, the connection's own address.
    """

    forwarded = request.headers.get("x-forwarded-for", "")
    first = forwarded.split(",")[0].strip()

    return first or (request.client.host if request.client else "unknown")


@router.get("/offline")
def map_offline(
    if_none_match: str | None = Header(default=None),
    accept_encoding: str | None = Header(default=None),
):
    """
    What the search and For you read, as one document (news_map/offline.py),
    for a universe served as plain files to answer both in the browser
    (scripts/export_universe.py writes it as data/search.json). The same
    stories as /map/articles, with what each shares by number, never what a
    claim says or where an evidence page is.
    """

    index = get_map_index()

    with graph_reachable():
        tag, body = index.payload("offline", lambda: offline_document(index.search_context()))

    return _send(tag, body, if_none_match, accept_encoding)


@router.get("/search")
def map_search(
    request: Request,
    q: str = Query(default="", max_length=MAX_QUERY),
    semantic: bool = Query(default=True),
):
    """
    Articles and names for a query, each with why it matched: the name, a
    similar name, in the title, about a topic, or close in meaning.
    `semantic=false` is the type-ahead: names and words only, no
    embedding. `semantic` in the answer says whether meaning was used,
    skipped, or unavailable (inference/ down).
    """

    try:
        with graph_reachable():
            return get_map_search().search(q, client_of(request), semantic=semantic)
    except RateLimited as limited:
        raise HTTPException(
            status_code=429,
            detail="Too many searches from here; try again shortly.",
            headers={"Retry-After": str(int(limited.retry_after + 0.999))},
        )


# Per visitor: a ranking is a pass over every published story and one
# product with their vectors - cheap, but a public route all the same.
FOR_YOU_PER_MINUTE = 60

_for_you_limit = RateLimiter(FOR_YOU_PER_MINUTE)


class FollowedItem(BaseModel):
    kind: str = Field(max_length=16)
    key: str = Field(max_length=200)


class ForYouRequest(BaseModel):
    interests: list[FollowedItem] = Field(default_factory=list, max_length=200)
    saved: list[str] = Field(default_factory=list, max_length=1000)
    hidden: list[str] = Field(default_factory=list, max_length=1000)
    factors: dict[str, float] = Field(default_factory=dict, max_length=8)
    limit: int = Field(default=20, ge=1, le=50)


@router.post("/for-you")
def map_for_you(body: ForYouRequest, request: Request):
    """
    The published stories that fit a reader's interests, each with the
    parts of its score and why it is there (src/services/news_map/for_you.py).
    Stores nothing: what the reader follows comes with the request, from
    their account or, signed out, their browser.
    """

    try:
        _for_you_limit.check(client_of(request))
    except RateLimited as limited:
        raise HTTPException(status_code=429, detail="Too many requests from here; try again shortly.",
                            headers={"Retry-After": str(int(limited.retry_after + 0.999))})

    profile = ReaderProfile.of(
        [item.model_dump() for item in body.interests], body.saved, body.hidden, body.factors,
    )

    with graph_reachable():
        return rank(get_map_index().search_context(), profile, body.limit)
