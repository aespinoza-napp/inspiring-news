"""
The mobile prototype in a real Chrome, in real time: the layout at four phone
sizes and on a desktop, the brand, the map's tree, taps and swipes, the
profile, and listening: to a story, to the Resumen of the latest and to the
map explained (with a stand-in for the phone's voice, and made-up words).

    python3 mobile/prototype/check.py [folder for screenshots]

Needs Chrome and a POSIX system, like scripts/e2e.py, whose Browser it uses.
Not part of scripts/check.sh. Exits 1 when a check fails.
"""
import base64
import functools
import http.server
import json
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from e2e import Browser, find_chrome  # noqa: E402

if not find_chrome():
    sys.exit("Chrome is not installed")

shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(HERE)))
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{server.server_port}/index.html"

failed = 0


def check(name, ok, seen=""):
    global failed
    failed += not ok
    print(("  ok    " if ok else "  FAIL  ") + name + (f"  [{seen}]" if seen != "" else ""))


class Page:
    def __init__(self, width, height, mobile, before=""):
        self.profile = tempfile.mkdtemp()
        self.b = Browser(find_chrome(), self.profile)
        self.mobile = mobile
        self.b.send("Page.enable", {}, self.b.session)
        self.b.send("Page.addScriptToEvaluateOnNewDocument", {"source": "window.__e=[];addEventListener('error',e=>__e.push(e.message));addEventListener('unhandledrejection',e=>__e.push(String(e.reason)))"}, self.b.session)
        if before:
            self.b.send("Page.addScriptToEvaluateOnNewDocument", {"source": before}, self.b.session)
        self.b.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": mobile}, self.b.session)
        if mobile:
            self.b.send("Emulation.setTouchEmulationEnabled", {"enabled": True}, self.b.session)
        self.load()

    def load(self):
        self.b.send("Page.navigate", {"url": url}, self.b.session)
        assert self.b.until("document.querySelectorAll('.phone .tabs button').length >= 4", 15), "the app never drew"
        time.sleep(.5)

    def js(self, body, n=0):
        return self.b.evaluate(f"(()=>{{const p=document.querySelectorAll('.phone')[{n}],v=p.querySelector('.view');{body}}})()")

    def tap(self, *keys, n=0, wait=.5):
        for key in keys:
            hit = self.js(f"const e=p.querySelector('[data-k={json.dumps(key)}]');if(!e)return false;e.dispatchEvent(new MouseEvent('click',{{bubbles:true}}));return true", n)
            check(f"control {key} is there", False) if not hit else None
            time.sleep(wait)

    def touch(self, key, n=0):
        """A real tap (or click) at the control's place on the screen."""
        x, y = self.js(f"const r=p.querySelector('[data-k={json.dumps(key)}] .ring').getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]", n)
        for kind in ("mousePressed", "mouseReleased"):
            self.b.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1}, self.b.session)

    def swipe(self, n=0):
        """A finger dragged to the left across the cards (synthesizeScrollGesture scrolls nothing here)."""
        x, y = self.js("const r=v.querySelector('.deck').getBoundingClientRect();return [r.x+r.width/2,r.y+60]", n)
        self.b.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x + 120, "y": y}]}, self.b.session)
        for i in range(1, 16):
            self.b.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + 120 - 17 * i, "y": y}]}, self.b.session)
            time.sleep(.016)
        self.b.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}, self.b.session)

    def picked(self, n=0):
        """The story circle chosen (its branch is marked too, and not counted here)."""
        return self.js("return [...v.querySelectorAll('g[aria-pressed=true][data-k^=pick-]')].map(g=>g.dataset.k).join()", n)

    def card(self, n=0):
        return self.js("const d=v.querySelector('.deck'),s=d.children[1].offsetLeft-d.children[0].offsetLeft;return Math.round(d.scrollLeft/s)", n)

    def nums(self, n=0):
        return self.js("return [...v.querySelectorAll('.nums b')].map(b=>+b.textContent)", n)

    def shot(self, name):
        if shots is None:
            return
        data = self.b.send("Page.captureScreenshot", {"format": "png"}, self.b.session)["data"]
        (shots / name).write_bytes(base64.b64decode(data))

    def close(self):
        self.b.close()
        shutil.rmtree(self.profile, ignore_errors=True)


