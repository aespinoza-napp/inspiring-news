"""
The mobile prototype's stories.json, and its photos in img/ (not in git).

    python3 mobile/prototype/build_stories.py

From research/wordpress-import/data and the import's downloaded photos
(scripts/wordpress_images.py). How two stories are joined is a simple
stand-in for GET /map/articles/{id}/links: it exists for this prototype only.
"""
import collections
import csv
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
out = str(Path(__file__).resolve().parent)
D = f"{ROOT}/research/wordpress-import/data/"
I = f"{ROOT}/backend/data/imports/inspiringnews.WordPress.2026-11-17/images/"

# Only stories with a photo are kept: without the photos the list would be written empty.
if not os.path.exists(I + "manifest.json"):
    sys.exit(f"no photos in {I}: download them first (scripts/wordpress_images.py); stories.json left as it is")

shutil.rmtree(out + "/img", ignore_errors=True)
os.makedirs(out + "/img")

A = list(csv.DictReader(open(D + "articles.csv", encoding="utf-8")))
E = list(csv.DictReader(open(D + "entities.csv", encoding="utf-8")))
M = json.load(open(I + "manifest.json", encoding="utf-8"))["posts"]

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


def photo(url):
    for image in (M.get(url) or {}).get("images", []):
        files = image.get("files") or {}
        name = files.get("medium_large") or files.get("full")
        if image.get("featured") and name and os.path.exists(I + name):
            return name


S = sorted((a for a in A if a["section"] in CAT and photo(a["url"])), key=lambda a: a["published"], reverse=True)
index = {a["url"]: i for i, a in enumerate(S)}

mentions = collections.defaultdict(set)
for e in E:
    name = ALIAS.get(e["name"].strip(), e["name"].strip())
    if e["url"] in index and name not in SKIP and e["kind"] in ("places", "people", "organisations", "events", "products"):
        mentions[name].add(index[e["url"]])
shared = {n: v for n, v in mentions.items() if 2 <= len(v) <= 15}

names = collections.defaultdict(list)
for n, v in shared.items():
    for i in v:
        names[i].append(n)

topics = [[t.strip() for t in a["topics_classifier"].split(";") if t.strip()][:3] for a in S]
often = collections.Counter(t for ts in topics for t in ts)

rows = []
for i, a in enumerate(S):
    found, fallback = [], []
    for j, b in enumerate(S):
        if i == j:
            continue
        both = sorted((n for n in names[i] if j in shared[n]), key=lambda n: (len(shared[n]), n))
        same = sorted((t for t in topics[i] if t in topics[j]), key=lambda t: often[t])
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
    source = photo(a["url"])
    assert source.endswith(".webp"), source
    name = f"{i}.webp"
    shutil.copyfile(I + source, f"{out}/img/{name}")
    rows.append({"id": i, "t": " ".join(a["title"].split()), "c": CAT[a["section"]], "d": a["published"][:10],
                 "m": max(1, round(int(a["words"]) / 200)), "u": a["url"], "p": name,
                 "n": sorted(names[i], key=lambda n: (-len(shared[n]), n))[:8],
                 "r": [[j, kind, label, round(score, 2)] for score, j, kind, label in chosen]})

with open(out + "/stories.json", "w", encoding="utf-8") as f:
    f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n")

print("stories", len(rows), dict(collections.Counter(r["c"] for r in rows)))
print("links per story", dict(sorted(collections.Counter(len(r["r"]) for r in rows).items())),
      "| reasons", dict(collections.Counter(x[1] for r in rows for x in r["r"])))
print("stories.json KB", os.path.getsize(out + "/stories.json") // 1024, "| photos", len(os.listdir(out + "/img")))
