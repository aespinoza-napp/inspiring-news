// How a story connects (2026-12-02, asked for by the author: "if you find a
// better way to show the interconnections inside the app, do it").
//
// Before, a story's panel listed its "Connected" stories, joined mostly by a
// shared topic ("both about Climate": every Climate story is), and the
// universe drew a thread from every name to every story naming it, a tangle
// past a few hundred. Neither said *why* two stories belong together.
//
// The web says it: the story in the middle, the names it shares with other
// stories around it, and the stories each name reaches on the outside, a
// line for every name they share. A story two names reach sits between
// them, joined twice. Rare names count for more than broad ones: two
// stories naming the same small foundation are closer than two naming
// España, which 42 of the 206 posts do. Outlets and platforms are left out:
// a story citing the BBC is not about the BBC.
//
// Built in the browser from the map's own payload (every name of every
// story), so it costs the backend nothing.

import type { Universe } from "./data";
import { KINDS, kindOf, type KindKey } from "./scene";

// Sources, not subjects, and names too vague to join two stories: the
// list mobile/prototype/build_stories.py (SKIP) uses to join its stories,
// with the site's own name, which 14 of its posts carry as a name.
const NOT_SUBJECTS = new Set(
  [
    "Inspiring News", "BBC", "Infobae", "The Guardian", "Science", "Nature", "Plataforma Editorial", "World Economic Forum",
    "ONG", "ONGs", "Mundial", "Guerra Civil", "Francisco", "Reuters", "El País", "CNN", "National Geographic", "Instagram",
    "TikTok", "YouTube", "Euronews", "Good News Network", "The New York Times", "Forbes", "EFE", "Europa Press", "Twitter",
    "Facebook", "WhatsApp", "Google", "Tierra", "UCI", "King", "Davis", "América", "Georgia", "NPR", "PLOS ONE",
    "ResearchGate", "Positive News", "Nature Human Behaviour", "Science Advances", "Journal of Media Psychology", "TED",
    "Airbnb", "American Psychological Association", "Nariño", "FDA", "Microsoft", "MIT",
  ].map((name) => name.toLocaleLowerCase()),
);

// Whether a name is a source or too vague to join stories: left out of the
// web, and of the network of names in space (ui.ts buildNetwork).
export function notASubject(name: string): boolean {
  return NOT_SUBJECTS.has(name.toLocaleLowerCase());
}

// What fits a panel 26rem wide and still reads.
const MAX_NAMES = 7;
const MAX_STORIES = 10;
const MAX_TOGETHER = 12;

export interface WebName {
  ref: number;
  key: string;
  name: string;
  kind: KindKey;
  color: string;
  // Every story naming it, this one included.
  total: number;
  // How much one story it joins counts: 1 for a name two stories share.
  weight: number;
}

export interface WebStory {
  index: number;
  score: number;
  // Indices into `names`: the names this story shares with the centre.
  via: number[];
}

export interface StoryWeb {
  center: number;
  names: WebName[];
  stories: WebStory[];
  // Every other story sharing a subject name with it, beyond those drawn.
  reachable: number;
}

const naming = new WeakMap<Universe, Map<number, number[]>>();

// Which stories name each name, built once per map.
function storiesNaming(data: Universe): Map<number, number[]> {
  let found = naming.get(data);
  if (!found) {
    found = new Map();
    data.entitiesOf.forEach((refs, i) => {
      for (const ref of new Set(refs)) (found!.get(ref) ?? found!.set(ref, []).get(ref)!).push(i);
    });
    naming.set(data, found);
  }
  return found;
}

function subject(data: Universe, ref: number): { kind: KindKey; color: string } | null {
  const entity = data.entities[ref];
  const kind = entity ? kindOf(entity.t) : null;
  if (!entity || !kind || notASubject(entity.n)) return null;
  return { kind, color: KINDS.find((k) => k.key === kind)!.color };
}

// A name n stories share joins each pair less the more there are.
function weightOf(total: number): number {
  return 1 / Math.log2(total);
}