GEOMETRY = """
const svg=v.querySelector('svg[data-draw]'),box=svg.getBoundingClientRect();
const c=[...svg.querySelectorAll('circle.ring')].map(e=>({x:+e.getAttribute('cx'),y:+e.getAttribute('cy'),r:+e.getAttribute('r')+(+e.getAttribute('stroke-width')||0)/2}));
let gap=1e9;for(let i=0;i<c.length;i++)for(let j=i+1;j<c.length;j++)gap=Math.min(gap,Math.hypot(c[i].x-c[j].x,c[i].y-c[j].y)-c[i].r-c[j].r);
const out=[...svg.querySelectorAll('text')].filter(t=>{const r=t.getBoundingClientRect();return r.left<box.left-1||r.right>box.right+1||r.top<box.top-3||r.bottom>box.bottom+3}).map(t=>t.textContent);
const t=[...svg.querySelectorAll('text:not(.in)')].map(e=>e.getBoundingClientRect());
let hit=0;for(const r of t)for(const k of c){const x=Math.max(r.left-box.left+2,Math.min(k.x,r.right-box.left-2)),y=Math.max(r.top-box.top+5,Math.min(k.y,r.bottom-box.top-5));if(Math.hypot(x-k.x,y-k.y)<k.r-2)hit++}
return {gap:Math.round(gap),radius:Math.round(Math.min(...c.map(k=>k.r))),out,hit,size:Math.round(box.width)+'x'+Math.round(box.height),wide:document.documentElement.scrollWidth>innerWidth||v.scrollWidth>v.clientWidth,below:v.scrollHeight-v.clientHeight}
"""

TREE = """
const svg=v.querySelector('svg[data-draw]'),box=svg.getBoundingClientRect(),title=v.querySelector('.here .title').textContent;
const b=[...svg.querySelectorAll('g.branch')].map(g=>({r:g.querySelector('rect').getBoundingClientRect(),on:g.getAttribute('aria-pressed')==='true',first:+g.dataset.v})).sort((x,y)=>x.first-y.first);
let overlap=0;for(let i=0;i<b.length;i++)for(let j=i+1;j<b.length;j++){const p=b[i].r,q=b[j].r;if(p.left<q.right-1&&q.left<p.right-1&&p.top<q.bottom-1&&q.top<p.bottom-1)overlap++}
const pick=+(v.querySelector('g[aria-pressed=true][data-k^=pick-]')?.dataset.v ?? -1),owner=b.filter(x=>x.first<=pick).at(-1);
return {title,branches:b.length,overlap,out:b.filter(x=>x.r.left<box.left-1||x.r.right>box.right+1||x.r.top<box.top-1).length,chosen:owner&&owner.on?1:0,pressed:b.filter(x=>x.on).length}
"""
stories = json.loads((HERE / "stories.json").read_text(encoding="utf-8"))
# What one story's map shares, each name or topic once: its first five connections, as the app takes them.
shared = lambda title: len({(r[1], r[2]) for r in next(s for s in stories if s["t"] == title)["r"][:5]})

print("\nthe brand (390x844)")
page = Page(390, 844, True)
brand = page.js("const i=v.querySelector('.top .logo img');return {yellow:getComputedStyle(document.documentElement).getPropertyValue('--brand').trim(),logo:i&&i.complete&&i.naturalWidth>0,alt:i&&i.alt,icon:[...document.querySelectorAll('link[rel~=icon],link[rel=apple-touch-icon]')].map(l=>l.getAttribute('href'))}")
check("the brand's yellow, #effd2d, frames the app", brand["yellow"].lower() == "#effd2d", brand["yellow"])
check("the wordmark heads Novedades, named for a screen reader", brand["logo"] and brand["alt"] == "Inspiring News", brand)
check("the In is the app's icon", len(brand["icon"]) == 2 and all((HERE / h).is_file() for h in brand["icon"]), brand["icon"])
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

