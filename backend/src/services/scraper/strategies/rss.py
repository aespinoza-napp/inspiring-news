"""
RSS discovery strategy.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

import feedparser
from logging import getLogger

from src.models.core.source import NewsSource
from src.services.scraper.fetcher import Fetcher
from src.config.topic_url_patterns import (
    BETTING_DOMAINS,
    CRIME_SECTIONS,
    INDEX_SEGMENTS,
    LIVE_COVERAGE,
    LIVE_COVERAGE_PATTERNS,
    NOT_ARTICLE_SEGMENTS,
    NOT_ARTICLE_SLUG_STARTS,
    OFF_MISSION_SECTIONS,
    TOPIC_SECTION_PATTERNS_ES,
    TOPIC_URL_PATTERNS,
)
from src.config.editions import ALL_TOPIC_KEYWORDS_ES, ALL_TOPICS, edition_of_topic, groups_of
from src.config.topics import TOPICS
from .base import DiscoveryStrategy


# A date in the path is the most language-independent sign of an article:
# /2026/09/23/, /2026-09-23/, /20260923/.
DATED_PATH = re.compile(r"/(20\d{2})[/-]?(0[1-9]|1[0-2])[/-]?(0[1-9]|[12]\d|3[01])(/|$|-)")

# ABC stamps its slugs with the moment of publication, to the second:
# ".../calcula-hipoteca-20260525124640-nt.html".
SLUG_TIMESTAMP = re.compile(r"(?<!\d)(20\d{2})(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])([01]\d|2[0-3])[0-5]\d[0-5]\d(?!\d)")

# WHO dates its links day first: "/news/item/25-02-2026-who-director-...".
# Only for the age limit; on 2026-10-09 its dead feed's 21 items from 2024
# and 2025 read as undated, and so as new.
DAY_FIRST_PATH = re.compile(r"/(0[1-9]|[12]\d|3[01])-(0[1-9]|1[0-2])-(20\d{2})(-|/|$)")

# A topic keyword this short matches only a whole word (keyword_in).
SHORT_KEYWORD = 4

# A slug this many words long is a headline, not a section name.
MIN_SLUG_WORDS = 4

# The language TOPICS' keywords are written in. Matching them against a
# feed in another language filters at random - see _filters_by_topic.
KEYWORD_LANGUAGE = "en"

# A feed summary is often the whole lead in HTML; the candidate list and
# the AI selection need a sentence or two, not the article.
SUMMARY_CHARS = 400

# Section path segment -> the topics it files an article under, English
# and Spanish section names together. Read only to decide whether a link
# belongs to a topic that was *not* asked for (filed_under); whether a
# link looks like an article at all is still _is_article's call.
_SECTIONS = {
    topic: tuple(TOPIC_URL_PATTERNS.get(topic, ())) + tuple(TOPIC_SECTION_PATTERNS_ES.get(topic, ()))
    for topic in TOPICS
}


def off_mission(url: str, edition: str = "positive") -> bool:
    """
    Filed under a section this publication never covers
    (OFF_MISSION_SECTIONS), live coverage, or a betting site's page
    (BETTING_DOMAINS). In the Devastating edition the crime sections
    (CRIME_SECTIONS) are its subject, not off it.
    """

    parts = urlsplit(url.lower())
    path = parts.path

    sections = (
        tuple(section for section in OFF_MISSION_SECTIONS if section not in CRIME_SECTIONS)
        if edition == "devastating"
        else OFF_MISSION_SECTIONS
    )

    return (
        any(marker in path for marker in sections + LIVE_COVERAGE)
        or any(re.search(pattern, path) for pattern in LIVE_COVERAGE_PATTERNS)
        or betting_site(parts.hostname or "")
    )


def edition_of_topics(topics) -> str:
    """
    The edition a run's topic ids belong to: discovery is handed topic ids,
    not an edition, and the two editions' ids are distinct
    (src/config/editions.py).
    """

    return "devastating" if any(edition_of_topic(topic) == "devastating" for topic in topics or ()) else "positive"


def betting_site(host: str) -> bool:
    """Whether a host is one of BETTING_DOMAINS or under one (sportsbook.fanduel.com)."""

    host = host.lower().rstrip(".")

    return any(host == domain or host.endswith("." + domain) for domain in BETTING_DOMAINS)


def date_from_url(url: str) -> datetime | None:
    """
    The publication date a link carries in its own path - /2026/10/06/,
    /2026-10-06/, /20261006/, or ABC's slug stamp - as midnight UTC; None
    when it carries none. Only for judging an undated link's age: day
    precision is no publication time (the freshness report keeps to
    feed times).
    """

    path = urlsplit(url).path

    found = DATED_PATH.search(path) or SLUG_TIMESTAMP.search(path)

    try:
        if found:
            return datetime(int(found.group(1)), int(found.group(2)), int(found.group(3)), tzinfo=timezone.utc)

        found = DAY_FIRST_PATH.search(path)

        if found:
            return datetime(int(found.group(3)), int(found.group(2)), int(found.group(1)), tzinfo=timezone.utc)

    except ValueError:
        return None

    return None


def keyword_in(text: str, keyword: str, cased: bool = True) -> bool:
    """
    Whether `text` mentions a topic keyword. Long keywords anywhere, as
    before; short ones only as a whole word (or its plural); an acronym
    (WHO, NASA, AI) as a whole word in capitals, unless `cased` is off (a
    slug is all lower case). Until 2026-10-09 every keyword was a plain
    substring: "art" matched "start" and "heart", "who" every "who",
    "ai" "said" and "detained", "city" "electricity" - CNN's news sitemap
    put "Leading pro-Kremlin war blogger detained" in a Science round.
    """

    if keyword.isupper() and cased:
        return re.search(rf"(?<!\w){re.escape(keyword)}s?(?!\w)", text) is not None

    lowered, word = text.lower(), keyword.lower()

    if len(word) <= SHORT_KEYWORD:
        return re.search(rf"(?<!\w){re.escape(word)}s?(?!\w)", lowered) is not None

    return word in lowered


def _index_page(path: str) -> bool:
    """A category, tag, author or special-collection index (INDEX_SEGMENTS)."""

    return any(segment in path for segment in INDEX_SEGMENTS)


def _not_an_article(path: str) -> bool:
    """
    A podcast, gallery, branded, shopping or recipe page
    (NOT_ARTICLE_SEGMENTS, NOT_ARTICLE_SLUG_STARTS). The slug is the last
    segment or the one before it: RTVE puts an id last
    (".../receta-quiche-salmon.../17254090.shtml").
    """

    slugs = [segment for segment in path.split("/") if segment][-2:]

    return (
        any(segment in path for segment in NOT_ARTICLE_SEGMENTS)
        or any(slug.startswith(NOT_ARTICLE_SLUG_STARTS) for slug in slugs)
    )


# A last path segment that is only an article id: DW's ".../varios-
# petroleros-arden-en-ormuz/a-79803780", RTVE's ".../17174859.shtml".
ID_SEGMENT = re.compile(r"^[a-z]?-?\d{5,}(\.s?html?)?$")


def _headline_slug(path: str) -> bool:
    """
    A slug of MIN_SLUG_WORDS words or more - in the last segment, or in
    the one before it when the last is only an id (ID_SEGMENT): DW
    Español's every article was dropped as not one on 2026-10-30.
    """

    segments = [segment for segment in path.rstrip("/").split("/") if segment]

    if len(segments) >= 2 and ID_SEGMENT.match(segments[-1].lower()):
        segments = segments[:-1]

    slug = re.sub(r"\.html?$", "", segments[-1]) if segments else ""

    return len([word for word in re.split(r"[-_]", slug) if word]) >= MIN_SLUG_WORDS


def filed_under(url: str) -> set[str]:
    """
    The topics a link's own path files it under - "/ciencia/" is
    research, "/medio-ambiente/" climate - or an empty set when its path
    names no section (a dated slug, /digest/...). The path only, so a
    host name cannot match.
    """

    path = urlsplit(url.lower()).path

    return {
        topic
        for topic, sections in _SECTIONS.items()
        if any(section in path for section in sections)
    }


@dataclass(frozen=True)
class DiscoveredLink:
    """One feed item: its link, and what the feed says about it."""

    url: str

    # When the feed says it was published; None when it does not say.
    published: datetime | None = None

    title: str | None = None

    # The feed's own summary, as plain text and cut to SUMMARY_CHARS.
    summary: str | None = None

    # The picture the feed gives the item, as a link (entry_image): what
    # /discover shows beside the title. Never fetched here.
    image: str | None = None


class RSSDiscoveryStrategy(DiscoveryStrategy):
    """Discover article URLs from an RSS feed."""

    ARTICLE_PATTERNS = (
        "/article/",
        "/articles/",
        "/story/",
        "/stories/",
        "/world/",
        "/technology/",
        "/tech/",
        "/science/",
        "/health/",
        "/environment/",
        "/climate/",
        "/culture/",
        "/travel/",
        "/food/",
        "/sport/",
        "/sports/",
        "/features/",
        "/feature/",
        "/latest/",
    )

    _ALL_TOPIC_URL_PATTERNS = {
        pattern
        for patterns in TOPIC_URL_PATTERNS.values()
        for pattern in patterns
    }

    def __init__(self, fetcher: Fetcher | None = None):

        # The feed is fetched here, not by feedparser: feedparser's own
        # HTTP has no timeout (a dead feed held discovery for 20s+ in the
        # live check) and bypasses the URL guard.
        self.fetcher = fetcher or Fetcher()

    def discover(
        self,
        source: NewsSource,
        topics: list[str] = None,
    ) -> list[str]:

        return [url for url, _ in self.discover_entries(source, topics)]

    def discover_entries(
        self,
        source: NewsSource,
        topics: list[str] = None,
    ) -> list[tuple[str, datetime | None]]:
        """
        Each article URL with the time the feed says it was published -
        the most precise publication time there is: an article page
        often states only its date, a feed item its minute and timezone.
        It is what the freshness report measures reception against
        (src/services/freshness.py).
        """

        return [(item.url, item.published) for item in self.discover_items(source, topics)]

    def discover_items(
        self,
        source: NewsSource,
        topics: list[str] = None,
    ) -> list[DiscoveredLink]:
        """
        Every article link the feed carries for the topics asked for,
        with its time, title and summary - what a person or the AI
        selection reads to choose among candidates before any page is
        fetched (src/services/ingestion_service.py).

        Dropped here, before anything is fetched: links that do not look
        like articles, links in an off-mission section (sport, celebrity,
        horoscopes - OFF_MISSION_SECTIONS), and, when topics were asked
        for, links whose own path files them under a topic that was not
        (an El País "/ciencia/" link when only Environment was picked)
        unless the item mentions one that was.
        A link whose path names no section is left to the keyword
        filter: on an English feed, always; on a Spanish one, only when
        the run was narrowed to some topics (TOPIC_KEYWORDS_ES) - asked
        for everything, a Spanish feed keeps every article. Topic was then
        the admission filter's call; since 2026-12-10, when its topic gate
        was removed, it is the person's or the AI's on /discover.
        """

        entries = self._entries(source)

        if not entries:
            return []

        items: dict[str, DiscoveredLink] = {}

        normalized_topics = {
            topic.lower().strip()
            for topic in (topics or [])
        }

        keywords = self._keywords_for(normalized_topics)
        url_patterns = self._url_patterns_for(normalized_topics)
        edition = edition_of_topics(normalized_topics)
        by_topic = self._filters_by_topic(source) and not covers_only(source, normalized_topics)

        spanish = (
            _spanish_keywords_for(normalized_topics)
            if _language(source) == "es" and _narrowed(normalized_topics)
            else set()
        )

        for entry in entries:

            link = getattr(entry, "link", None)

            if not link:
                continue

            if not self._is_article(link) or off_mission(link, edition):
                continue

            filed = filed_under(link)
            in_section = bool(filed & normalized_topics)

            mentions_en = by_topic and self._matches_keywords(entry, keywords)
            mentions_es = bool(spanish) and _mentions(entry, spanish)

            # Filed under a topic not asked for, and saying nothing about
            # one that was. A section is a coarse label: elDiario files
            # wind-power records under /economia/, and those stay.
            if normalized_topics and filed and not in_section and not (mentions_en or mentions_es):
                continue

            matches_url = any(
                pattern in link.lower()
                for pattern in url_patterns
            )

            if by_topic and not matches_url and not mentions_en:
                continue

            if spanish and not in_section and not mentions_es:
                continue

            if link not in items:
                items[link] = DiscoveredLink(
                    url=link,
                    published=_entry_time(entry),
                    title=_plain(getattr(entry, "title", None)),
                    summary=_plain(getattr(entry, "summary", None), SUMMARY_CHARS),
                    image=entry_image(entry, link),
                )

        return list(items.values())

    def applies(self, source: NewsSource) -> bool:
        """Whether this step has anything to read for `source`; the feed step always tries."""

        return True

    def _entries(self, source: NewsSource) -> list:
        """
        The feed's items as feedparser gives them - `link`, `title`,
        `summary`, `tags`, `published_parsed` - and [] without a feed.
        The steps that read a news sitemap or a JSON listing give theirs
        the same shape and share every filter below.
        """

        if not source.rss_url:
            return []

        entries = feedparser.parse(self.fetcher.get(str(source.rss_url)).html).entries

        if not source.extra_feeds:
            return entries

        return _interleaved([entries, *(self._extra(source, str(feed)) for feed in source.extra_feeds)])

    def _extra(self, source: NewsSource, feed: str) -> list:
        """
        One of `extra_feeds`' items. A failure is logged and reads as
        empty: the source's own feed has already answered, and one
        section's feed being down should not cost the rest.
        """

        try:
            return feedparser.parse(self.fetcher.get(feed).html).entries
        except Exception as exc:
            _logger.warning("Extra feed %s of %s failed: %s", feed, source.id, exc)
            return []

    @staticmethod
    def _filters_by_topic(source: NewsSource) -> bool:
        """
        Whether the keyword pre-filter can say anything about this
        source. Every TOPICS keyword is English, so against a Spanish feed
        it matched almost nothing and dropped articles at random (El País:
        149 entries, 5 kept). For those sources discovery keeps every
        article-shaped link and leaves topic to the selection that follows
        (/discover: the ranking, then a person or the AI). Admission's topic
        gate did it until 2026-12-10.
        """

        return _language(source) == KEYWORD_LANGUAGE

    def _keywords_for(self, topics: set[str]) -> set[str]:
        """
        Expands topic ids (e.g. "space") into their configured keyword
        vocabulary (e.g. "nasa", "mars", ...). Matching the bare topic id
        against article text is unreliable - the id itself rarely appears
        verbatim in a title or summary.
        """

        return {
            keyword
            for topic in topics
            if topic in ALL_TOPICS
            for keyword in ALL_TOPICS[topic].keywords
        }

    def _url_patterns_for(self, topics: set[str]) -> set[str]:

        return {
            pattern
            for topic in topics
            for pattern in TOPIC_URL_PATTERNS.get(topic, ())
        }

    def _matches_keywords(
        self,
        entry,
        keywords: set[str],
    ) -> bool:
        """
        Returns True if the RSS entry's title/summary/categories mention
        one of the requested topics' keywords.
        """

        if not keywords:
            return False

        title = getattr(entry, "title", "")
        summary = getattr(entry, "summary", "")

        categories = " ".join(
            tag.get("term", "")
            for tag in getattr(entry, "tags", [])
        )

        searchable = f"{title} {summary} {categories}"

        return any(keyword_in(searchable, keyword) for keyword in keywords)

    def _is_article(
        self,
        url: str,
    ) -> bool:
        """
        A link "looks like" an article if its path matches one of the
        generic article patterns, or one of the topic-specific URL
        patterns from any configured topic (a "/space/" or "/medicine/"
        segment is essentially always an article, not a homepage/about
        page - regardless of which topic the caller currently asked for).

        Video pages are rejected outright, even if their path also
        contains an article-shaped segment. Some sources (e.g. CNN)
        nest video URLs under the same category segments as real
        articles (.../videos/world/...), so an unqualified substring
        match on "/world/" would let a video page through - and video
        pages extract as player/caption UI chrome, not article prose,
        which produced nonsense "claims" downstream (verified live:
        ClaimExtractor scored a caption fragment like "3:05 �
        Source:" at 0.90 confidence).
        """

        url = url.lower()

        if "/video/" in url or "/videos/" in url:
            return False

        path = urlsplit(url).path

        if _index_page(path) or _not_an_article(path):
            return False

        # The English section names above missed nearly every Spanish
        # article (El Mundo 26 of 26, La Vanguardia 130 of 132) and every
        # NASA one. A date in the path or a headline-length slug says
        # "article" in any language; a homepage or a section index has
        # neither.
        return (
            any(pattern in url for pattern in self.ARTICLE_PATTERNS)
            or any(pattern in url for pattern in self._ALL_TOPIC_URL_PATTERNS)
            or bool(DATED_PATH.search(path))
            or _headline_slug(path)
        )


def _entry_time(entry) -> datetime | None:
    """
    feedparser normalises pubDate (or, failing it, the updated date) to
    a UTC struct_time; None when the item has neither, or an unreadable
    one. Never "now": a missing time must stay missing.
    """

    for name in ("published_parsed", "updated_parsed"):

        value = getattr(entry, name, None)

        if value:
            try:
                return datetime(*value[:6], tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue

    return None


_TAGS = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"\s+")

# The first <img> of a summary or a content block, and a size attribute
# of 1 (a tracking pixel, which feedburner-era feeds still append).
_IMG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_SRC = re.compile(r"""\bsrc\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
_PIXEL = re.compile(r"""\b(?:width|height)\s*=\s*["']?1["'\s/>]""", re.IGNORECASE)

# What a media:content with neither a medium nor a type is taken for an
# image by: its link's ending.
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif")

# A link longer than this is not kept: it is a data URI or worse.
MAX_IMAGE_LINK = 2000


def entry_image(entry, link: str | None = None) -> str | None:
    """
    The picture a feed item gives its article, as an absolute http(s)
    link, or None. Added 2026-11-24, so a person choosing on /discover
    sees the story's photo and the round keeps where it was
    (docs/decisions/selection.md, "The person against the AI").

    Read where feeds put it, in this order: media:content marked as an
    image (or, with no medium or type, ending like one), media:thumbnail,
    an image enclosure, an image of its own (`image`, a string from a
    sitemap's <image:loc> or a dict from feedparser), else the first <img>
    of its summary or content that is not a 1-pixel tracker. A relative
    link is read against the article's. Only the link: nothing is fetched.
    """

    found: list[str] = []

    for media in _items(entry, "media_content"):
        kind = str(media.get("medium") or media.get("type") or "").lower()
        url = media.get("url")
        if kind.startswith("image") or (not kind and _looks_like_image(url)):
            found.append(url)

    found += [media.get("url") for media in _items(entry, "media_thumbnail")]

    enclosures = [
        *_items(entry, "enclosures"),
        *(item for item in _items(entry, "links") if item.get("rel") == "enclosure"),
    ]

    for enclosure in enclosures:
        if str(enclosure.get("type") or "").lower().startswith("image/"):
            found.append(enclosure.get("href") or enclosure.get("url"))

    own = getattr(entry, "image", None)
    found.append(own.get("href") or own.get("url") if isinstance(own, dict) else own)

    blocks = [getattr(entry, "summary", None), *(item.get("value") for item in _items(entry, "content"))]

    for block in blocks:
        for tag in _IMG.findall(str(block or "")):
            source = _SRC.search(tag)
            if source and not _PIXEL.search(tag):
                found.append(html.unescape(source.group(1)))

    for url in found:
        image = _web_link(url, link)
        if image:
            return image

    return None


def _items(entry, name: str) -> list[dict]:
    """A list-of-dicts feed field, [] when absent or of another shape."""

    value = getattr(entry, name, None)

    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _looks_like_image(url) -> bool:

    return isinstance(url, str) and urlsplit(url).path.lower().endswith(IMAGE_SUFFIXES)


def _web_link(url, base: str | None) -> str | None:
    """`url` made absolute against `base`, when that is an http(s) link of sane length."""

    if not isinstance(url, str) or not url.strip() or len(url) > MAX_IMAGE_LINK:
        return None

    absolute = urljoin(base or "", url.strip())
    parts = urlsplit(absolute)

    return absolute if parts.scheme in ("http", "https") and parts.netloc else None


def _plain(value, limit: int | None = None) -> str | None:
    """A feed field as one line of plain text: tags and entities gone, cut to `limit`."""

    if not value:
        return None

    text = _SPACES.sub(" ", html.unescape(_TAGS.sub(" ", str(value)))).strip()

    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"

    return text or None


# Path segments that name an article page whatever its section.
ARTICLE_SEGMENTS = ("/article/", "/articles/", "/story/", "/stories/")


def article_shaped(url: str) -> bool:
    """
    A link that looks like an article by its own shape - a date in the
    path, a headline-length slug, an /article/ segment - not by the
    section it sits in. What a section page's links are judged by: every
    link on /culture/ contains "/culture/", so _is_article's section
    patterns say nothing there, and on 2026-10-05 BBC's section pages
    gave /culture/music and /sustainability/strategy as Environment
    candidates.
    """

    lowered = url.lower()

    if "/video/" in lowered or "/videos/" in lowered:
        return False

    path = urlsplit(lowered).path

    if _index_page(path) or _not_an_article(path):
        return False

    return (
        any(segment in path for segment in ARTICLE_SEGMENTS)
        or bool(DATED_PATH.search(path))
        or _headline_slug(path)
    )


def _language(source: NewsSource) -> str:

    return (source.language or KEYWORD_LANGUAGE).lower()[:2]


def _narrowed(topics: set[str]) -> bool:
    """Asked for some topics, not all of them: a topic-scoped run (/discover, POST /ingest with groups)."""

    return bool(topics) and not set(TOPICS) <= topics


def covers_only(source: NewsSource, topics: set[str]) -> bool:
    """
    Whether everything `source` publishes is on `topics`: a run narrowed
    to some topics that include every topic of every group the source
    names. Its items need no keyword to show they belong - WHO names only
    Health, and on 2026-10-09 the English keywords dropped its "New global
    roadmap launched to tackle hypertension in pregnancy" from a Health
    round. Asked for everything, nothing changes: the keywords still run.
    """

    # The edition's groups and theirs: Human Rights Watch names only
    # Devastating ones, and its items need no keyword to belong either.
    edition = edition_of_topics(topics)
    groups = source.groups_in(edition)

    if not groups or not _narrowed(topics):
        return False

    return all(set(groups_of(edition)[group]) <= topics for group in groups)


def _spanish_keywords_for(topics: set[str]) -> set[str]:

    return {keyword for topic in topics for keyword in ALL_TOPIC_KEYWORDS_ES.get(topic, ())}


_NOT_WORD = re.compile(r"[^\w]+")


def _folded(text: str) -> str:
    """Lower case, no accents, words separated by single spaces and padded: " el delta recupera aves "."""

    decomposed = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))

    return " " + _NOT_WORD.sub(" ", plain).strip() + " "


