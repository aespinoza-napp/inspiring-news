# The universe's stories by meaning (10 Dec 2026)

The site's 206 posts as the universe shows them, embedded with the pipeline's
own model (`inference/`, `BAAI/bge-m3`) and clustered, to see what the
universe's sectors and its web of shared names leave out. **Local only**: the
deployed universe has no embeddings (`docs/decisions/deployment.md`, "The
universe on the site").

Everything is in **`universe_clusters.ipynb`**, saved with its outputs. In
short: 8 loose subjects (silhouette 0.05) that do not follow the five sectors
(adjusted Rand 0.09); of each story's five nearest by meaning, the universe's
links already hold one and more than three share no name with it.

## Running it

The backend for the map and the posts' words, and `inference/` for the vectors:

```bash
docker compose -f docker/docker-compose.yml --env-file backend/.env up -d --no-deps neo4j backend
cd inference && uv run uvicorn src.main:app --port 8001
cd research && uv sync && uv run jupyter lab universe-clusters/universe_clusters.ipynb
```

Embedding the 206 posts takes about 5 minutes on the laptop's CPU, once:
the vectors are cached in `data/` (ignored by git, being made from the posts'
words, which stay out of this public repository), with the plot and
`clusters.json`.