for width, height in ((360, 640), (375, 667), (390, 844), (430, 932)):
    print(f"\n{width}x{height}")
    page = Page(width, height, True)
    page.tap("tab-mapa")
    worst, trees = [], []
    for turn in range(8):
        g = page.js(GEOMETRY)
        worst.append(g)
        trees.append(page.js(TREE))
        if turn == 0:
            page.shot(f"map-{width}.png")
        page.tap("shuffle", wait=.6)
    check("the circles never touch, on 8 stories", min(g["gap"] for g in worst) >= 2, f"closest {min(g['gap'] for g in worst)} px, smallest radius {min(g['radius'] for g in worst)} px, map {worst[0]['size']}")
    check("no label is cut off or on a circle", not any(g["out"] or g["hit"] for g in worst), [x for g in worst for x in g["out"]][:3] or "")
    check("nothing scrolls sideways", not any(g["wide"] for g in worst))
    check("the whole map fits the screen", worst[0]["below"] <= 1, f"{worst[0]['below']} px below")
    check("each name or topic shared is one branch, once", all(t["branches"] == shared(t["title"]) for t in trees), [(t["branches"], shared(t["title"])) for t in trees])
    check("the branches stay inside the map and apart", not any(t["overlap"] or t["out"] for t in trees), [t for t in trees if t["overlap"] or t["out"]][:1] or "")
    check("the chosen story's branch is marked, and only it", all(t["pressed"] == 1 and t["chosen"] == 1 for t in trees), [(t["pressed"], t["chosen"]) for t in trees])
    page.tap("mode-t")
    g = page.js(GEOMETRY)
    check("the category circles do not overlap", g["gap"] >= -3 and not g["out"], f"closest {g['gap']} px, smallest radius {g['radius']} px")
    check("the categories fit the screen", g["below"] <= 1, f"{g['below']} px below")
    page.tap("mode-c", "tab-novedades", "tab-mapa")
    page.touch("pick-3")
    time.sleep(1.6)
    check("a tap on a circle brings its card", page.picked() == "pick-3" and page.card() == 3, f"{page.picked()}, card {page.card()}")
    page.touch("pick-0")
    time.sleep(1.6)
    check("a tap back to the first stays there", page.picked() == "pick-0" and page.card() == 0, f"{page.picked()}, card {page.card()}")
    page.swipe()
    time.sleep(1.3)
    check("a swipe on the cards moves the circle", page.card() >= 1 and page.picked() == f"pick-{page.card()}", f"{page.picked()}, card {page.card()}")
    kept = page.picked()
    page.tap(f"deck-open-{page.card()}", wait=.7)
    check("a story opens with no map in it", page.js("return !!v.querySelector('.hero')&&!v.querySelector('svg[data-draw]')"))
    page.tap("back", wait=.7)
    check("going back keeps the choice", page.picked() == kept and f"pick-{page.card()}" == kept, f"{kept} then {page.picked()}")
    before = page.js("return v.querySelector('.here .title').textContent")
    goal = page.js(f"return v.querySelectorAll('.deck .title')[{page.card()}].textContent")
    page.tap(f"deck-go-{page.card()}", wait=.8)
    check("exploring puts the chosen story in the middle", page.js("return v.querySelector('.here .title').textContent") == goal)
    page.tap("uncentre", wait=.8)
    check("and back returns to the one before", page.js("return v.querySelector('.here .title').textContent") == before)
    check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
    page.close()