def slug_mentions(url: str, keywords: set[str]) -> bool:
    """`_mentions` for a link alone: the words of its path, for a step that has no title."""

    text = _folded(urlsplit(url).path.replace("-", " ").replace("_", " "))

    return any(f" {keyword}" in text for keyword in keywords)


def _mentions(entry, keywords: set[str]) -> bool:
    """
    Whether a feed item's title or categories contain a word starting
    with one of `keywords` - "energ" finds "energía" and "energético"; a
    keyword ending in a space ("arte ") is a whole word, so "parte" is
    not "arte". Not the summary: see TOPIC_KEYWORDS_ES.
    """

    categories = " ".join(tag.get("term", "") for tag in getattr(entry, "tags", []))
    text = _folded(f"{getattr(entry, 'title', '')} {categories}")

    return any(f" {keyword}" in text for keyword in keywords)


_logger = getLogger(__name__)


def _interleaved(feeds: list[list]) -> list:
    """
    Every feed's items, taking one from each in turn: the steps after this
    keep the first so many, and BBC's news feed (about 40 items) would
    otherwise leave none of BBC Future's.
    """

    merged = []

    for position in range(max((len(feed) for feed in feeds), default=0)):
        merged.extend(feed[position] for feed in feeds if position < len(feed))

    return merged

