// What the universe reads from the backend (src/api/map_routes.py,
// src/api/account_routes.py), decoded once into typed arrays. Copied
// from the newsroom frontend's lib/newsMap.ts rather than shared: two
// separate apps, and this one adds the depth (layout version 2).

export interface Group {
  key: string;
  name: string;
  angle: number;
  span: number;
}

export interface Topic {
  key: string;
  name: string;
  group: string;
  x: number;
  y: number;
}

export interface MapDocument {
  layout: number;
  groups: Group[];
  topics: Topic[];
  count: number;
  sources: string[];
  entities: { k: string; n: string; t: string }[];
  // The WordPress categories and tags, when the map reads the graph with its
  // labels (23 Nov); each story's in `articles.wp`.
  labels?: Label[];
  articles: {
    id: string[];
    title: string[];
    lang: (string | null)[];
    day: (string | null)[];
    src: number[];
    g: number[];
    t: number[][];
    e: number[][];
    v: (string | null)[];
    x: number[];
    y: number[];
    z?: number[];
    approx: (string | null)[];
    // Each story's photo and its thumbnail (20 Nov): an address, or a path
    // under the map ("/images/<file>"); absent from a backend before them.
    img?: (string | null)[];
    thumb?: (string | null)[];
    wp?: number[][];
  };
}

export interface Label {
  n: string;
  k: "category" | "tag";
}

export interface Universe {
  groups: Group[];
  topics: Topic[];
  count: number;
  // x, y, z per story in map units: x and y on the disc, z its depth.
  positions: Float32Array;
  group: Uint8Array;
  ids: string[];
  titles: string[];
  languages: (string | null)[];
  days: (string | null)[];
  sources: string[];
  sourceOf: Uint16Array;
  topicsOf: number[][];
  entitiesOf: number[][];
  entities: { k: string; n: string; t: string }[];
  verdicts: (string | null)[];
  // Each story's photo at about 768 px and at 150, ready for an <img src>.
  images: (string | null)[];
  thumbs: (string | null)[];
  // The WordPress labels and each story's, as indices; empty without them.
  labels: Label[];
  labelsOf: number[][];
  indexOf: Map<string, number>;
}

export const NO_GROUP = 255;

// A photo as the backend names it, as the browser asks for it: a path under
// the map goes through this app's /api/map, like every map route; an
// address on the site as it is. Anything else is no photo.
export function photoUrl(path: string | null | undefined): string | null {
  if (!path) return null;
  if (path.startsWith("/images/")) return `/api/map${path}`;
  return /^https?:\/\//.test(path) ? path : null;
}

export function decode(document: MapDocument): Universe {
  const a = document.articles;
  const count = a.id.length;
  const positions = new Float32Array(count * 3);
  const group = new Uint8Array(count);
  const sourceOf = new Uint16Array(count);
  const indexOf = new Map<string, number>();

  for (let i = 0; i < count; i++) {
    positions[i * 3] = a.x[i];
    positions[i * 3 + 1] = a.y[i];
    positions[i * 3 + 2] = a.z ? a.z[i] : 0;
    group[i] = a.g[i] < 0 ? NO_GROUP : a.g[i];
    sourceOf[i] = a.src[i];
    indexOf.set(a.id[i], i);
  }

  return {
    groups: document.groups,
    topics: document.topics,
    count,
    positions,
    group,
    ids: a.id,
    titles: a.title,
    languages: a.lang,
    days: a.day,
    sources: document.sources,
    sourceOf,
    topicsOf: a.t,
    entitiesOf: a.e,
    entities: document.entities,
    verdicts: a.v,
    images: a.id.map((_, i) => photoUrl(a.img?.[i])),
    thumbs: a.id.map((_, i) => photoUrl(a.thumb?.[i]) ?? photoUrl(a.img?.[i])),
    labels: document.labels ?? [],
    labelsOf: a.id.map((_, i) => a.wp?.[i] ?? []),
    indexOf,
  };
}

