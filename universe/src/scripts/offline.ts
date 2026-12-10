// The universe's search and For you, answered in the reader's browser
// (2026-12-10; docs/decisions/deployment.md, "The universe on the site").
//
// Served as plain files from the site itself, the universe has no backend
// to ask. Both answers come from what the map index holds in memory and
// nothing else, so they are ported here, line for line, from
// backend/src/services/news_map/search.py, for_you.py and walk.py, and read
// the backend's own document of what they read (news_map/offline.py,
// exported as data/search.json). Reading the graph there are no embeddings:
// the search is by name and word, and For you has no "meaning" part, on the
// backend too.
//
// "Line for line" includes the arithmetic: Python's round() (half to even,
// on the exact binary value), Python's sum() of floats (Neumaier's
// compensated sum, since 3.12) and numpy's pairwise sum, so a score comes
// out the same to the last digit shown and the order with it. Held to the
// backend by backend/tests/services/news_map/test_offline.py, which runs
// this file under Node against the Python.
//
// No imports: Node runs it as it is (type stripping), for that test.

export const OFFLINE_VERSION = 1;

export interface OfflineArticle {
  id: string;
  title: string;
  // The title folded and split, as search.py folds it.
  words: string[];
  x: number;
  y: number;
  sortAt: number;
  day: string | null;
  source: string;
  verdict: string | null;
  group: string | null;
  topics: [string, number][];
  entities: number[];
  claims: number[];
  evidence: number[];
}

export interface OfflineDocument {
  offline: number;
  articles: OfflineArticle[];
  // key, name, type, the name folded
  entities: [string, string, string, string][];
  // each name (an index into entities) with its stories (indices into articles)
  mentions: [number, number[]][];
  topicNames: Record<string, string>;
  groupNames: Record<string, string>;
  groupOf: Record<string, string>;
  topicTerms: [string, string, boolean][];
  search: { maxQuery: number; maxEntities: number; maxArticles: number; trigramFloor: number };
  forYou: {
    weights: Record<string, number>;
    walked: string[];
    restart: number;
    divided: boolean;
    strengths: Record<string, number>;
    settled: number;
    maxSteps: number;
    topicFullConfidence: number;
    groupShare: number;
    freshnessHalfLifeDays: number;
    diversityWindow: number;
    maxFromAFollowedTopic: number;
    maxFromAnotherTopic: number;
    sameOutletSeconds: number;
    notInterestedFloor: number;
  };
}

// ---- Python's arithmetic ------------------------------------------------

// round(x, digits): the exact binary value, rounded half to even.
export function pyRound(x: number, digits: number): number {
  if (!Number.isFinite(x) || x === 0) return x;
  const [whole, fraction] = Math.abs(x).toFixed(100).split(".");
  const kept = BigInt(whole + fraction.slice(0, digits));
  const rest = fraction.slice(digits);
  const odd = kept % BigInt(2) === BigInt(1);
  const up = rest[0] > "5" || (rest[0] === "5" && (/[1-9]/.test(rest.slice(1)) || odd));
  const digitsText = (up ? kept + BigInt(1) : kept).toString().padStart(digits + 1, "0");
  const value = Number(`${digitsText.slice(0, digitsText.length - digits)}.${digitsText.slice(digitsText.length - digits)}`);
  return x < 0 ? -value : value;
}

// sum() of floats: CPython's compensated sum (Neumaier), started at the first.
export function pySum(values: Iterable<number>): number {
  let started = false;
  let total = 0;
  let c = 0;
  for (const x of values) {
    if (!started) {
      total = 0 + x;
      started = true;
      continue;
    }
    const t = total + x;
    if (Math.abs(total) >= Math.abs(x)) c += total - t + x;
    else c += x - t + total;
    total = t;
  }
  if (c !== 0 && Number.isFinite(c)) total += c;
  return total;
}

