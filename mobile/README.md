# mobile

The readers' mobile app. **Only a prototype so far** (`prototype/`, 30 Nov
2026): a page to try the design on, with the real stories of inspiringnews.ai
and nothing behind it. No backend, no accounts, and its news is as of the last
`./scripts/update_app.sh`. The app itself
is not started.

## Trying it

```bash
./scripts/update_app.sh                                # its stories and photos, see below
python3 -m http.server 8090 --directory mobile/prototype   # http://localhost:8090
python3 mobile/prototype/check.py                      # its checks, in Chrome
```

On a wide screen it shows three phones that work, the first two signed in to
the same example profile. On a phone it fills the screen.

**The photos and the stories' words are not in git.** This repository is
public, and no import's photos are kept in it, nor the posts' text.
`./scripts/update_app.sh`, run after each publication, builds `stories.json`,
`prototype/img/` and `prototype/text/` (both ignored) from the posts the site
publishes (`build_stories.py`). A post needs a category below and a photo to
be in it. Without the photos the prototype still works, with colours where
they would be; without the words a story cannot be heard. The prototype's
page on claude.ai does not change with it.

## What it shows

| Screen | What |
|---|---|
| Novedades | The brand's wordmark, and photo cards, newest first, filtered by category. A story has its link to the site, what can be followed from it and **Sigue leyendo**, each with its reason. No map there: the map is only in Mapa |
| Novedades, **Resumen** | The voice says the 8 latest stories of the list one after another (of one category when one is chosen): each one's category, title, opening (one or two sentences) and what it connects to and why. The list marks the one being told and scrolls to it; the small player says which, and steps to the next |
| Para ti | A PageRank over the app's own connections that keeps going back to what the reader follows and saved (since 1 Dec, the backend's For you made small), each with why, and **No me interesa** |
| Mapa, Conexiones | A tree, read from the top (since 2 Dec): one story; what it shares with others, each name or topic once as a label (a topic's dashed); and the five stories they reach. It says why stories are near, which the ring before it said once a circle. The cards, the circles and the labels choose the same story, by swipe or by tap. **Explorar desde aquí** puts it on top |
| Mapa, **Explicar** | The voice explains the tree: the story on top, how many it connects to and by how many things, then each connection with why. The map chooses each one as it is said, and its card comes with it |
| Mapa, Categorías | A circle per category, larger with more stories |
| Perfil | Saved, followed and hidden stories. Signed out, kept on that phone. Signed in, in the account, after asking whether to bring over that phone's |
| A story, **Escuchar** | Its title and text read aloud by the phone's own voice, with how long it takes. Pause, the paragraph before or after, the speed (1×, 1,25×, 1,5×, 0,8×, kept on the phone), and the piece being said shown and highlighted. On another screen a small player stays above the tabs: what plays, pause, stop, and a tap back to the story |

- **The categories are the website's**, not the pipeline's five groups:
  Tecnología is one of its own, and so is the weekly Buenas de la semana. Each
  has a colour and an icon, so colour is never the only sign.

  | Sociedad | Cultura | Medio ambiente | Ciencia | Salud | Tecnología | Buenas de la semana |
  |---|---|---|---|---|---|---|
  | `#cf3f25` | `#b72e7e` | `#237d3a` | `#1d6bc0` | `#0b7a70` | `#6546d6` | `#f2a01c` |

  Cultura is golden yellow in `universe/`, too near the app's yellow to be
  told apart. Buenas de la semana was `#ffd21f`, the old frame, and is amber
  since the frame took the brand's yellow (2 Dec).
- **The brand, since 2 Dec** (the author's files): the yellow `#effd2d` and
  black frame the app; the wordmark heads Novedades and the "In" on the
  yellow is the icon (`prototype/brand/`: `logo.png` is the wordmark trimmed
  and at twice its size on screen, `icon-*.png` the "In" cut from its
  transparent square onto the yellow).
- **Five connections at a time, not the whole network**: more made the circles
  too small to tap. Their size comes from the space there is, so they never
  touch, on a short screen either.

**Signing in is a demonstration.** Both buttons open an example profile. It
does not connect to Google and has no field to type in.

## What the app still needs

- **How it is built**, proposed and not decided: an installable web app
  (React, TypeScript, Vite) over the backend's `/map` and `/account` routes.
  It could be packaged for the app stores later, where signing in, which rests
  on a browser cookie, would have to change.
- **Other outlets' checked articles, not now.** On 1 Dec the author first
  decided that stories and checked articles are one list in the app, and
  later that day that **for now the app has only what the site publishes**.
  If they come back: each must say what it is, and it must be decided what
  For you does with a story marked FALSE (`docs/decisions/news-map.md`, "For
  you walks the news").
- **Google sign-in**: not built. It needs an HTTPS address, an OAuth client
  ID, the token checked by the backend and linked to one account, and a
  privacy policy. Deleting an account asks for its password, which an account
  that only uses Google would not have.
- **Bringing a phone's data into an account**: the site does it for follows
  only, not for saved or hidden stories.
- **Following a website category**: For you knows groups, topics and names.
  Other outlets' stories have no website category.
- **Better reasons**: some topics are wrong. "Siesta nórdica" is joined to
  other stories by Nutrición.
- **The whole article to read**: the prototype has each story's words for
  listening (`text/`) and the backend serves a site post's
  (`GET /map/articles/{id}/text`), but a story still opens on the site to be
  read.
- **A voice of its own** (2 Dec: listening was asked for, and built with
  what each phone has). The browser's speech (the Web Speech API) is free and
  needs no server, but how it sounds is the phone's, it stops when the screen
  locks on an iPhone, and nothing shows on the lock screen. Audio files made
  once per story by a voice model running here (Piper, for example, free and
  self-hosted) would sound the same everywhere and play in the background
  with lock-screen controls, at about 1 MB a story to store and serve. Not
  decided.

### How Escuchar works

`index.html`, "Escuchar". What is said is the title, then the post's
paragraphs, without what only the page needs: the reading time (37 of the
206 posts open with "Tiempo estimado de lectura"), a photo's credit, emoji
and bare links. It is said a piece at a time, whole sentences up to 180
characters, since Chrome's voices stop by themselves after some 15 seconds of
one utterance. Pausing cancels and playing says the piece again, as
`pause()` does not hold on Android. A story's words are fetched as it opens,
so the first word is said in the tap itself, which Safari on the iPhone
requires. The voice is the phone's Spanish one (its default, else Spain's,
else any), named under the player; a phone with none reads with the voice it
has, and says so. `check.py` tests it with a stand-in voice and made-up
words: headless Chrome has no voices.

**Resumen and Explicar** (2 Dec) are programmes the same voice says: one
paragraph a story or a connection, cut and said as a story is, each marking
the story it is about, which the screen follows. All they say is in the app
when they start (the openings are asked for as the list is drawn), so they
too start in the tap. A title that quotes someone keeps its quotes as the
inner ones (“ ”).

It has been tried in Chrome, not on a real phone.