export function storyWeb(data: Universe, center: number): StoryWeb {
  const named = storiesNaming(data);
  const scores = new Map<number, { score: number; refs: number[] }>();
  const shared: WebName[] = [];

  for (const ref of new Set(data.entitiesOf[center] ?? [])) {
    const stories = named.get(ref) ?? [];
    const kind = subject(data, ref);
    if (!kind || stories.length < 2) continue;
    const weight = weightOf(stories.length);
    const entity = data.entities[ref];
    shared.push({ ref, key: entity.k, name: entity.n, ...kind, total: stories.length, weight });
    for (const j of stories) {
      if (j === center) continue;
      const found = scores.get(j) ?? scores.set(j, { score: 0, refs: [] }).get(j)!;
      found.score += weight;
      found.refs.push(ref);
    }
  }

  // The closest first; between equals, the one sharing more names, then the newest.
  const ranked = Array.from(scores.entries()).sort(
    ([a, x], [b, y]) => y.score - x.score || y.refs.length - x.refs.length || (data.days[b] ?? "").localeCompare(data.days[a] ?? "") || a - b,
  );
  const top = ranked.slice(0, MAX_STORIES);

  // The names that reach those stories, the busiest first, at most MAX_NAMES;
  // a story none of them reaches is left out.
  const reach = new Map<number, number>();
  for (const [, found] of top) for (const ref of found.refs) reach.set(ref, (reach.get(ref) ?? 0) + 1);
  const names = shared
    .filter((name) => reach.has(name.ref))
    .sort((a, b) => reach.get(b.ref)! - reach.get(a.ref)! || b.weight - a.weight || a.name.localeCompare(b.name))
    .slice(0, MAX_NAMES);

  // In the order the closest stories bring them up, so names that share
  // stories sit side by side on the ring and their lines do not cross it.
  const order = new Map<number, number>();
  for (const [, found] of top) for (const ref of found.refs) if (!order.has(ref)) order.set(ref, order.size);
  names.sort((a, b) => order.get(a.ref)! - order.get(b.ref)!);
  const place = new Map(names.map((name, i) => [name.ref, i]));

  const stories = top
    .map(([index, found]) => ({ index, score: found.score, via: found.refs.filter((ref) => place.has(ref)).map((ref) => place.get(ref)!) }))
    .filter((story) => story.via.length);

  return { center, names, stories, reachable: ranked.length };
}

// The names most often in the same stories as this one, for its panel: who
// and what it comes up with. Each with how many stories they share.
export function namedTogether(data: Universe, ref: number): { ref: number; key: string; name: string; color: string; count: number }[] {
  const named = storiesNaming(data);
  const counts = new Map<number, number>();

  for (const i of named.get(ref) ?? []) {
    for (const other of new Set(data.entitiesOf[i])) if (other !== ref && subject(data, other)) counts.set(other, (counts.get(other) ?? 0) + 1);
  }

  // Twice at least: once is a coincidence of one story. Between equals, the
  // rarer name first, since it says more.
  return Array.from(counts.entries())
    .filter(([, count]) => count >= 2)
    .sort(([a, x], [b, y]) => y - x || (named.get(a)?.length ?? 0) - (named.get(b)?.length ?? 0) || data.entities[a].n.localeCompare(data.entities[b].n))
    .slice(0, MAX_TOGETHER)
    .map(([other, count]) => ({ ref: other, key: data.entities[other].k, name: data.entities[other].n, color: subject(data, other)!.color, count }));
}

// ---- drawing it ---------------------------------------------------------

const W = 400;
const H = 330;
const CX = W / 2;
const CY = H / 2;