// ndarray.sum() of float64: numpy's pairwise sum.
function pairwise(a: ArrayLike<number>, start: number, n: number): number {
  if (n < 8) {
    let res = -0.0;
    for (let i = 0; i < n; i++) res += a[start + i];
    return res;
  }
  if (n <= 128) {
    const r = [a[start], a[start + 1], a[start + 2], a[start + 3], a[start + 4], a[start + 5], a[start + 6], a[start + 7]];
    let i = 8;
    for (; i < n - (n % 8); i += 8) for (let j = 0; j < 8; j++) r[j] += a[start + i + j];
    let res = r[0] + r[1] + (r[2] + r[3]) + (r[4] + r[5] + (r[6] + r[7]));
    for (; i < n; i++) res += a[start + i];
    return res;
  }
  let half = Math.floor(n / 2);
  half -= half % 8;
  return pairwise(a, start, half) + pairwise(a, start + half, n - half);
}

export function npSum(a: ArrayLike<number>): number {
  return 0.0 + pairwise(a, 0, a.length);
}

// np.bincount(of, weights=values, minlength=count), as floats.
function bincount(of: ArrayLike<number>, values: ArrayLike<number>, count: number): Float64Array {
  const out = new Float64Array(count);
  for (let i = 0; i < of.length; i++) out[of[i]] += values[i];
  return out;
}

// Python's comparison of two strings: by code point.
function compareText(a: string, b: string): number {
  if (a === b) return 0;
  const x = Array.from(a);
  const y = Array.from(b);
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    if (x[i] !== y[i]) return x[i].codePointAt(0)! - y[i].codePointAt(0)!;
  }
  return x.length - y.length;
}

const length = (text: string) => Array.from(text).length;

// ---- search.py ----------------------------------------------------------

// Lower case, no accents, punctuation as space, single spaces.
export function fold(text: string): string {
  const plain = (text || "").normalize("NFKD").replace(/\p{Mn}/gu, "").toLowerCase().replace(/ß/g, "ss").replace(/ς/g, "σ");
  return plain
    .replace(/[^\p{L}\p{N}_\s]/gu, " ")
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
}

function trigrams(text: string): Set<string> {
  const padded = Array.from(`  ${text} `);
  const found = new Set<string>();
  for (let i = 0; i < padded.length - 2; i++) found.add(padded[i] + padded[i + 1] + padded[i + 2]);
  return found;
}

function similarity(a: string, b: string): number {
  const x = trigrams(a);
  const y = trigrams(b);
  if (!x.size || !y.size) return 0;
  let both = 0;
  for (const gram of x) if (y.has(gram)) both++;
  return both / (x.size + y.size - both);
}

export interface OfflineResult {
  kind: "article" | "entity";
  id?: string;
  key?: string;
  title?: string;
  name?: string;
  type?: string;
  articles?: number;
  x: number;
  y: number;
  score?: number;
  reason: string;
}

function articleRow(article: OfflineArticle, reason: string): OfflineResult {
  return { kind: "article", id: article.id, title: article.title, x: pyRound(article.x, 4), y: pyRound(article.y, 4), reason };
}

function byName(doc: OfflineDocument, folded: string): OfflineResult[] {
  const scored: [number, number, string, number, number[]][] = [];

  for (const [e, ids] of doc.mentions) {
    const [, name, , foldedName] = doc.entities[e];
    const words = foldedName ? foldedName.split(" ") : [];
    let score: number;
    if (foldedName === folded) score = 1.0;
    else if (foldedName.startsWith(folded) || words.some((word) => word.startsWith(folded)) || ` ${foldedName}`.includes(` ${folded}`)) score = 0.9;
    else {
      score = similarity(foldedName, folded);
      if (score < doc.search.trigramFloor) continue;
    }
    scored.push([score, -ids.length, name, e, ids]);
  }

  scored.sort((a, b) => b[0] - a[0] || a[1] - b[1] || compareText(a[2], b[2]));

  const rows: OfflineResult[] = [];

  for (const [score, , , e, ids] of scored.slice(0, doc.search.maxEntities)) {
    const placed = ids.map((i) => doc.articles[i]).filter(Boolean);
    if (!placed.length) continue;
    const [key, name, type] = doc.entities[e];
    rows.push({
      kind: "entity",
      key,
      name,
      type,
      articles: placed.length,
      x: pyRound(pySum(placed.map((a) => a.x)) / placed.length, 4),
      y: pyRound(pySum(placed.map((a) => a.y)) / placed.length, 4),
      score: pyRound(score, 3),
      reason: score >= 0.9 ? "the name" : "a similar name",
    });
  }

  return rows;
}