export interface Photo {
  src: string;
  // 480 px wide, when the photos were optimised (23 Nov); absent before.
  small?: string | null;
  thumb: string | null;
  // The original, to open the photo; older backends send none.
  full?: string | null;
  alt: string | null;
  caption: string | null;
  featured: boolean;
}

// The article on the web: http(s) only, anything else no link.
export function webUrl(url: string | null | undefined): string | null {
  return url && /^https?:\/\//.test(url) ? url : null;
}

export interface Links {
  id: string;
  title: string;
  // Where to read it (23 Nov): the article on the web, and whether the
  // newsroom's reader page has it too; absent from a backend before them.
  url?: string | null;
  readerPage?: boolean;
  topics: { key: string; name: string; confidence: number }[];
  entities: { key: string; name: string; type: string; articles: number }[];
  // The story's own WordPress labels, when the map reads the graph with
  // MAP_GRAPH_LABELS set (backend news_map/graph_source.py).
  wordpress?: {
    section: string | null;
    categories: string[];
    tags: string[];
    topics: { key: string; name: string }[];
    topicFrom: string | null;
  };
  // The story's photos, the main one first (20 Nov); absent before them.
  photos?: Photo[];
  related: { id: string; title: string; thumb?: string | null; x: number; y: number; score: number; via: { kind: string; via: string; weight: number }[] }[];
}

// A story's own words (2026-12-02): only the site's own posts have them;
// any other story answers 404, since another outlet's body never leaves the
// backend (map_routes.py GET /map/articles/{id}/text).
export interface StoryText {
  id: string;
  title: string;
  url: string | null;
  paragraphs: string[];
  words: number;
  sources: { text: string; url: string | null }[];
}

export interface SearchResult {
  kind: "article" | "entity";
  id?: string;
  key?: string;
  title?: string;
  name?: string;
  articles?: number;
  x: number;
  y: number;
  reason: string;
}

export interface ForYouItem {
  id: string;
  title: string;
  source: string;
  day: string | null;
  score: number;
  parts: Record<string, number>;
  mainPart: string;
  reasons: string[];
}

export interface Interest {
  kind: "group" | "topic" | "entity";
  key: string;
  label: string;
}

// Today in Madrid, YYYY-MM-DD: the backend dates every story by Madrid's day.
export function madridToday(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Madrid", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
}

async function json<T>(response: Response): Promise<T> {
  if (response.status === 429) throw new Error(`Too many requests from here; try again in ${response.headers.get("retry-after") ?? "a moment"} s.`);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `The request failed (${response.status}).`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  universe: () => fetch("/api/map/articles", { cache: "no-cache" }).then((r) => json<MapDocument>(r)).then(decode),
  links: (id: string) => fetch(`/api/map/articles/${id}/links`).then((r) => json<Links>(r)),
  // null when the story has no text of ours: not an error.
  text: (id: string) => fetch(`/api/map/articles/${id}/text`).then((r) => (r.status === 404 ? null : json<StoryText>(r))),
  search: (q: string, semantic: boolean) =>
    fetch(`/api/map/search?q=${encodeURIComponent(q)}&semantic=${semantic}`).then((r) => json<{ results: SearchResult[]; semantic: string }>(r)),
  forYou: (body: unknown) =>
    fetch("/api/map/for-you", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) =>
      json<{ items: ForYouItem[]; weights: Record<string, number>; coldStart: boolean }>(r),
    ),
};

// Reader accounts: same origin, so the session cookie goes with every call.
const OURS = { "X-Requested-With": "inspiring-news" };

export async function account<T>(path: string, body?: unknown, csrf?: string | null): Promise<T | null> {
  const response = await fetch(`/api/account/${path}`, {
    method: body === undefined ? "GET" : "POST",
    cache: "no-store",
    headers: { ...OURS, ...(body !== undefined ? { "Content-Type": "application/json" } : {}), ...(csrf ? { "X-CSRF-Token": csrf } : {}) },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  });
  if (response.status === 204) return null;
  return json<T>(response);
}
