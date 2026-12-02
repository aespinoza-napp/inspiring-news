"""
The mobile prototype's stories.json, its photos in img/ and each story's
words in text/ (neither in git), from the posts the app shows. Not run by
itself:

    ./scripts/update_app.sh

brings the app up to date with the site and calls build() here. Until
2026-12-01 this read the research notebook's files of 17 Nov, so running it
would have put the old stories back. How two stories are joined is a simple
stand-in for GET /map/articles/{id}/links: it exists for this prototype only.
"""
import collections
import json
import os
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent

CAT = {"Sociedad": "sociedad", "Cultura": "cultura", "Medio ambiente": "ambiente", "Ciencia": "ciencia",
       "Salud": "salud", "Tecnología": "tecnologia", "Buenas de la semana": "semana"}

TOPIC = {"education": "Educación", "community": "Comunidad", "employment": "Empleo", "cities": "Ciudades",
         "space": "Espacio", "technology": "Tecnología", "research": "Investigación", "biology": "Biología",
         "climate": "Clima", "nature": "Naturaleza", "energy": "Energía", "sustainability": "Sostenibilidad",
         "food": "Alimentación", "arts": "Arte", "entertainment": "Ocio", "heritage": "Patrimonio",
         "literature": "Literatura", "inspiration": "Inspiración", "medicine": "Medicina",
         "mental_health": "Salud mental", "nutrition": "Nutrición", "fitness": "Ejercicio",
         "public_health": "Salud pública"}

ALIAS = {"Naciones Unidas": "ONU", "Organización Mundial de la Salud": "OMS", "Unión Europea": "UE",
         "La UE": "UE", "EE. UU.": "Estados Unidos", "EE.UU.": "Estados Unidos", "UK": "Reino Unido",
         "Gran Bretaña": "Reino Unido", "Amazonía": "Amazonas"}

# Outlets, journals and platforms (sources, not subjects), and names too vague to join two stories.
SKIP = {"BBC", "Infobae", "The Guardian", "Science", "Nature", "Plataforma Editorial", "World Economic Forum",
        "ONG", "ONGs", "Mundial", "Guerra Civil", "Francisco", "Reuters", "El País", "CNN",
        "National Geographic", "Instagram", "TikTok", "YouTube", "Euronews", "Good News Network",
        "The New York Times", "Forbes", "EFE", "Europa Press", "Twitter", "Facebook", "WhatsApp", "Google",
        "Tierra", "UCI", "King", "Davis", "América", "Georgia", "NPR", "PLOS ONE", "ResearchGate",
        "Positive News", "Nature Human Behaviour", "Science Advances", "Journal of Media Psychology", "TED",
        "Airbnb", "American Psychological Association", "Nariño", "FDA", "Microsoft", "MIT"}


# The prototype's photo: the 768 px WebP copy, else what the site has.
SIZES = ("medium_large_webp", "medium_large", "full")


def paragraphs(text):
    """A post's text as the site wrote it, a paragraph at a time: blank lines part them."""

    return [" ".join(part.split()) for part in (text or "").split("\n\n") if part.strip()]