function byWord(doc: OfflineDocument, folded: string): OfflineResult[] {
  const tokens = folded.split(" ").filter((token) => length(token) >= 2);
  const topics = new Set<string>();

  for (const [term, key, stem] of doc.topicTerms) {
    if ((stem ? folded.startsWith(term) : term === folded) || (!stem && length(term) > 3 && tokens.includes(term))) topics.add(key);
  }

  const scored: [number, number, OfflineArticle, string][] = [];

  for (const article of doc.articles) {
    const inTitle = tokens.length > 0 && tokens.every((token) => article.words.some((word) => word.startsWith(token)));
    const onTopic = article.topics.map(([key]) => key).filter((key) => topics.has(key));
    if (inTitle) scored.push([2, article.sortAt, article, "in the title"]);
    else if (onTopic.length) scored.push([1, article.sortAt, article, `about ${doc.topicNames[onTopic[0]]}`]);
  }

  scored.sort((a, b) => b[0] - a[0] || b[1] - a[1] || compareText(a[2].id, b[2].id));

  return scored.slice(0, doc.search.maxArticles).map(([, , article, reason]) => articleRow(article, reason));
}

export function search(doc: OfflineDocument, query: string): { query: string; results: OfflineResult[]; semantic: string } {
  if (length(query) > doc.search.maxQuery) throw new Error(`A search is at most ${doc.search.maxQuery} characters.`);
  const folded = fold(query);
  if (!folded) return { query, results: [], semantic: "skipped" };
  return { query, results: [...byName(doc, folded), ...byWord(doc, folded)], semantic: "skipped" };
}

// ---- walk.py --------------------------------------------------------------

interface Connection {
  kind: string;
  key: string;
}

interface Built {
  ids: string[];
  at: Map<string, number>;
  connections: Connection[];
  story: Int32Array;
  connection: Int32Array;
  leave: Float64Array;
  enter: Float64Array;
  first: Int32Array;
  unconnected: boolean[];
  everywhere: Map<number, Float64Array>;
}

function* connectionsOf(doc: OfflineDocument, article: OfflineArticle): Generator<[Connection, number]> {
  for (const claim of article.claims) yield [{ kind: "claim", key: String(claim) }, 1.0];
  for (const page of article.evidence) yield [{ kind: "evidence", key: String(page) }, 1.0];
  for (const key of new Set(article.entities.map((e) => doc.entities[e][0]))) yield [{ kind: "entity", key }, 1.0];
  for (const [key, confidence] of article.topics) {
    // A topic at confidence 0 was worked out from the site's own labels: it places, it connects nothing.
    const share = Math.min(1.0, confidence / doc.forYou.topicFullConfidence);
    if (share > 0) yield [{ kind: "topic", key }, share];
  }
}

const built = new WeakMap<OfflineDocument, Built>();

