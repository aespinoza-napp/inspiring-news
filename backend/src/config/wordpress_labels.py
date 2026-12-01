"""
The site's own labels (its WordPress sections, categories and tags) and the
topics of ours they point to, so that a new post has them as soon as it is
brought in (services/imports/site_sync.py).

The mapping is the research notebook's (research/wordpress-import/
wordpress_import.ipynb, section 4), written down there on 2026-11-17 for the
187 posts of the 3 Nov export. A test holds this to the labels that notebook
committed. A tag that is not here points to no topic; a post with none of
these tags takes its categories' topic, the one most often first among the
posts of each.
"""

from __future__ import annotations

from collections import Counter
from urllib.parse import urlsplit

CATEGORY_NAMES: dict[str, str] = {
    "CIENCIA": "Ciencia", "TECNOLOGÍA": "Tecnología", "SALUD": "Salud", "MEDIO AMBIENTE": "Medio ambiente",
    "SOCIEDAD": "Sociedad", "CULTURA": "Cultura", "BUENAS DE LA SEMANA": "Buenas de la semana",
    "Sin categoría": "Sin categoría",
}

# A post's section is the first part of its address.
SECTION_NAMES: dict[str, str] = {
    "ciencia": "Ciencia", "tecnologia": "Tecnología", "salud": "Salud", "medio-ambiente": "Medio ambiente",
    "sociedad": "Sociedad", "cultura": "Cultura", "buenas-de-la-semana": "Buenas de la semana",
    "sin-categoria": "Sin categoría",
}

CATEGORY_TOPICS: dict[str, str] = {
    "Ciencia": "biology", "Tecnología": "technology", "Salud": "medicine", "Medio ambiente": "nature",
    "Sociedad": "community", "Cultura": "entertainment",
}

_TOPIC_TAGS: dict[str, tuple[str, ...]] = {
    # society
    "community": (
        "Sociedad", "Comunidad", "Solidaridad", "Innovación social", "Activismo", "Voluntario", "Voluntarios",
        "Mujeres", "Sororidad", "Personas mayores", "Bomberos",
    ),
    "cities": ("Barrios", "Vivienda social"),
    "employment": ("Emprendimiento", "Productividad"),
    "education": ("Talleres", "Tutoriales"),
    # science
    "research": (
        "Ciencia", "Investigación", "Estudio", "Ciencia ciudadana", "Premios Nobel", "Geología", "Fósiles",
    ),
    "technology": ("Tecnología", "Inteligencia Artificial", "IA", "Innovación", "Innovacion", "Móvil"),
    "space": ("Luna", "NASA", "Artemis", "Astronomia", "Astrounautas", "Espacio", "Exploración espacial"),
    # environment
    "sustainability": (
        "Medio ambiente", "Sostenibilidad", "Reciclaje", "Basura", "Vertedero", "Moda sostenible", "Agua",
    ),
    "nature": (
        "Animales", "Biodiversidad", "Océanos", "Conservación marina", "Ecosistema", "Naturaleza", "Conservación",
        "Flores", "Parques", "iNaturalist", "David Attenborough", "Planeta Tierra",
    ),
    "climate": ("Emisiones CO2",),
    "energy": ("Combustibles fósiles", "Batería"),
    "food": ("Carne",),
    # culture
    "arts": (
        "Arte", "Cultura", "Moda", "Diseño", "Arquitectura", "Le Corbusier", "perriand", "Cerámica", "Artistas",
        "Exposición", "Baile", "Música",
    ),
    "entertainment": (
        "Cine", "Disney", "Pixar", "Hannah Montana", "Televisión", "Olivia Rodrigo", "memes",
    ),
    "literature": (
        "Libros", "Literatura", "Poesía", "Jane Austen", "Sant Jordi", "Ciencia ficción", "Project Hail Mary",
    ),
    "heritage": ("Museo", "Historia", "Tradición", "Fiestas populares", "Mitología", "Gaudí"),
    "inspiration": ("Superación", "Reto", "Buenas noticias"),
    # health
    "medicine": (
        "Medicina", "Cáncer infantil", "ELA", "Enfermedades", "Hospital", "Hospital del Mar", "Humanizacion UCI",
        "Transplantes", "Piel de mariposa",
    ),
    "mental_health": (
        "Salud mental", "Psicología", "Bienestar", "Bienestar emocional", "Ansiedad", "Mindfulness", "Soledad",
        "Doomscrolling", "JOMO",
    ),
    "nutrition": ("Salud intestinal", "Microbioma", "Nutrición", "Alimentación"),
    "fitness": ("Deporte", "Deportes", "Maratón", "Hábitos saludables"),
    "public_health": ("Salud", "Sanidad"),
}

TAG_TOPICS: dict[str, str] = {tag: topic for topic, tags in _TOPIC_TAGS.items() for tag in tags}


def section_of(url: str) -> str | None:
    return SECTION_NAMES.get(urlsplit(url).path.strip("/").split("/")[0])


def labels_of(url: str, categories: list[str], tags: list[str]) -> dict:
    """
    A post's labels as the map reads them (news_map/graph_source.py).
    `closest_topic` is the site's: it places the story only when our
    classifier gave it no topic.
    """

    named = [CATEGORY_NAMES.get(category, category) for category in categories]

    # The most named first; a tie keeps the tags' order.
    from_tags = [topic for topic, _ in Counter(TAG_TOPICS[tag] for tag in tags if tag in TAG_TOPICS).most_common()]
    topics = from_tags or list(dict.fromkeys(CATEGORY_TOPICS[name] for name in named if name in CATEGORY_TOPICS))

    return {
        "section": section_of(url),
        "categories": named,
        "tags": list(tags),
        "topics_wordpress": topics,
        "closest_topic": topics[0] if topics else None,
    }