print("\nprofile, on one phone (390x844)")
page = Page(390, 844, True)
page.tap("tab-perfil")
check("starts signed out, with this phone's own data", page.nums() == [1, 1, 0] and page.js("return !!v.querySelector('[data-k=enter-google]')"), page.nums())
check("asks for nothing: no fields, says it is a demo", page.js("return !v.querySelector('input')&&v.textContent.includes('no se conecta con Google')"))
page.tap("enter-google")
check("signing in shows the account's data", page.nums() == [1, 2, 0], page.nums())
check("and asks before moving this phone's", page.js("return !!v.querySelector('[data-k=merge]')"))
page.shot("profile-merge.png")
page.load()
page.tap("tab-perfil")
check("a reload keeps the session and the question", page.nums() == [1, 2, 0] and page.js("return !!v.querySelector('[data-k=merge]')"), page.nums())
page.tap("merge")
check("moving them joins the two", page.nums() == [2, 3, 0] and not page.js("return !!v.querySelector('[data-k=merge]')"), page.nums())
page.tap("tab-parati")
hide = page.js("return v.querySelector('[data-a=hide]').dataset.k")
page.tap(hide, "tab-perfil", "list-hidden")
check("a story not of interest is listed, and can come back", page.nums()[2] == 1 and page.js("return !!v.querySelector('[data-a=unhide]')"), page.nums())
page.tap(page.js("return v.querySelector('[data-a=unhide]').dataset.k"))
check("shown again", page.nums()[2] == 0, page.nums())
page.tap("leave")
check("signed out, nothing of the account stays on the phone", page.nums() == [0, 0, 0], page.nums())
page.tap("enter-user")
check("and it is all there on signing in again", page.nums() == [2, 3, 0], page.nums())
page.tap("sure", "keep-all")
check("cancelling deletes nothing", page.nums() == [2, 3, 0], page.nums())
page.tap("sure", "wipe")
check("deleting, once confirmed, empties it", page.nums() == [0, 0, 0], page.nums())
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

print("\nPara ti (390x844)")
stories = json.loads((HERE / "stories.json").read_text(encoding="utf-8"))


def walked(starts):
    """The app's walk worked out apart from it, over the same connections."""
    now = starts = [v / sum(starts) for v in starts]
    for _ in range(100):
        after = [.15 * v for v in starts]
        for s in stories:
            total = sum(r[3] for r in s["r"])
            for r in s["r"]:
                after[r[0]] += .85 * now[s["id"]] * r[3] / total
            if not s["r"]:
                after = [a + .85 * now[s["id"]] * v for a, v in zip(after, starts)]
        now = after
    return now


def keep(page, saved, follow=(), hidden=()):
    """A signed-out phone that keeps just this."""
    shelf = {"follow": list(follow), "saved": list(saved), "hidden": list(hidden)}
    data = {"account": {"follow": [], "saved": [], "hidden": []}, "phones": [{"in": False, "local": shelf}]}
    page.js(f"localStorage.setItem('inspiring-news-movil-2',{json.dumps(json.dumps(data))})")
    page.load()
    page.tap("tab-parati")


def offered(page):
    """Each recommendation and its reason: only those can be marked not of interest."""
    return page.js("return [...v.querySelectorAll('[data-a=hide]')].map(b=>{const a=v.querySelector(`[data-k=open-${b.dataset.v}]`);return [+b.dataset.v,a.querySelector('.why,.meta').textContent]})")


page = Page(390, 844, True)
saved = next(s["id"] for s in stories if "La humanidad vuelve a la Luna" in s["t"])
keep(page, [saved])
seen = offered(page)
links = {r[0] for r in stories[saved]["r"]}
here = walked([float(s["id"] == saved) for s in stories])
anywhere = walked([1.0] * len(stories))
near = {s["id"]: here[s["id"]] / anywhere[s["id"]] for s in stories if s["id"] != saved}
newest = time.mktime(time.strptime(stories[0]["d"], "%Y-%m-%d"))
score = {i: .2 * near[i] / max(near.values()) + .2 * 2.718281828459045 ** ((time.mktime(time.strptime(stories[i]["d"], "%Y-%m-%d")) - newest) / 86400 / 90)
         for i in near if near[i] > 0}