function escape(text: string): string {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

function at(angle: number, rx: number, ry: number): [number, number] {
  return [CX + Math.cos(angle) * rx, CY + Math.sin(angle) * ry];
}

function round(value: number): string {
  return value.toFixed(1);
}

// Each story's angle: between the names it shares, then pushed apart from
// its neighbours until none sit on one another.
function storyAngles(web: StoryWeb, nameAngle: number[]): number[] {
  const wanted = web.stories.map((story, s) => {
    let x = 0;
    let y = 0;
    for (const n of story.via) {
      x += Math.cos(nameAngle[n]);
      y += Math.sin(nameAngle[n]);
    }
    // The closest first among equals, so the order round the ring is the same every time.
    return Math.atan2(y, x) + s * 1e-4;
  });

  const n = wanted.length;
  if (n < 2) return wanted;
  const gap = Math.min((Math.PI * 2) / n, 0.42);
  const order = wanted.map((angle, i) => ({ angle, i })).sort((a, b) => a.angle - b.angle);

  for (let pass = 0; pass < 60; pass++) {
    let moved = false;
    for (let k = 0; k < n; k++) {
      const a = order[k];
      const b = order[(k + 1) % n];
      const between = k === n - 1 ? b.angle + Math.PI * 2 - a.angle : b.angle - a.angle;
      if (between < gap - 1e-6) {
        const push = (gap - between) / 2;
        a.angle -= push;
        b.angle += push;
        moved = true;
      }
    }
    if (!moved) break;
  }

  const angles = new Array<number>(n);
  for (const { angle, i } of order) angles[i] = angle;
  return angles;
}

export interface WebLabels {
  title: (index: number) => string;
  color: (index: number) => string;
}

// The web as SVG: every node a focusable button (data-story or data-entity),
// every line tagged with the nodes it joins (data-a, data-b) so the page can
// light a node's lines on hover or focus.
export function webSvg(web: StoryWeb, labels: WebLabels): string {
  const names = web.names.length;
  const nameAngle = web.names.map((_, i) => -Math.PI / 2 + (i * Math.PI * 2) / Math.max(names, 1) + (names === 2 ? Math.PI / 2 : 0));
  // The names' ring leaves room for a label beside each, inside the drawing.
  const namePos = nameAngle.map((angle) => at(angle, 88, 78));
  if (names === 1) namePos[0] = [CX, CY - 78];
  const storyAngle = storyAngles(web, names === 1 ? [-Math.PI / 2] : nameAngle);
  const storyPos = storyAngle.map((angle) => at(angle, 176, 140));

  const lines: string[] = [];
  web.names.forEach((name, n) => {
    const [x, y] = namePos[n];
    const reached = web.stories.filter((story) => story.via.includes(n)).length;
    lines.push(`<line class="web-line spoke" data-a="c" data-b="n${n}" x1="${CX}" y1="${CY}" x2="${round(x)}" y2="${round(y)}" stroke="${name.color}" stroke-width="${round(1.2 + Math.min(reached, 5) * 0.5)}"/>`);
  });
  web.stories.forEach((story, s) => {
    const [sx, sy] = storyPos[s];
    for (const n of story.via) {
      const [nx, ny] = namePos[n];
      lines.push(`<line class="web-line" data-a="n${n}" data-b="s${s}" x1="${round(nx)}" y1="${round(ny)}" x2="${round(sx)}" y2="${round(sy)}" stroke="${web.names[n].color}"/>`);
    }
  });

  const storyNodes = web.stories.map((story, s) => {
    const [x, y] = storyPos[s];
    const via = story.via.map((n) => web.names[n].name).join(", ");
    const title = labels.title(story.index);
    const r = 5 + Math.min(story.via.length, 3) * 1.6;
    return `<g class="web-node story" id="web-s${s}" data-node="s${s}" data-story-index="${story.index}" tabindex="0" role="button" aria-label="${escape(`${title}. Both name ${via}.`)}" data-caption="${escape(title)}" data-via="${escape(`Both name ${via}`)}"><circle cx="${round(x)}" cy="${round(y)}" r="${round(r)}" fill="${labels.color(story.index)}"/></g>`;
  });

  const nameNodes = web.names.map((name, n) => {
    const [x, y] = namePos[n];
    const size = 6 + Math.min(Math.log2(name.total), 5) * 1.1;
    // Centred above the name, or below it in the lower half: beside it, a
    // name at either end of the ring ran out of the drawing.
    const below = y > CY + 1;
    const [tx, ty] = below ? [x, y + size + 11] : [x, y - size - 3];
    const anchor = "middle";
    const label = name.name.length > 16 ? `${name.name.slice(0, 15)}…` : name.name;
    return `<g class="web-node name" id="web-n${n}" data-node="n${n}" data-entity="${escape(name.key)}" tabindex="0" role="button" aria-label="${escape(`${name.name}, named in ${name.total} stories`)}" data-caption="${escape(name.name)}" data-via="${escape(`Named in ${name.total} stories`)}"><rect x="${round(x - size / 2)}" y="${round(y - size / 2)}" width="${round(size)}" height="${round(size)}" transform="rotate(45 ${round(x)} ${round(y)})" fill="${name.color}"/><text x="${round(tx)}" y="${round(ty)}" text-anchor="${anchor}">${escape(label)}</text></g>`;
  });

  return `<svg class="web" viewBox="0 0 ${W} ${H}" role="group" aria-label="How this story connects: ${web.names.length} names it shares, ${web.stories.length} stories they reach">
    <g class="web-lines">${lines.join("")}</g>
    <g class="web-node centre" data-node="c"><circle cx="${CX}" cy="${CY}" r="13" fill="${labels.color(web.center)}"/></g>
    ${storyNodes.join("")}
    ${nameNodes.join("")}
  </svg>`;
}

// Hover or focus a node: its lines and the nodes they reach stand out, the
// rest fade, and the caption under the web says what it is.
export function bindWeb(root: HTMLElement, caption: HTMLElement, idle: string): void {
  const svg = root.querySelector<SVGSVGElement>("svg.web");
  if (!svg) return;

  const light = (node: string | null, element: SVGGElement | null) => {
    svg.classList.toggle("lit", node !== null);
    svg.querySelectorAll(".hot").forEach((e) => e.classList.remove("hot"));
    if (node === null || !element) {
      caption.innerHTML = idle;
      return;
    }
    element.classList.add("hot");
    svg.querySelectorAll<SVGLineElement>(`line[data-a="${node}"], line[data-b="${node}"]`).forEach((line) => {
      line.classList.add("hot");
      const other = line.dataset.a === node ? line.dataset.b : line.dataset.a;
      svg.querySelector(`[data-node="${other}"]`)?.classList.add("hot");
    });
    caption.innerHTML = `<strong>${escape(element.dataset.caption ?? "")}</strong> <span class="muted">${escape(element.dataset.via ?? "")}</span>`;
  };

  svg.querySelectorAll<SVGGElement>(".web-node[data-node]:not(.centre)").forEach((element) => {
    const node = element.dataset.node!;
    element.addEventListener("pointerenter", () => light(node, element));
    element.addEventListener("focus", () => light(node, element));
    element.addEventListener("pointerleave", () => light(null, null));
    element.addEventListener("blur", () => light(null, null));
  });
}