def build(articles, entities, manifest, images, out=OUT):
    """
    stories.json, img/ and text/ in `out`; how many stories. `articles` are
    dicts of url, title, section, published, words, topics (ours, best
    first) and text (the post's), `entities` of url, name and kind,
    `manifest` the photos' posts by url and `images` their folder. Only a
    story in one of the categories and with a WebP photo is kept. Nothing
    changes when none is left.

    text/<id>.json is a story's words, {"p": [paragraph, ...]}, read when the
    reader asks to hear it (2026-12-02). Out of git like the photos: the
    repository is public, and the posts are the site's.
    """
    images, out = Path(images), Path(out)

    def photo(url):
        for image in (manifest.get(url) or {}).get("images", []):
            files = image.get("files") or {}
            for size in SIZES:
                name = files.get(size)
                if image.get("featured") and name and name.endswith(".webp") and (images / name).is_file():
                    return name

    S = sorted((a for a in articles if a["section"] in CAT and photo(a["url"])), key=lambda a: (a["published"], a["url"]), reverse=True)
    if not S:
        raise ValueError(f"no story has a photo in {images}: the prototype was left as it is")
    index = {a["url"]: i for i, a in enumerate(S)}

    mentions = collections.defaultdict(set)
    for e in entities:
        name = ALIAS.get(e["name"].strip(), e["name"].strip())
        if e["url"] in index and name not in SKIP and e["kind"] in ("places", "people", "organisations", "events", "products"):
            mentions[name].add(index[e["url"]])
    shared = {n: v for n, v in mentions.items() if 2 <= len(v) <= 15}

    names = collections.defaultdict(list)
    for n, v in shared.items():
        for i in v:
            names[i].append(n)

    topics = [[t for t in a["topics"] if t in TOPIC][:3] for a in S]
    often = collections.Counter(t for ts in topics for t in ts)

    # Whole, then put in place: the prototype may be open meanwhile.
    fresh = out / "img.part"
    shutil.rmtree(fresh, ignore_errors=True)
    fresh.mkdir(parents=True)
    words = out / "text.part"
    shutil.rmtree(words, ignore_errors=True)
    words.mkdir(parents=True)

    rows = []
    for i, a in enumerate(S):
        found, fallback = [], []
        for j, b in enumerate(S):
            if i == j:
                continue
            both = sorted((n for n in names[i] if j in shared[n]), key=lambda n: (len(shared[n]), n))
            same = sorted((t for t in topics[i] if t in topics[j]), key=lambda t: (often[t], t))
            section = a["section"] == b["section"]
            # A name shared by stories about different things is often a passing mention.
            by_name = sum(2 / len(shared[n]) for n in both) * (1 if same or section else 0.45)
            score = by_name + sum(6 / often[t] for t in same) + (0.12 if section else 0)
            if "Buenas de la semana" in (a["section"], b["section"]):
                score *= 0.5
            # The reason shown is the part that counts most.
            if both and by_name >= sum(6 / often[t] for t in same):
                found.append((score, j, "n", both[0]))
            elif same:
                found.append((score, j, "t", TOPIC[same[0]]))
            elif both:
                found.append((score, j, "n", both[0]))
            elif section:
                fallback.append((0.1, j, "c", a["section"]))
        found.sort(key=lambda x: (-x[0], x[1]))
        chosen, per = [], collections.Counter()
        for item in found + fallback:
            section = S[item[1]]["section"]
            if per[section] < 3 or (item[2] == "c" and len(chosen) < 4):
                per[section] += 1
                chosen.append(item)
            if len(chosen) == 6:
                break
        name = f"{i}.webp"
        shutil.copyfile(images / photo(a["url"]), fresh / name)
        if paragraphs(a.get("text")):
            (words / f"{i}.json").write_text(json.dumps({"p": paragraphs(a["text"])}, ensure_ascii=False, separators=(",", ":")),
                                             encoding="utf-8")
        rows.append({"id": i, "t": " ".join(a["title"].split()), "c": CAT[a["section"]], "d": a["published"][:10],
                     "m": max(1, round(int(a["words"]) / 200)), "u": a["url"], "p": name,
                     "n": sorted(names[i], key=lambda n: (-len(shared[n]), n))[:8],
                     "r": [[j, kind, label, round(score, 2)] for score, j, kind, label in chosen]})

    partial = out / "stories.json.part"
    partial.write_text(
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n", encoding="utf-8")
    shutil.rmtree(out / "img", ignore_errors=True)
    os.replace(fresh, out / "img")
    shutil.rmtree(out / "text", ignore_errors=True)
    os.replace(words, out / "text")
    os.replace(partial, out / "stories.json")
    return len(rows)


if __name__ == "__main__":
    sys.exit("Run ./scripts/update_app.sh: it reads the site's posts and builds the prototype from them.")