first = max(score, key=score.get)
check("one saved story offers more than its own connections", len({i for i, _ in seen} - links) > 0 and len(seen) == 20, f"{len(seen)} offered, {len(links)} connected to it")
check("the first is the one worked out apart", seen[0][0] == first, f"{seen[0][0]}, {first}")
check("each says why: connected to it, or a step further", all(
    why.startswith("Conecta con una que guardaste: ") if i in links else why.startswith("Un paso más allá de una que guardaste: ") for i, why in seen), [w for _, w in seen][:2])
check("what was saved is not offered again", saved not in {i for i, _ in seen})
page.shot("parati-saved.png")
gone = seen[0][0]
keep(page, [saved], hidden=[gone])
check("nor what is of no interest", gone not in {i for i, _ in offered(page)})
keep(page, [], ["name:NASA"])
check("a followed name's own stories come with it as the reason", all(
    why == "Porque sigues NASA" for i, why in offered(page) if "NASA" in stories[i]["n"]) and any("NASA" in stories[i]["n"] for i, _ in offered(page)))
keep(page, [], hidden=[saved])
check("nothing chosen recommends nothing, and shows the latest", offered(page) == [] and page.js("return v.textContent.includes('Mientras tanto, lo más reciente')"))
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

print("\nthree phones (1440x900)")
page = Page(1440, 900, False)
g = page.js(GEOMETRY, 1)
check("the circles do not touch", g["gap"] >= 2, f"closest {g['gap']} px, smallest radius {g['radius']} px, map {g['size']}")
check("no label is cut off or on a circle", not g["out"] and not g["hit"], g["out"] or "")
page.shot("desk3.png")
page.tap("save-0", n=0)
check("a save on phone 1 does not reach phone 3, signed out", page.nums(2) == [1, 1, 0], page.nums(2))
page.tap("enter-google", n=2)
check("signing in on phone 3 brings it", page.nums(2) == [2, 2, 0], page.nums(2))
page.tap("drop", n=2)
check("choosing not to move this phone's data leaves the account as it was", page.nums(2) == [2, 2, 0], page.nums(2))
page.tap("save-1", n=0)
check("a new save on phone 1 appears on phone 3", page.nums(2)[0] == 3, page.nums(2))
page.touch("pick-2", n=1)
time.sleep(1.6)
check("a click on a circle brings its card", page.picked(1) == "pick-2" and page.card(1) == 2, f"{page.picked(1)}, card {page.card(1)}")
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

print("\nEscuchar (390x844)")
# The phone's voice, stood in for: it says one piece until the check calls __finish(), and keeps
# what it was asked to say. Headless Chrome has no voices, and a real one would make it slow.
VOICE = """
window.__said=[];
window.SpeechSynthesisUtterance=class{constructor(t){this.text=t;this.lang='';this.rate=1;this.voice=null;this.onend=null;this.onerror=null}};
(()=>{const q=[],note=u=>__said.push({text:u.text,rate:u.rate,lang:u.lang,voice:u.voice&&u.voice.name});
const fake={getVoices:()=>[{name:'Voz de prueba',lang:'es-ES',default:true,localService:true}],
 speak(u){q.push(u);if(q.length===1)note(u)},
 cancel(){q.splice(0).forEach(u=>u.onerror&&u.onerror({error:'interrupted'}))},
 pause(){},resume(){},addEventListener(){},removeEventListener(){}};
window.__finish=()=>{const u=q.shift();if(!u)return false;if(q[0])note(q[0]);u.onend&&u.onend({});return true};
Object.defineProperty(window,'speechSynthesis',{value:fake,configurable:true})})();
"""
# Made-up words for every story but the second, which has none: what a post opens with that is
# not said, a long paragraph, a short one, and one with a link and an emoji.
LONG = " ".join(["Una frase de prueba sobre 1.900 parques."] * 12)
WORDS = ["⏱️ Tiempo estimado de lectura: 3 minutos", "Fotografía por Alguien", LONG, "Segundo párrafo, corto.",
         "Tercero, con un enlace https://example.org/x y un emoji \U0001F331."]