function walkOf(doc: OfflineDocument): Built {
  const found = built.get(doc);
  if (found) return found;

  const sharing = new Map<string, { connection: Connection; members: [number, number, number][] }>();

  doc.articles.forEach((article, i) => {
    let place = 0;
    for (const [connection, share] of connectionsOf(doc, article)) {
      const key = `${connection.kind}\u0000${connection.key}`;
      if (!sharing.has(key)) sharing.set(key, { connection, members: [] });
      sharing.get(key)!.members.push([i, place, share]);
      place++;
    }
  });

  const rows: [number, number, number, number, number][] = [];
  const connections: Connection[] = [];

  for (const { connection, members } of sharing.values()) {
    if (members.length < 2) continue;
    const total = pySum(members.map(([, , share]) => share));
    for (const [i, place, share] of members) rows.push([i, place, connections.length, doc.forYou.strengths[connection.kind] * share, share / total]);
    connections.push(connection);
  }

  rows.sort((a, b) => a[0] - b[0] || a[1] - b[1]);

  const count = doc.articles.length;
  const story = Int32Array.from(rows, (row) => row[0]);
  const strength = Float64Array.from(rows, (row) => row[3]);
  const out = bincount(story, strength, count);
  const first = new Int32Array(count + 1);
  for (let i = 0, entry = 0; i <= count; i++) {
    while (entry < story.length && story[entry] < i) entry++;
    first[i] = entry;
  }

  const result: Built = {
    ids: doc.articles.map((article) => article.id),
    at: new Map(doc.articles.map((article, i) => [article.id, i])),
    connections,
    story,
    connection: Int32Array.from(rows, (row) => row[2]),
    leave: Float64Array.from(rows, (row, k) => strength[k] / out[row[0]]),
    enter: Float64Array.from(rows, (row) => row[4]),
    first,
    unconnected: Array.from(out, (value) => value === 0.0),
    everywhere: new Map(),
  };

  built.set(doc, result);
  return result;
}

function into(walk: Built, now: Float64Array): Float64Array {
  const values = new Float64Array(walk.story.length);
  for (let k = 0; k < values.length; k++) values[k] = now[walk.story[k]] * walk.leave[k];
  return bincount(walk.connection, values, walk.connections.length);
}

function settle(doc: OfflineDocument, walk: Built, origin: Float64Array, restart: number): Float64Array {
  let now = Float64Array.from(origin);

  for (let step = 0; step < doc.forYou.maxSteps; step++) {
    const flows = into(walk, now);
    const values = new Float64Array(walk.story.length);
    for (let k = 0; k < values.length; k++) values[k] = flows[walk.connection[k]] * walk.enter[k];
    const moved = bincount(walk.story, values, walk.ids.length);

    // From a story that shares nothing, the walk starts again.
    const stuck = npSum(Float64Array.from(walk.unconnected.flatMap((alone, i) => (alone ? [now[i]] : []))));
    for (let i = 0; i < moved.length; i++) moved[i] += stuck * origin[i];

    const following = new Float64Array(moved.length);
    const change = new Float64Array(moved.length);
    for (let i = 0; i < moved.length; i++) {
      following[i] = restart * origin[i] + (1.0 - restart) * moved[i];
      change[i] = Math.abs(following[i] - now[i]);
    }

    now = following;
    if (npSum(change) < doc.forYou.settled) break;
  }

  return now;
}

class Visits {
  readonly walk: Built;
  readonly origin: Float64Array;
  readonly now: Float64Array;
  readonly flows: Float64Array;

  constructor(walk: Built, origin: Float64Array, now: Float64Array) {
    this.walk = walk;
    this.origin = origin;
    this.now = now;
    this.flows = into(walk, now);
  }

  value(i: number): number {
    return this.now[i];
  }

  // The connection that brings the walk to a story most often, and whether a story it starts from shares it.
  through(articleId: string): [Connection, boolean] | null {
    const walk = this.walk;
    const i = walk.at.get(articleId);
    if (i === undefined) return null;

    let best = -1;
    let bestValue = 0.0;

    for (let entry = walk.first[i]; entry < walk.first[i + 1]; entry++) {
      const c = walk.connection[entry];
      const value = (this.flows[c] - this.now[i] * walk.leave[entry]) * walk.enter[entry];
      if (value > bestValue + 1e-15) {
        best = c;
        bestValue = value;
      }
    }

    if (best < 0) return null;

    let shared = false;
    for (let k = 0; k < walk.connection.length; k++) {
      if (walk.connection[k] === best && walk.story[k] !== i && this.origin[walk.story[k]] > 0) shared = true;
    }

    return [walk.connections[best], shared];
  }
}

