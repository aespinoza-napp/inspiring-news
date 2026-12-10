#!/usr/bin/env python3
"""
End-to-end checks of Inspiring News Universe (universe/), as a reader meets
it: `./scripts/check.sh universe-e2e`.

    python scripts/e2e_universe.py [--no-build]

The site is built (into universe/dist-e2e, never the universe/dist that
scripts/preview_universe.py may be serving) and served as production serves
it, by the preview's own server: static files, with /api/map answered from
300 synthetic stories placed by the real layout. Chrome draws it with
software WebGL, so no graphics card is needed.

What it holds:

- **It is drawn**: the loading screen goes, the canvas is there, and the
  status counts every story.
- **The list, the way in for a screen reader**: it opens with the stories,
  and a title opens that story in the universe.
- **A story's link to its checks goes somewhere**: /reader/<id> is sent to
  the newsroom. Until 2026-12-01 every one was a 404, and nothing had
  clicked one.
- **How a story connects** (2026-12-02): its web draws the names it shares
  and the stories they reach, lights a name's lines when pointed at, and
  opens a story clicked in it; a story with words of ours shows its opening
  and the rest on a click, one with none shows no text and no error.
- **The search** finds a name, and choosing it lights up its stories.
- **A phone**: nothing is laid out wider than a 375 px screen.
- **No WebGL**: the page says so and links to the reader instead of
  loading for ever.

`--static` (2026-12-10) runs the same checks on the universe as the site
serves it (docs/decisions/deployment.md, "The universe on the site"): built
with PUBLIC_UNIVERSE_STATIC=1 into a release folder (/universo/releases/e2e/,
as the WordPress plugin keeps each release), its photos in a folder of their
own, its data written as files by scripts/export_universe.py from the same
synthetic stories, and no server behind it. It checks the map came from a
file, that there is no way to sign in and no link to a newsroom, and that
the search and For you, answered in the browser, show exactly what the
backend's own code answers for the same stories
(scripts/news_map_fixture.py --offline).

Not in `./scripts/check.sh` (all), like e2e: it needs Chrome, a build and
the backend's environment (the synthetic stories use its layout). Not in CI
either: software WebGL has not been tried on its runner.
Exits 1 when a check fails, 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# preview_universe imports e2e, which needs a POSIX system (fcntl).
if os.name == "nt":
    print("The universe's e2e checks need Linux or macOS, like scripts/e2e.py.", file=sys.stderr)
    sys.exit(2)

import e2e  # noqa: E402
import preview_universe as preview  # noqa: E402

SITE = preview.UNIVERSE / "dist-e2e"
STATIC_SITE = preview.UNIVERSE / "dist-e2e-static"
# Where the plugin serves a release and the photos, under the site's uploads.
RELEASE = "/universo/releases/e2e/"
PHOTOS = "/universo/images/"

STORIES = 300

NEWSROOM = "https://newsroom.example"

# Software WebGL: Chrome no longer falls back to it unless asked.
WEBGL = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]

DRAWN = (
    "(document.querySelector('#loading') === null || document.querySelector('#loading').classList.contains('gone'))"
    " && document.querySelector('#space canvas') !== null"
)


def open_page(chrome: str, profile: str, url: str, extra: list[str], gpu: bool, width: int | None = None) -> e2e.Browser:

    browser = e2e.Browser(chrome, profile, extra, gpu=gpu)
    if width:
        browser.send("Emulation.setDeviceMetricsOverride",
                     {"width": width, "height": 812, "deviceScaleFactor": 1, "mobile": True}, browser.session)
    browser.send("Page.navigate", {"url": url}, browser.session)

    return browser


def shown_results(results: list[dict]) -> list[str]:
    """Search results as the universe lists them (ui.ts showResults), as text."""

    return [("Name" + f"{r['name']} · {r['articles']}" if r["kind"] == "entity" else "Story" + r["title"]) + f" · {r['reason']}"
            for r in results]


def run(checks: e2e.Checks, chrome: str, base: str, static: dict | None = None) -> None:

    page = f"{base}{RELEASE}" if static else f"{base}/"

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        browser = open_page(chrome, profile, page, WEBGL, gpu=True)
        try:
            print("The universe")
            drawn = browser.until(DRAWN, timeout=90)
            checks.check("it is drawn, and the loading screen goes", drawn,
                         str(browser.evaluate("document.body.innerText.slice(0, 200)")))
            if not drawn:
                return

            if static:
                asked = browser.evaluate("performance.getEntriesByType('resource').map(e => new URL(e.name).pathname)") or []
                checks.check("built static, the map comes from its release's file and never from a backend",
                             f"{RELEASE}data/articles.json" in asked and not any("/api/" in path for path in asked), str(asked[:8]))
                checks.check("built static, there is no way to sign in",
                             browser.evaluate("document.querySelector('#account-button').hidden") is True)

            status = browser.evaluate("document.querySelector('#status').textContent")
            checks.check("the status counts every story", f"{STORIES} of {STORIES} stories" in (status or ""), str(status))

            print("The list and a story")
            browser.evaluate("document.querySelector('#list-button').click()")
            listed = browser.evaluate(
                "document.querySelector('#list-overlay').hidden ? 0 : document.querySelectorAll('#list [data-story]').length")
            checks.check("the list opens with the stories", listed == STORIES, f"{listed} listed")

            title = browser.evaluate("document.querySelector('#list [data-story]').textContent")
            browser.evaluate("document.querySelector('#list [data-story]').click()")
            # The panel drawn for that story (its read links: a synthetic story on the site has none).
            opened = browser.until(f"!document.querySelector('#panel').hidden && (document.querySelector('#panel h2') || {{}}).textContent === {json.dumps(title)}")
            panel = browser.evaluate("document.querySelector('#panel').innerText") or ""
            checks.check("a title in the list opens that story in the universe",
                         opened and bool(title) and title in panel
                         and browser.evaluate("document.querySelector('#list-overlay').hidden"),
                         f"{title!r} / {panel[:120]!r}")

            print("How it connects, and its words")
            webbed = browser.until("document.querySelectorAll('#panel-links svg.web .web-node.story').length > 0")
            first = browser.evaluate("(n => n && n.dataset.caption)(document.querySelector('.web-node.story'))")
            browser.evaluate("(n => n && n.dispatchEvent(new PointerEvent('pointerenter')))(document.querySelector('.web-node.name'))")
            lit = browser.evaluate("document.querySelector('svg.web').classList.contains('lit') && document.querySelectorAll('svg.web line.hot').length > 0")
            checks.check("its web draws the names it shares and the stories they reach, and lights a name's lines",
                         webbed and bool(first) and bool(lit), f"web {webbed}, lit {lit}")
            browser.evaluate("document.querySelector('.web-node.story').dispatchEvent(new MouseEvent('click', {bubbles: true}))")
            moved = browser.until(f"(document.querySelector('#panel h2') || {{}}).textContent === {json.dumps(first)}")
            checks.check("a story in the web opens it", moved, str(first))

            # A synthetic story has words when its index is even (preview_universe.Local.text).
            even = e2e.MAP["articles"]["id"][0]
            browser.evaluate(f"history.replaceState(null, '', '?story={even}'); location.reload()")
            shown = browser.until("!document.querySelector('#panel-story')?.hidden && document.querySelectorAll('#panel-story .story-text p').length === 5")
            hidden = browser.evaluate("[...document.querySelectorAll('#panel-story .story-text p')].filter(p => p.hidden).length")
            browser.evaluate("document.querySelector('.story-more').click()")
            opened = browser.evaluate("[...document.querySelectorAll('#panel-story .story-text p')].every(p => !p.hidden)")
            checks.check("a story with words of ours shows its opening, and the rest on a click", shown and hidden > 0 and opened,
                         f"shown {shown}, {hidden} hidden, opened {opened}")
            odd = e2e.MAP["articles"]["id"][1]
            browser.evaluate(f"history.replaceState(null, '', '?story={odd}'); location.reload()")
            # Its links drawn: on the site a synthetic story has none to read, so its related list instead.
            browser.until("document.querySelectorAll('#panel-links svg.web .web-node').length > 0" if static
                          else "document.querySelector('#panel-read a') !== null")
            checks.check("a story with none shows no text and no error", browser.evaluate("document.querySelector('#panel-story').hidden"))

            link = browser.evaluate(
                "(document.querySelector('#panel-read a[href*=\"/reader/\"]') || {getAttribute: () => null}).getAttribute('href')")
            if static:
                checks.check("on the site there is no newsroom: no link to its checks", link is None, str(link))
            else:
                target = e2e.redirect(f"{base}{link}") if link and link.startswith("/") else (0, link)
                checks.check("its link to the checks is sent to the newsroom",
                             bool(link) and target == (302, f"{NEWSROOM}{link}"), f"{link} -> {target}")

            print("The search")
            name = max(e2e.MAP["entities"], key=lambda entity: entity["n"] == "Barcelona")["n"]
            browser.evaluate(
                "(() => { const box = document.querySelector('#search-input');"
                f" box.focus(); box.value = {json.dumps(name)};"
                " box.dispatchEvent(new Event('input', {bubbles: true})); })()")
            found = browser.until(
                f"[...document.querySelectorAll('#search-results [role=option]')].some(o => o.textContent.includes({json.dumps(name)}))")
            checks.check("the search finds a name", found, f"{name!r}")
            browser.evaluate(
                f"[...document.querySelectorAll('#search-results [role=option]')].find(o => o.textContent.includes({json.dumps(name)}))?.click()")
            lit = browser.until(f"!document.querySelector('#status').textContent.startsWith('{STORIES} of ')")
            checks.check("choosing it lights up its stories only", lit,
                         str(browser.evaluate("document.querySelector('#status').textContent")))

            if static:
                print("Answered in the browser, as the backend answers")
                for query, expected in static["expected"]["search"].items():
                    browser.evaluate(
                        "(() => { const box = document.querySelector('#search-input');"
                        f" box.focus(); box.value = {json.dumps(query)};"
                        " box.dispatchEvent(new Event('input', {bubbles: true})); })()")
                    want = shown_results(expected)
                    same = browser.until(
                        f"JSON.stringify([...document.querySelectorAll('#search-results [data-i]')].map(o => o.textContent)) === {json.dumps(json.dumps(want, ensure_ascii=False, separators=(',', ':')))}")
                    got = browser.evaluate("[...document.querySelectorAll('#search-results [data-i]')].map(o => o.textContent)")
                    checks.check(f"searching {query!r} lists what the backend finds, in its order", same and bool(want), f"{got} / {want}")
        finally:
            browser.close()

    if static:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            browser = open_page(chrome, profile, page, WEBGL, gpu=True)
            try:
                browser.until(DRAWN, timeout=90)
                # A reader signed out keeps what they follow in their browser (ui.ts readLocal).
                interests = json.dumps(json.dumps(static["interests"]))
                browser.evaluate(f"localStorage.setItem('inspiring-news:interests', {interests}); location.reload()")
                browser.until(DRAWN, timeout=90)
                browser.evaluate("document.querySelector('.modes [data-mode=foryou]').click()")
                expected = static["expected"]["forYou"]
                want = [item["id"] for item in expected]
                listed = browser.until(f"document.querySelectorAll('#panel ol.related [data-story]').length === {len(want)}")
                got = browser.evaluate("[...document.querySelectorAll('#panel ol.related [data-story]')].map(b => b.dataset.story)") or []
                because = browser.evaluate("[...document.querySelectorAll('#panel ol.related .muted')].map(s => s.textContent)") or []
                reasons = [f" because {'; '.join(item['reasons']) or 'it is new'}" for item in expected]
                checks.check("For you ranks what the backend ranks, for the same reader", listed and got == want, f"{got[:5]} / {want[:5]}")
                checks.check("and says why as the backend says it", because == reasons, f"{because[:2]} / {reasons[:2]}")
            finally:
                browser.close()

    print("Other screens")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        browser = open_page(chrome, profile, page, WEBGL, gpu=True, width=375)
        try:
            drawn = browser.until(DRAWN, timeout=90)
            wide = browser.evaluate("document.documentElement.scrollWidth")
            checks.check("a 375 px phone does not scroll sideways", drawn and wide <= 375, f"drawn {drawn}, {wide} px wide")
        finally:
            browser.close()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        browser = open_page(chrome, profile, page, ["--disable-3d-apis"], gpu=False)
        try:
            # textContent, not innerText: the page shows this in capitals
            # (CSS), and innerText returns it as shown.
            said = browser.until(
                "(m => m !== null && m.offsetHeight > 0 && m.textContent.includes('could not start WebGL'))"
                "(document.querySelector('#loading p'))")
            href = browser.evaluate("(document.querySelector('#loading a') || {}).href")
            # On the site, the site's own home; beside the newsroom, its reader.
            checks.check("without WebGL it says so and links to the stories",
                         said and href == (f"{base}/" if static else f"{base}/reader"), f"{said}, {href}")
        finally:
            browser.close()


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(description="End-to-end checks of Inspiring News Universe.")
    parser.add_argument("--no-build", action="store_true", help="use the existing universe/dist-e2e build")
    parser.add_argument("--static", action="store_true", help="the universe as deployed: built static, its data as files")
    args = parser.parse_args(argv)

    site_dir = STATIC_SITE if args.static else SITE

    chrome = e2e.find_chrome()
    if chrome is None:
        print("No Chrome or Chromium found (set CHROME to its path): these checks need one.", file=sys.stderr)
        return 2

    out = site_dir / RELEASE.strip("/") if args.static else site_dir

    if not args.no_build:
        print("Building the universe...")
        if args.static:
            shutil.rmtree(site_dir, ignore_errors=True)
        env = {**os.environ, **({"PUBLIC_UNIVERSE_STATIC": "1", "PUBLIC_UNIVERSE_IMAGES": PHOTOS} if args.static else {})}
        build = ["npx", "astro", "build", "--outDir", str(out.relative_to(preview.UNIVERSE))] + (["--base", RELEASE] if args.static else [])
        if subprocess.run(build, cwd=preview.UNIVERSE, env=env, stdout=subprocess.DEVNULL).returncode:
            print("The build failed.", file=sys.stderr)
            return 1

    print(f"Placing {STORIES} synthetic stories...")
    made = subprocess.run(["uv", "run", "python", "../scripts/news_map_fixture.py", str(STORIES)],
                          cwd=preview.ROOT / "backend", capture_output=True, text=True)
    if made.returncode:
        print(f"The synthetic stories could not be made:\n{made.stderr[-800:]}", file=sys.stderr)
        return 2

    e2e.MAP.clear()
    e2e.MAP.update(json.loads(made.stdout))
    os.environ["NEWSROOM_URL"] = NEWSROOM

    static = None
    if args.static:
        # The same stories as the backend's search context, and its own answers.
        answered = subprocess.run(["uv", "run", "python", "../scripts/news_map_fixture.py", str(STORIES), "--offline"],
                                  cwd=preview.ROOT / "backend", capture_output=True, text=True)
        if answered.returncode:
            print(f"The backend's answers could not be made:\n{answered.stderr[-800:]}", file=sys.stderr)
            return 2
        static = json.loads(answered.stdout)

    stub = ThreadingHTTPServer(("127.0.0.1", 0), e2e.Stub)
    site = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        preview.handler_for(f"http://127.0.0.1:{stub.server_address[1]}",
                            preview.Local(e2e.MAP, static["offline"] if static else None), site_dir),
    )
    for server in (stub, site):
        threading.Thread(target=server.serve_forever, daemon=True).start()

    base = f"http://127.0.0.1:{site.server_address[1]}"

    if args.static:
        # The deployment's own export, from this server's /api/map as from a
        # backend's /map: the files the static build then reads.
        import export_universe

        print("Exporting the stories as files...")
        try:
            export_universe.export(f"{base}/api/map", out, log=lambda line: None, photos_dir=site_dir / PHOTOS.strip("/"))
        except export_universe.ExportFailed as failed:
            print(f"The export failed: {failed}", file=sys.stderr)
            site.shutdown()
            stub.shutdown()
            return 1

    checks = e2e.Checks()

    try:
        run(checks, chrome, base, static=static)
    finally:
        site.shutdown()
        stub.shutdown()

    print(f"\n{'All universe checks passed.' if not checks.failed else f'{checks.failed} universe check(s) failed.'}")

    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