TEXTS = """
(()=>{const real=window.fetch.bind(window);
window.fetch=(url,...a)=>{const m=/text\\/(\\d+)\\.json$/.exec(String(url));if(!m)return real(url,...a);
 if(m[1]==='1')return Promise.resolve(new Response('',{status:404}));
 return Promise.resolve(new Response(JSON.stringify({p:%s}),{status:200,headers:{'content-type':'application/json'}}))}})();
""" % json.dumps(WORDS)

page = Page(390, 844, True, VOICE + TEXTS)
said = lambda: page.js("return __said.map(x=>x.text)")
last = lambda: page.js("return __said.at(-1)")
finish = lambda: page.js("return __finish()")
title = stories[0]["t"]
page.tap("open-0")
check("a story offers to listen to it, and says for how long", page.js("return /^Escuchar · \\d+ min$/.test(v.querySelector('[data-k=listen-0]')?.textContent.trim())"),
      page.js("return v.querySelector('.listen')?.textContent.trim()"))
page.shot("listen-story.png")
page.tap("listen-0")
check("it says the title first, in Spanish, with the phone's Spanish voice", said() == [title] and last()["lang"] == "es-ES" and last()["voice"] == "Voz de prueba", last())
while "Segundo párrafo, corto." not in said() and finish():
    time.sleep(.05)
parts = said()[1:-1]
check("the reading time and the photo's credit are not said", not any("Tiempo estimado" in x or "Fotografía" in x for x in said()), said()[:3])
check("a long paragraph is said whole, in pieces of a sentence or more under 180 characters",
      " ".join(parts) == LONG and len(parts) > 1 and all(len(x) <= 180 and x.endswith("parques.") for x in parts), [len(x) for x in parts])
page.shot("listen-playing.png")
check("it shows the piece being said", page.js("return v.querySelector('.said .on')?.textContent") == "Segundo párrafo, corto.")
page.tap("vtoggle")
check("a pause stops the voice", not finish() and page.js("return v.querySelector('[data-k=vtoggle]').getAttribute('aria-label')") == "Seguir escuchando")
page.tap("vtoggle")
check("and playing again says that piece again", said()[-2:] == ["Segundo párrafo, corto."] * 2)
page.tap("vprev")
check("back goes to the paragraph before", last()["text"] == parts[0], last()["text"][:40])
page.tap("vnext", "vnext")
check("next goes on, and a link and an emoji are not said", last()["text"] == "Tercero, con un enlace y un emoji.", last()["text"])
page.tap("vrate")
check("faster says the piece again, faster", last()["rate"] == 1.25 and said()[-1] == said()[-2] and page.js("return v.querySelector('[data-k=vrate]').textContent") == "1,25×")
page.tap("back", "tab-parati")
mini = page.js("const m=p.querySelector('.mini'),r=m.getBoundingClientRect();return {shown:!m.hidden,text:m.textContent,covers:v.getBoundingClientRect().bottom>r.top+1}")
check("on another screen, a small player says what plays, under the screen, not over it", mini["shown"] and title[:20] in mini["text"] and not mini["covers"], mini)
page.shot("listen-mini.png")
page.tap("mini-toggle")
check("it pauses there", not finish() and "En pausa" in page.js("return p.querySelector('.mini').textContent"))
page.tap("mini-open")
check("and opens its story, where the small one goes", page.js("return !!v.querySelector('.now')&&p.querySelector('.mini').hidden"))
page.tap("vtoggle")
while finish():
    time.sleep(.02)
check("at the end it says so, and offers to start again", page.js("return v.querySelector('.said').textContent") == "Has llegado al final." and page.js("return !!v.querySelector('[data-k=vagain]')"))
page.tap("vagain")
check("starting again starts with the title", last()["text"] == title)
page.tap("vstop")
check("stopping silences it and leaves the button", not finish() and page.js("return !!v.querySelector('[data-k=listen-0]')&&p.querySelector('.mini').hidden"))
page.load()
page.tap("open-0", "listen-0")
check("the speed is kept on the phone", last()["rate"] == 1.25, last()["rate"])
page.tap("vstop", "back", "open-1")
check("a story without words says it cannot be heard yet, with no button", page.js("return v.querySelector('.listen').textContent.includes('aún no se puede escuchar')&&!v.querySelector('[data-k=listen-1]')"))
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