function run(doc: OfflineDocument, starts: Map<string, number>, restart: number): Visits | null {
  const walk = walkOf(doc);
  const origin = new Float64Array(walk.ids.length);

  for (const [articleId, share] of starts) {
    const i = walk.at.get(articleId);
    if (i !== undefined && share > 0) origin[i] += share;
  }

  const total = npSum(origin);
  if (!total) return null;

  const normalised = Float64Array.from(origin, (value) => value / total);
  return new Visits(walk, normalised, settle(doc, walk, normalised, restart));
}

function everywhere(doc: OfflineDocument, restart: number): Float64Array {
  const walk = walkOf(doc);
  if (!walk.everywhere.has(restart)) {
    const origin = new Float64Array(walk.ids.length).fill(1.0 / Math.max(1, walk.ids.length));
    walk.everywhere.set(restart, settle(doc, walk, origin, restart));
  }
  return walk.everywhere.get(restart)!;
}

// ---- for_you.py -------------------------------------------------------------

export interface ForYouRequest {
  interests?: { kind: string; key: string }[];
  saved?: string[];
  hidden?: string[];
  factors?: Record<string, number>;
  limit?: number;
}

interface Profile {
  groups: Set<string>;
  topics: Set<string>;
  entities: Set<string>;
  saved: Set<string>;
  hidden: Set<string>;
  factors: Record<string, number>;
}

function profileOf(body: ForYouRequest): Profile {
  const profile: Profile = {
    groups: new Set(),
    topics: new Set(),
    entities: new Set(),
    saved: new Set(body.saved ?? []),
    hidden: new Set(body.hidden ?? []),
    factors: { ...(body.factors ?? {}) },
  };
  for (const item of body.interests ?? []) {
    if (item.kind === "group") profile.groups.add(item.key);
    else if (item.kind === "topic") profile.topics.add(item.key);
    else if (item.kind === "entity") profile.entities.add(item.key);
  }
  return profile;
}

function readerWeights(doc: OfflineDocument, factors: Record<string, number>): Record<string, number> {
  const scaled: Record<string, number> = {};
  for (const [part, weight] of Object.entries(doc.forYou.weights)) {
    scaled[part] = weight * Math.min(1.0, Math.max(doc.forYou.notInterestedFloor, Number(factors[part] ?? 1.0)));
  }
  const total = pySum(Object.values(scaled));
  return Object.fromEntries(Object.entries(scaled).map(([part, value]) => [part, value / total]));
}

