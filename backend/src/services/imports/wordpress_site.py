"""
The posts a WordPress site publishes now, read from its REST API into the
same Post an export gives (services/imports/wordpress.py). Used by
scripts/update_app.py, so that nobody exports a file after each publication.

Published posts are public, so it works without credentials. With
WORDPRESS_USER and WORDPRESS_APP_PASSWORD (an application password, never
the login's own) it signs in, for a site that closes its API to visitors.
Only what the site shows anyone is kept either way: published, and not
behind a password of its own.

Two things it refuses to do:

- **Send the credentials anywhere else.** Only https, and no redirect is
  followed: urllib would send the Authorization header on to wherever the
  site pointed.
- **Give part of the list.** What is missing from it is taken out of the
  app (site_sync.py), so a page that failed would take out every post on
  it. The posts read must be as many as WordPress says there are.

Standard library only, like the export's reader.
"""

from __future__ import annotations

import base64
import html
import json
import re
import unicodedata
import urllib.error
import urllib.request
from typing import Callable
from urllib.parse import urlencode, urlsplit

from src.services.imports.wordpress import (
    _WP_IMAGE, Export, _date, _host, _int, build_post, clean_url, html_to_text, in_order, read_markup,
)

PAGE = 100
TIMEOUT = 60.0
# Three pages of 100 posts were 2.6, 3.8 and 0.3 MB on 2026-12-01.
MAX_BYTES = 64 * 1024 * 1024

# A generic name: nothing about who runs it.
USER_AGENT = "Mozilla/5.0 (compatible; wordpress-posts/1.0)"

# `_links` too: WordPress embeds nothing without it.
POST_FIELDS = (
    "id,date_gmt,modified_gmt,link,status,title,content,featured_media,yoast_head_json.author,_links,_embedded"
)
MEDIA_FIELDS = "id,source_url,alt_text,caption,media_details"

# (path, query) -> (the answer's JSON, its headers with lower-case names)
Get = Callable[[str, dict], "tuple[object, dict[str, str]]"]


class SiteUnreadable(RuntimeError):
    """The site did not give its whole list of published posts."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


def site_reader(base_url: str, user: str | None = None, password: str | None = None, timeout: float = TIMEOUT) -> Get:
    """What reads `base_url`'s API, signed in when both credentials are given."""

    base = base_url.strip().rstrip("/")
    parts = urlsplit(base)

    if parts.scheme != "https" or not parts.hostname or parts.username or parts.query or parts.fragment:
        raise SiteUnreadable("The site's address must be https://, with no user, query or fragment in it.")

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    if user and password:
        token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {token}"

    opener = urllib.request.build_opener(_NoRedirect())

    def get(path: str, query: dict) -> tuple[object, dict[str, str]]:

        request = urllib.request.Request(f"{base}/wp-json/wp/v2/{path}?{urlencode(query)}", headers=headers)

        try:
            with opener.open(request, timeout=timeout) as answer:
                body = answer.read(MAX_BYTES + 1)
                found = {name.lower(): value for name, value in answer.headers.items()}
        except urllib.error.HTTPError as error:
            # Never the request, which carries the credentials.
            if error.code in (301, 302, 303, 307, 308):
                target = _host(error.headers.get("Location") or "") or "another address"
                raise SiteUnreadable(f"{parts.hostname} redirects to {target}: set WORDPRESS_URL to the address it ends at.") from None
            if error.code in (401, 403):
                why = "refused WORDPRESS_USER and WORDPRESS_APP_PASSWORD" if "Authorization" in headers else \
                    "asks for credentials: set WORDPRESS_USER and WORDPRESS_APP_PASSWORD"
                raise SiteUnreadable(f"{parts.hostname} {why} ({error.code}).") from None
            raise SiteUnreadable(f"{parts.hostname} answered {error.code} for {path}.") from None
        except (urllib.error.URLError, OSError) as error:
            raise SiteUnreadable(f"{parts.hostname} could not be reached: {getattr(error, 'reason', error)}") from None

        if len(body) > MAX_BYTES:
            raise SiteUnreadable(f"{parts.hostname} answered more than {MAX_BYTES // (1024 * 1024)} MB for {path}.")

        try:
            return json.loads(body), found
        except ValueError:
            raise SiteUnreadable(f"{parts.hostname} did not answer JSON for {path}: is its REST API on?") from None

    return get


