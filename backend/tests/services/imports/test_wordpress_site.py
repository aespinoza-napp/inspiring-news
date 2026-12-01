"""A site's published posts read from its REST API (services/imports/wordpress_site.py). No network."""

import base64
import io
import urllib.error
from email.message import Message

import pytest

from src.services.imports import wordpress_site
from src.services.imports.wordpress import parse
from src.services.imports.wordpress_site import SiteUnreadable, plain, read_site, site_reader

from tests.services.imports.test_wordpress import BODY, export, item

SITE = "https://inspiringnews.ai"
UPLOADS = f"{SITE}/wp-content/uploads/2026/12"


def row(wp_id, title="Una historia", content="<p>Un texto.</p>", link=None, **extra):

    return {
        "id": wp_id, "date_gmt": "2026-12-01T14:54:54", "modified_gmt": "2026-12-01T15:07:47", "status": "publish",
        "link": link or f"{SITE}/sociedad/historia-{wp_id}/", "title": {"rendered": title},
        "content": {"rendered": content, "protected": False}, "featured_media": 0, **extra,
    }


def site(rows, media=(), page=2, total=None, totals=None):
    """The API over these rows, `page` at a time, and what was asked of it."""

    asked = []

    def get(path, query):
        asked.append((path, query))
        if path == "media":
            wanted = {int(i) for i in query["include"].split(",")}
            return [m for m in media if m["id"] in wanted], {}
        start = (query["page"] - 1) * page
        said = totals[query["page"] - 1] if totals else (len(rows) if total is None else total)
        return rows[start:start + page], {"x-wp-total": str(said), "x-wp-totalpages": str(-(-len(rows) // page))}

    get.asked = asked

    return get


def test_every_page_is_read_and_the_posts_come_oldest_first():

    rows = [row(i, date_gmt=f"2026-11-0{6 - i}T10:00:00") for i in range(1, 6)]
    get = site(rows)

    found = read_site(SITE, get)

    assert [post.wp_id for post in found.posts] == [5, 4, 3, 2, 1] and found.items == 5
    assert [query["page"] for _, query in get.asked] == [1, 2, 3]
    assert found.posts[0].published_at == "2026-11-01T10:00:00+00:00"
    # By id, so that a post published meanwhile moves no other to another page.
    assert all(query["orderby"] == "id" and query["order"] == "asc" for _, query in get.asked)


@pytest.mark.parametrize("get", [
    site([row(1), row(2)], total=3),
    site([row(1), row(1)]),
    site([row(1), row(2), row(3)], totals=[3, 4]),
    site([], total=0),
    lambda path, query: ([row(1)], {}),
    lambda path, query: ({"code": "rest_disabled"}, {"x-wp-total": "1", "x-wp-totalpages": "1"}),
])
def test_part_of_the_list_is_refused(get):

    # What is not in the list is taken out of the app.
    with pytest.raises(SiteUnreadable):
        read_site(SITE, get)


def test_only_what_the_site_shows_anyone_is_kept():

    rows = [
        row(1), row(2, status="private"), row(3, content="", link=f"{SITE}/video/"),
        {**row(4), "content": {"rendered": "<p>Secreto.</p>", "protected": True}},
    ]

    found = read_site(SITE, site(rows))

    assert [post.wp_id for post in found.posts] == [1] and found.items == 4


def test_a_post_at_another_site_is_refused():

    with pytest.raises(SiteUnreadable, match="not on the site"):
        read_site(SITE, site([row(1, link="https://elsewhere.org/a/")]))


def test_its_title_labels_author_and_photos():

    sizes = {
        "thumbnail": {"source_url": f"{UPLOADS}/a-150x150.webp", "width": 150, "height": 150},
        "full": {"source_url": f"{UPLOADS}/a.webp", "width": 1600, "height": 900},
    }
    featured = {"id": 8514, "source_url": f"{UPLOADS}/a.webp", "alt_text": " Un parque ",
                "media_details": {"width": 1600, "height": 900, "sizes": sizes}}
    inline = {"id": 5814, "source_url": f"{UPLOADS}/b.png", "alt_text": "", "caption": {"rendered": "<p>Foto</p>"},
              "media_details": {"sizes": {"medium_large": {"source_url": f"{UPLOADS}/b-768x400.png", "width": 768, "height": 400}}}}
    terms = [[{"taxonomy": "category", "name": "MEDIO AMBIENTE"}],
             [{"taxonomy": "post_tag", "name": "Sol &amp; mar"}, {"taxonomy": "post_tag", "name": "Parques"}]]

    get = site([row(
        8505, title="Más allá de &#8216;Berghain&#8217;: <em>parques</em>",
        content=f'<p>Un texto.</p><figure><img src="{UPLOADS}/b.png" class="wp-image-5814"/></figure>',
        featured_media=8514, yoast_head_json={"author": "Olga"},
        _embedded={"wp:featuredmedia": [featured], "wp:term": terms},
    )], media=[inline])

    (post,) = read_site(SITE, get).posts

    assert post.title == "Más allá de ‘Berghain’: parques" and post.author == "Olga"
    assert post.categories == ["MEDIO AMBIENTE"] and post.tags == ["Sol & mar", "Parques"]
    assert [(image["attachment_id"], image["featured"], sorted(image["sizes"])) for image in post.images] == [
        (8514, True, ["thumbnail"]), (5814, False, ["medium_large"]),
    ]
    assert post.images[0]["alt"] == "Un parque" and post.image_url == f"{UPLOADS}/a.webp"
    # Only the photo in the text is asked for: the featured one came with its post.
    assert [query["include"] for path, query in get.asked if path == "media"] == ["5814"]


def test_media_the_site_would_not_show_us_do_not_stop_it():

    rows = [row(1, featured_media=9, _embedded={"wp:featuredmedia": [{"code": "rest_forbidden", "data": {"status": 401}}]})]

    assert read_site(SITE, site(rows)).posts[0].images == []


def test_a_post_is_the_same_from_the_site_as_from_an_export():

    (exported,) = parse(export(item(7332, "La línea de ayuda", BODY))).posts
    (read,) = read_site(SITE, site([row(7332, title="La línea de ayuda", content=BODY)])).posts

    assert (read.text, read.sources, read.source_list, read.content_hash) == \
        (exported.text, exported.sources, exported.source_list, exported.content_hash)


def test_how_wordpress_dresses_a_text_is_not_a_change_and_a_word_is():

    typed = '"La vida" - dijo... \'hoy\'\n\nhttps://www.youtube.com/watch?v=abc\n\nFin.'
    shown = "«La vida» – dijo… ‘hoy’\n\nFin."

    assert plain(typed) == plain(shown)
    assert plain(typed) != plain(shown.replace("hoy", "ayer"))
    # An address inside a sentence is part of it.
    assert plain("Lee https://x.org/a ya") != plain("Lee ya")
    assert plain(None) == ""


# --- the connection ------------------------------------------------------


class Answer(io.BytesIO):

    def __init__(self, body: bytes, headers=()):
        super().__init__(body)
        self.headers = Message()
        for name, value in headers:
            self.headers[name] = value


def opener(monkeypatch, answer):
    """What would be sent, and the handlers it would be sent through."""

    sent = {}

    def build(*handlers):
        sent["handlers"] = handlers

        class Opener:
            def open(self, request, timeout):
                sent["request"] = request
                if isinstance(answer, Exception):
                    raise answer
                return answer

        return Opener()

    monkeypatch.setattr(wordpress_site.urllib.request, "build_opener", build)

    return sent


def test_the_credentials_go_in_the_header_only_when_both_are_set(monkeypatch):

    sent = opener(monkeypatch, Answer(b"[]", [("X-WP-Total", "0")]))

    _, headers = site_reader(SITE + "/", "editor", "abcd efgh")("posts", {"page": 1})

    request = sent["request"]
    assert request.full_url == f"{SITE}/wp-json/wp/v2/posts?page=1"
    assert request.get_header("Authorization") == "Basic " + base64.b64encode(b"editor:abcd efgh").decode()
    assert headers["x-wp-total"] == "0"

    sent = opener(monkeypatch, Answer(b"[]"))
    site_reader(SITE, "editor", None)("posts", {})
    assert sent["request"].get_header("Authorization") is None


@pytest.mark.parametrize("address", [
    "http://inspiringnews.ai", "inspiringnews.ai", "https://", "ftp://inspiringnews.ai", "https://me:pass@inspiringnews.ai",
])
def test_only_https_and_no_credentials_in_the_address(address):

    with pytest.raises(SiteUnreadable, match="https") as refused:
        site_reader(address, "editor", "secret")

    assert "pass" not in str(refused.value) and "secret" not in str(refused.value)


def error(code, headers=()):

    made = Message()
    for name, value in headers:
        made[name] = value

    return urllib.error.HTTPError(f"{SITE}/wp-json", code, "no", made, io.BytesIO(b"secret page"))


def test_a_redirect_is_never_followed_and_is_named(monkeypatch):

    sent = opener(monkeypatch, error(301, [("Location", "https://www.elsewhere.org/wp-json")]))

    with pytest.raises(SiteUnreadable, match="redirects to elsewhere.org"):
        site_reader(SITE, "editor", "secret")("posts", {})

    (handler,) = sent["handlers"]
    assert handler.redirect_request(sent["request"], None, 301, "", {}, "https://www.elsewhere.org") is None


@pytest.mark.parametrize("raised, says", [
    (error(401), "refused WORDPRESS_USER and WORDPRESS_APP_PASSWORD"),
    (error(500), "answered 500"),
    (urllib.error.URLError("timed out"), "could not be reached"),
    (Answer(b"<html>"), "did not answer JSON"),
])
def test_what_went_wrong_is_said_without_the_credentials(monkeypatch, raised, says):

    opener(monkeypatch, raised)

    with pytest.raises(SiteUnreadable, match=says) as refused:
        site_reader(SITE, "editor", "app-secret")("posts", {})

    assert "app-secret" not in str(refused.value) and "secret page" not in str(refused.value)


def test_a_site_closed_to_visitors_asks_for_the_credentials(monkeypatch):

    opener(monkeypatch, error(401))

    with pytest.raises(SiteUnreadable, match="set WORDPRESS_USER and WORDPRESS_APP_PASSWORD"):
        site_reader(SITE)("posts", {})


def test_the_real_opener_does_not_send_the_credentials_on():

    # A server that redirects: nothing else is asked, so nothing is sent on.
    made = wordpress_site.urllib.request.build_opener(wordpress_site._NoRedirect())
    redirects = [h for h in made.handlers if isinstance(h, wordpress_site.urllib.request.HTTPRedirectHandler)]

    assert [type(h) for h in redirects] == [wordpress_site._NoRedirect]