function ageDays(day: string | null, today: string): number | null {
  if (!day || !/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const at = (text: string) => Date.UTC(Number(text.slice(0, 4)), Number(text.slice(5, 7)) - 1, Number(text.slice(8, 10)));
  const then = at(day);
  if (Number.isNaN(then) || new Date(then).toISOString().slice(0, 10) !== day) return null;
  return Math.max(0, Math.round((at(today) - then) / 86_400_000));
}

function topicMatch(doc: OfflineDocument, article: OfflineArticle, profile: Profile): number {
  let value = 0.0;
  for (const [key, confidence] of article.topics) {
    if (profile.topics.has(key)) value = Math.max(value, Math.min(1.0, confidence / doc.forYou.topicFullConfidence));
  }
  return value === 0.0 && article.group !== null && profile.groups.has(article.group) ? doc.forYou.groupShare : value;
}

function startsOf(doc: OfflineDocument, profile: Profile): Record<string, Map<string, number>> {
  const starts: Record<string, Map<string, number>> = { topic: new Map(), entity: new Map(), nearness: new Map() };

  for (const article of doc.articles) {
    if (profile.hidden.has(article.id)) continue;
    const value = topicMatch(doc, article, profile);
    if (value > 0) starts.topic.set(article.id, value);
    if (profile.saved.has(article.id)) starts.nearness.set(article.id, 1.0);
  }

  // Each followed name has the same share, split among its stories.
  for (const [e, ids] of doc.mentions) {
    if (!profile.entities.has(doc.entities[e][0])) continue;
    for (const i of ids) {
      const articleId = doc.articles[i].id;
      if (!profile.hidden.has(articleId)) starts.entity.set(articleId, (starts.entity.get(articleId) ?? 0.0) + 1.0 / ids.length);
    }
  }

  return starts;
}

function asPart(doc: OfflineDocument, visits: Visits | null, offered: Set<string>, restart: number, divided: boolean): Map<string, number> {
  const values = new Map<string, number>();
  if (visits === null) return values;

  const anywhere = divided ? everywhere(doc, restart) : null;
  visits.walk.ids.forEach((articleId, i) => {
    if (offered.has(articleId)) values.set(articleId, anywhere ? visits.value(i) / anywhere[i] : visits.value(i));
  });

  let most = 0.0;
  for (const value of values.values()) if (value > most) most = value;
  if (!(most > 0)) return new Map();

  return new Map([...values].map(([articleId, value]) => [articleId, value / most]));
}

type Row = [number, OfflineArticle, Record<string, number>, string[]];

function nameOf(doc: OfflineDocument, connection: Connection): string {
  if (connection.kind === "entity") return doc.entities.find(([key]) => key === connection.key)?.[1] ?? connection.key;
  if (connection.kind === "topic") return doc.topicNames[connection.key];
  return connection.kind === "claim" ? "a claim they share" : "a page both were checked against";
}

function sharedWith(doc: OfflineDocument, connection: Connection): string {
  if (connection.kind === "entity") return `names ${nameOf(doc, connection)}, like a story you saved`;
  if (connection.kind === "topic") return `about ${nameOf(doc, connection)}, like a story you saved`;
  if (connection.kind === "claim") return "makes the same claim as a story you saved";
  return "checked against the same page as a story you saved";
}

function reasonsOf(doc: OfflineDocument, runs: Map<string, Visits | null>, article: OfflineArticle, shown: Record<string, number>, direct: string[]): string[] {
  const reasons = [...direct];
  const saved = runs.get("nearness");
  const found = saved ? saved.through(article.id) : null;

  if (found && found[1]) reasons.push(sharedWith(doc, found[0]));

  if (!reasons.length) {
    // The walk that counts most for it. Freshness is not one.
    let part: string | null = null;
    for (const [name, visits] of runs) if (visits && (part === null || shown[name] > shown[part])) part = name;
    const reached = part !== null && shown[part] > 0 ? runs.get(part)!.through(article.id) : null;
    if (reached) reasons.push(`linked to ${part === "nearness" ? "stories you saved" : "what you follow"} through ${nameOf(doc, reached[0])}`);
  }

  const unique = [...new Set(reasons)];
  return unique.length ? unique : shown.freshness > 0 ? ["new"] : [];
}

function varied(doc: OfflineDocument, rows: Row[], profile: Profile, limit: number): Row[] {
  const config = doc.forYou;
  const chosen: Row[] = [];
  const perTopic = new Map<string, number>();
  const byOutlet = new Map<string, number[]>();
  const held: Row[] = [];
  const mainTopic = (article: OfflineArticle) => (article.topics.length ? article.topics[0][0] : null);

  const crowded = (article: OfflineArticle) => (byOutlet.get(article.source) ?? []).some((other) => Math.abs(article.sortAt - other) < config.sameOutletSeconds);

  const take = (row: Row) => {
    const article = row[1];
    chosen.push(row);
    byOutlet.set(article.source, [...(byOutlet.get(article.source) ?? []), article.sortAt]);
    const topic = mainTopic(article);
    if (chosen.length <= config.diversityWindow && topic !== null) perTopic.set(topic, (perTopic.get(topic) ?? 0) + 1);
  };

  const release = () => {
    while (held.length && chosen.length < limit) {
      const row = held.shift()!;
      if (!crowded(row[1])) take(row);
    }
  };

  for (const row of rows) {
    if (chosen.length >= limit) break;
    const article = row[1];
    if (crowded(article)) continue;

    const topic = mainTopic(article);
    if (chosen.length < config.diversityWindow && topic !== null) {
      const followed = profile.topics.has(topic) || (doc.groupOf[topic] !== undefined && profile.groups.has(doc.groupOf[topic]));
      const cap = followed ? config.maxFromAFollowedTopic : config.maxFromAnotherTopic;
      if ((perTopic.get(topic) ?? 0) >= cap) {
        held.push(row);
        continue;
      }
    }

    take(row);
    if (chosen.length === config.diversityWindow) release();
  }

  release();
  return chosen;
}

export interface OfflineForYou {
  weights: Record<string, number>;
  baseWeights: Record<string, number>;
  coldStart: boolean;
  considered: number;
  items: {
    id: string;
    title: string;
    source: string;
    day: string | null;
    verdict: string | null;
    x: number;
    y: number;
    score: number;
    parts: Record<string, number>;
    mainPart: string;
    reasons: string[];
  }[];
}

// `today` is Madrid's day, YYYY-MM-DD, as the backend dates every story.
export function forYou(doc: OfflineDocument, body: ForYouRequest, today: string): OfflineForYou {
  const config = doc.forYou;
  const profile = profileOf(body);
  const limit = Math.max(1, Math.min(50, Math.trunc(body.limit ?? 20)));
  const parts = Object.keys(config.weights);
  const weights = readerWeights(doc, profile.factors);
  const counts = new Map<string, number>(doc.mentions.map(([e, ids]) => [doc.entities[e][0], ids.length]));

  const offered = new Set(doc.articles.map((article) => article.id).filter((id) => !profile.saved.has(id) && !profile.hidden.has(id)));
  const starts = startsOf(doc, profile);
  const runs = new Map(config.walked.map((part) => [part, run(doc, starts[part], config.restart)] as const));
  const walks = new Map([...runs].map(([part, visits]) => [part, asPart(doc, visits, offered, config.restart, config.divided)] as const));

  const rows: Row[] = [];

  for (const article of doc.articles) {
    if (!offered.has(article.id)) continue;

    const reasons: string[] = [];
    const topic = topicMatch(doc, article, profile);
    const followed = article.topics.filter(([key, confidence]) => profile.topics.has(key) && confidence > 0).map(([key]) => key);
    reasons.push(...followed.map((key) => `you follow ${doc.topicNames[key] ?? key}`));
    if (topic > 0 && !followed.length) reasons.push(`in ${doc.groupNames[article.group ?? ""] ?? article.group}, which you follow`);

    let entity = 0.0;
    for (const e of article.entities) {
      const [key, name] = doc.entities[e];
      if (profile.entities.has(key)) {
        entity += 2.0 / Math.max(1, counts.get(key) ?? 1);
        reasons.push(`you follow ${name}`);
      }
    }

    const values: Record<string, number> = { topic, entity: Math.min(1.0, entity), nearness: 0.0 };
    for (const [part, walk] of walks) values[part] = walk.get(article.id) ?? 0.0;

    const age = ageDays(article.day, today);
    values.freshness = age !== null ? Math.pow(0.5, age / config.freshnessHalfLifeDays) : 0.0;

    const shown: Record<string, number> = {};
    for (const part of parts) shown[part] = pyRound(weights[part] * values[part], 4);

    rows.push([pyRound(pySum(parts.map((part) => shown[part])), 4), article, shown, [...new Set(reasons)]]);
  }

  rows.sort((a, b) => b[0] - a[0] || b[1].sortAt - a[1].sortAt || compareText(a[1].id, b[1].id));

  return {
    weights: Object.fromEntries(parts.map((part) => [part, pyRound(weights[part], 4)])),
    baseWeights: { ...config.weights },
    coldStart: !(profile.groups.size || profile.topics.size || profile.entities.size || profile.saved.size),
    considered: rows.length,
    items: varied(doc, rows, profile, limit).map(([score, article, shown, reasons]) => ({
      id: article.id,
      title: article.title,
      source: article.source,
      day: article.day,
      verdict: article.verdict,
      x: pyRound(article.x, 4),
      y: pyRound(article.y, 4),
      score,
      parts: shown,
      mainPart: parts.reduce((best, part) => (shown[part] > shown[best] ? part : best), parts[0]),
      reasons: reasonsOf(doc, runs, article, shown, reasons),
    })),
  };
}