def read_site(base_url: str, get: Get) -> Export:
    """
    Every post the site publishes, oldest first. `items` is how many it
    says there are; a post with no text (a video alone) is in that count
    and not in `posts`. Raises SiteUnreadable for anything but all of them.
    """

    own_host = _host(base_url)
    rows: dict[int, dict] = {}
    page, pages, total = 1, 1, None

    while page <= pages:

        # By id, oldest first: a post published meanwhile lands on the last
        # page instead of moving every other one along.
        answer, headers = get("posts", {
            "per_page": PAGE, "page": page, "orderby": "id", "order": "asc", "status": "publish",
            "_embed": "wp:featuredmedia,wp:term", "_fields": POST_FIELDS,
        })

        said, said_pages = _int(headers.get("x-wp-total")), _int(headers.get("x-wp-totalpages"))

        if not isinstance(answer, list) or said is None or said_pages is None:
            raise SiteUnreadable("The site did not answer a list of posts with its total.")

        if total is not None and said != total:
            raise SiteUnreadable("The site's posts changed while they were read: run it again.")

        total, pages = said, said_pages
        rows.update({row["id"]: row for row in answer if isinstance(row, dict) and isinstance(row.get("id"), int)})
        page += 1

    if not total or len(rows) != total:
        raise SiteUnreadable(f"The site gave {len(rows)} of its {total or 0} published posts, so nothing was changed.")

    public = [row for row in rows.values() if row.get("status") == "publish" and not (row.get("content") or {}).get("protected")]
    markups = {row["id"]: read_markup((row.get("content") or {}).get("rendered")) for row in public}

    attachments = {
        image["attachment_id"]: image
        for row in public
        for image in [_media(_featured(row))]
        if image
    }
    attachments.update(_inline(markups.values(), attachments, get))

    posts = []

    for row in public:

        terms = [term for group in _embedded(row, "wp:term") if isinstance(group, list) for term in group if isinstance(term, dict)]

        post = build_post(
            markups[row["id"]],
            own_host,
            featured=attachments.get(row.get("featured_media")),
            attachments=attachments,
            wp_id=row["id"],
            url=str(row.get("link") or "").strip(),
            title=" ".join(html_to_text((row.get("title") or {}).get("rendered"))[0].split()),
            status="publish",
            published_at=_date(row.get("date_gmt")),
            modified_at=_date(row.get("modified_gmt")),
            # What the page itself shows: reading the authors needs an account.
            author=(row.get("yoast_head_json") or {}).get("author") or None,
            categories=_names(terms, "category"),
            tags=_names(terms, "post_tag"),
        )

        if post is None:
            continue

        if _host(post.url) != own_host:
            raise SiteUnreadable(f"Post {post.wp_id} is at {_host(post.url) or 'no address'}, not on the site.")

        posts.append(post)

    in_order(posts)

    return Export(site=own_host, base_url=base_url.rstrip("/"), language=None, items=total, posts=posts)


def _embedded(row: dict, name: str) -> list:

    found = (row.get("_embedded") or {}).get(name)

    return found if isinstance(found, list) else []


def _featured(row: dict) -> dict:

    return next((media for media in _embedded(row, "wp:featuredmedia") if isinstance(media, dict)), {})


def _names(terms: list[dict], taxonomy: str) -> list[str]:

    return [html.unescape(term["name"]).strip() for term in terms if term.get("taxonomy") == taxonomy and term.get("name")]


def _media(media: dict) -> dict | None:
    """One of the API's media as the export's reader gives an attachment (wordpress._attachment_image)."""

    url = clean_url(media.get("source_url"))

    if url is None or not isinstance(media.get("id"), int):
        return None

    details = media.get("media_details") if isinstance(media.get("media_details"), dict) else {}
    sizes = details.get("sizes") if isinstance(details.get("sizes"), dict) else {}
    caption = media.get("caption")

    return {
        "url": url,
        "alt": (media.get("alt_text") or "").strip() or None,
        "caption": html_to_text(caption.get("rendered"))[0] or None if isinstance(caption, dict) else None,
        "width": _int(details.get("width")),
        "height": _int(details.get("height")),
        "attachment_id": media["id"],
        "sizes": {
            name: {"url": clean_url(size["source_url"]), "width": _int(size.get("width")), "height": _int(size.get("height"))}
            for name, size in sizes.items()
            # "full" is the original, which is `url`.
            if name != "full" and isinstance(size, dict) and clean_url(size.get("source_url"))
        },
    }


def _inline(markups, known: dict[int, dict], get: Get) -> dict[int, dict]:
    """The attachments the posts' texts show ("wp-image-5814"), for their sizes."""

    wanted = sorted({
        int(match.group(1))
        for markup in markups for tag in markup.images
        for match in [_WP_IMAGE.search(tag["class"])]
        if match and int(match.group(1)) not in known
    })

    found: dict[int, dict] = {}

    for start in range(0, len(wanted), PAGE):

        ids = wanted[start:start + PAGE]
        answer, _ = get("media", {"include": ",".join(map(str, ids)), "per_page": len(ids), "_fields": MEDIA_FIELDS})

        # One since deleted is left out: the photo keeps its own address.
        for media in answer if isinstance(answer, list) else []:
            image = _media(media) if isinstance(media, dict) else None
            if image:
                found[image["attachment_id"]] = image

    return found


# ----------------------------------------------------------------------
# Whether a post says something else
# ----------------------------------------------------------------------

_ALIKE = str.maketrans({
    "“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "″": '"',
    "‘": "'", "’": "'", "‚": "'", "′": "'",
    "–": "-", "—": "-", "×": "x",
})

_ADDRESS_LINE = re.compile(r"^\s*https?://\S+\s*$", re.MULTILINE)


def plain(text: str | None) -> str:
    """
    The words, however WordPress dresses them. Its API gives a post as the
    site shows it, with the quotes and dashes curled, and a video's address
    on a line of its own turned into a player; an export gives it as typed.
    On 2026-12-01 the text of 140 of 187 posts differed between the two: 136
    in that punctuation alone and 4 in those addresses, none reworded. (35
    titles had been, and WordPress called 185 of the posts modified, so its
    date says nothing.)
    """

    folded = unicodedata.normalize("NFKC", _ADDRESS_LINE.sub(" ", text or "")).translate(_ALIKE)

    return re.sub(r"-+", "-", " ".join(folded.split()))