print("\nResumen and Explicar (390x844)")
page = Page(390, 844, True, VOICE + TEXTS)
said = lambda: page.js("return __said.map(x=>x.text)")
last = lambda: page.js("return __said.at(-1)")
finish = lambda: page.js("return __finish()")
speaking = lambda: page.js("return v.querySelector('article.speaking')?.dataset.id ?? null")
time.sleep(.5)
page.tap("brief")
check("Resumen starts in the tap, saying what it is", said() == ["Hola, esto es Inspiring News. Te cuento las 8 historias más recientes."], said())
finish()
first = stories[0]
# The newest story's own section: it changes with every publication.
# Its name is read from the page's file: the script keeps CATS to itself.
section = re.search(rf"^  {first['c']}: \{{name: '([^']+)'", (HERE / "index.html").read_text(encoding="utf-8"), re.M).group(1)
check("the list marks the story being told", speaking() == str(first["id"]), speaking())
while not said()[-1].startswith("La segunda, de ") and finish():
    time.sleep(.02)
link = stories[first["r"][0][0]]
told = " ".join(said()[1:-1])
# Over its pieces together: a long title is a piece of its own (PIECE, 180 characters).
check("then the first: its category, its title and how it opens", told.startswith(f"La primera, de {section}: {first['t']}. Una frase de prueba"), told[:240])
inner = link["t"].rstrip(".").replace("«", "“").replace("»", "”")
check("and says how it connects", f"Se conecta con «{inner}»:" in told, told[-90:])
check("then it goes on by itself to the next, and the list follows", speaking() == str(stories[1]["id"]), speaking())
page.shot("brief-playing.png")
page.tap("mini-next")
check("next goes to the one after, and the list follows", last()["text"].startswith("La tercera, de ") and speaking() == str(stories[2]["id"]), (last()["text"][:40], speaking()))
page.tap("brief")
check("the Resumen button pauses it", not finish() and page.js("return v.querySelector('[data-k=brief]').getAttribute('aria-label')") == "Seguir con el resumen")
page.tap("mini-stop", "tab-mapa", "explain")
centre = page.js("return v.querySelector('.here .title').textContent")
check("Explicar says what is in the middle of the map", last()["text"].startswith(f"En el centro del mapa, «{centre.rstrip('.')}»"), last()["text"][:80])
while said()[-1].startswith("En el centro") and finish():
    time.sleep(.02)
check("then each connection, with why, and the map chooses it", last()["text"].startswith("Por ") and page.picked() == "pick-0", (last()["text"][:60], page.picked()))
finish()
time.sleep(1.4)
check("the next one moves the map and its card", page.picked() == "pick-1" and page.card() == 1, f"{page.picked()}, card {page.card()}")
mini = page.js("return p.querySelector('.mini').textContent")
check("the small player names the map and the story told", mini.startswith("El mapa: "), mini[:60])
page.shot("explain-playing.png")
page.tap("mini-stop")
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

page = Page(390, 844, True, "Object.defineProperty(window,'speechSynthesis',{value:undefined,configurable:true});" + TEXTS)
check("without a voice there is no Resumen, nor Explicar", page.js("return !v.querySelector('[data-k=brief]')") and (page.tap("tab-mapa") or page.js("return !v.querySelector('[data-k=explain]')")))
page.tap("tab-novedades")
page.tap("open-0")
check("a browser that cannot speak says so", page.js("return v.querySelector('.listen').textContent.includes('no puede leer en voz alta')"))
check("no script errors", page.js("return __e.length") == 0, page.js("return __e.join()") or "")
page.close()

server.shutdown()
print(f"\n{failed} failed" if failed else "\nall passed")
sys.exit(1 if failed else 0)
