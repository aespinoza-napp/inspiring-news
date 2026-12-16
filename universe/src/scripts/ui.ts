// The universe's interface: the heads-up display around the scene
// (search, modes, the legend, the story panel and the list), wired to the
// backend's /map routes, in the reader's language (i18n.ts). No For you
// and no account since 2026-12-14 (the author: "there should not be for you
// interaction"), and no verdict: every story shown is one the site has
// published ("it should not appear a label with no verified").

import { api, STATIC, madridToday, NO_GROUP, photoUrl, webUrl, type Links, type Photo, type SearchResult, type StoryText, type Universe } from "./data";
import { count, dayText, kindName, reasonText, sectionName, T, topicName, translatePage } from "./i18n";
import { KINDS, kindOf, sectionColors, sectionTags, UniverseScene, type KindKey, type NetworkNode } from "./scene";
import { bindWeb, namedTogether, notASubject, storyWeb, webSvg, type StoryWeb } from "./web";

// Not "today": at the 30-60 stories a day the newsroom publishes, one day
// is too few stars to read as a picture (the author, 29 Oct). The last week
// until 2026-12-14, then the last month (the author: "instead of last week
// it should be last month"): the site publishes a few stories a week.
type Mode = "universe" | "month";

const MONTH_DAYS = 30;

// The names drawn above the galaxy: in two stories at least (or in any,
// when the reader asks for every name), the most named first, at most this
// many, and the biggest labelled in space - few or many, as the reader
// chooses (17 Nov: "I want to see more entities"). All of them are one
// Points and one LineSegments, so two thousand cost what three hundred do.
const MAX_NODES = 2000;
const LABELS_FEW = 14;
const LABELS_MANY = 60;

// A name whose stories are this much about one topic floats over it;
// below, over the centre. And how far names of one topic scatter (map
// units: under the 0.287 between two topics' anchors).
const BROAD_SHARE = 0.2;
const NAME_SCATTER = 0.11;

// Three numbers in [0, 1) from a name's key: the same scatter on every
// visit, for every reader (FNV-1a, then two more mixes).
function scatter(key: string): [number, number, number] {
  let h = 2166136261;
  for (let i = 0; i < key.length; i++) {
    h ^= key.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  const next = () => {
    h ^= h >>> 15;
    h = Math.imul(h, 2246822519);
    h ^= h >>> 13;
    return (h >>> 0) / 4294967296;
  };
  return [next(), next(), next()];
}

// Photos floating over the stories (20 Nov: "the photography is so
// important in the news"): always the selected story's and its connected
// ones'; the stories in view nearest the camera, a few from afar and more
// near the island; and every story in focus when the focus is this small
// (a name's stories, a section of the site).
const FAR_PHOTOS = 8;
const NEAR_PHOTOS = 18;
const NEAR_VIEW = 12;
const ALL_PHOTOS_UNDER = 24;

const READER_BASE = import.meta.env.PUBLIC_READER_BASE ?? "";
// Built static and served by the site itself (2026-12-10), there is no
// newsroom beside it: no link to its reader, unless PUBLIC_READER_BASE names one.
const READER: string | null = STATIC && !import.meta.env.PUBLIC_READER_BASE ? null : READER_BASE;
// The reader's own Photos switch, kept in this browser (2026-11-23).
const LOCAL_PHOTOS = "inspiring-news:photos";

const $ = <T extends HTMLElement = HTMLElement>(selector: string) => document.querySelector(selector) as T;

function escape(text: string): string {
  return text.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

// A story's WordPress labels: its categories and tags as the site has them
// and, beside our map's own sections, the topics of ours they point to and,
// when our classifier gave it no topic, that its place comes from them. On
// the site's own map (2026-12-14) they are its only labels: the sections
// are the site's, and our topics are not shown. Each is a button to its
// stories in the universe (23 Nov) when the map document lists it
// (`labelOf` >= 0), else a plain label.
function wordpressLabels(wp: NonNullable<Links["wordpress"]>, labelOf: (kind: "category" | "tag", name: string) => number, site: boolean): string {
  const chip = (kind: "category" | "tag", name: string, extra = "") => {
    const shown = kind === "tag" ? `#${name}` : name;
    const ref = labelOf(kind, name);
    return ref >= 0
      ? `<button type="button" class="chip${extra}" data-wp="${ref}" title="${escape(T.itsStories)}">${escape(shown)}</button>`
      : `<span class="chip static${extra}">${escape(shown)}</span>`;
  };
  return `
    <p class="hud-label">${site ? T.siteLabels : T.onTheSite}</p>
    <div class="chips">${wp.categories.map((c) => chip("category", c, " category")).join("")}${wp.tags.map((t) => chip("tag", t)).join("")}</div>
    ${!site && wp.topics.length ? `<p class="muted small">${T.labelsPointTo} ${wp.topics.map((t) => `<button type="button" class="link" data-topic="${escape(t.key)}">${escape(topicName(t.key, t.name))}</button>`).join(", ")}.</p>` : ""}
    ${!site && wp.topicFrom === "WordPress" ? `<p class="muted small">${T.placedByLabels}</p>` : ""}`;
}

// A story's opening in its panel: its own words since 2026-12-02 ("include
// the text to the news app"), its first paragraph alone since 2026-12-14
// (the author: "it should only appear the first paragraph at most in order
// to read it better it should redirect to the page of the new"). The link
// to the whole story on the site follows it (#panel-read). Only the site's
// own posts have any (StoryText).
function storyText(text: StoryText): string {
  return `
    <p class="hud-label">${T.theStory} <span class="count">${T.words(count(text.words))}</span></p>
    <div class="story-text" lang="es">${text.paragraphs.slice(0, 1).map((p) => `<p>${escape(p)}</p>`).join("")}</div>`;
}

// What joins a connected story to the selected one, in words.
function viaText(web: StoryWeb, via: number[]): string {
  return T.bothName(via.map((n) => web.names[n].name));
}

// "www.theguardian.com" -> "theguardian.com", for "Read it on ...".
function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "the web";
  }
}

// Photos on by default, unless the reader turned them off in this browser
// before, or the connection asks to save data or is slow.
function photosByDefault(): boolean {
  try {
    const chosen = window.localStorage.getItem(LOCAL_PHOTOS);
    if (chosen === "on" || chosen === "off") return chosen === "on";
  } catch {
    // No storage: the connection decides.
  }
  const connection = (navigator as Navigator & { connection?: { saveData?: boolean; effectiveType?: string } }).connection;
  return !(connection?.saveData || ["slow-2g", "2g", "3g"].includes(connection?.effectiveType ?? ""));
}

// After the first frames, when the browser has nothing else to do (at most
// 1.5 s later): what is not the universe itself waits for this.
function whenIdle(run: () => void): void {
  const idle = (window as Window & { requestIdleCallback?: (callback: () => void, options?: { timeout: number }) => number }).requestIdleCallback;
  window.setTimeout(() => (idle ? idle(run, { timeout: 1500 }) : run()), 400);
}

// A story's thumbnail in a list: decorative, its title follows it.
function thumb(src: string | null | undefined): string {
  return src ? `<img class="thumb" src="${escape(src)}" alt="" loading="lazy" decoding="async" />` : `<span class="thumb none" aria-hidden="true"></span>`;
}

interface State {
  data: Universe | null;
  mode: Mode;
  section: number | null;
  strong: Set<number> | null;
  selected: number;
  // The selected story's connected ones, for their photos in space.
  related: number[];
}

export function start(): void {
  translatePage();
  // Inside the site's page (the WordPress plugin's frame), under the site's
  // own header: the universe's name and mark would be a second masthead.
  if (window.self !== window.top) document.documentElement.classList.add("embedded");
  const state: State = { data: null, mode: "universe", section: null, strong: null, selected: -1, related: [] };
  // Each section's colour, in the map's order (scene.ts sectionColors), and
  // its tag, the site's badge colour (sectionTags).
  let COLORS: string[] = [];
  let TAGS: string[] = [];

  let scene: UniverseScene;
  try {
    scene = new UniverseScene($("#space"), {
      hover: (index, screen) => showTooltip(index, screen),
      select: (index) => select(index),
      hoverNode: (node, screen) => showNodeTooltip(node, screen),
      selectNode: (node) => selectNode(node),
    });
  } catch (error) {
    $("#loading").innerHTML = `<p>${T.noWebgl} ${READER === null ? `<a href="/">${T.readOnSite}</a>` : `<a href="${READER}/reader">${T.readStories}</a>`} ${T.instead}</p>`;
    return;
  }

  // ---- labels in space --------------------------------------------------

  const labels: { element: HTMLElement; x: number; y: number; z: number; kind: "group" | "topic"; group: number }[] = [];

  // The sections' names round the rim, the hub's over the centre, and on
  // our own map the topics'. On the site's (2026-12-14, the author: "it
  // should have the same labels in the map") the sections' alone: the site
  // has no topics of ours.
  function makeLabels(data: Universe): void {
    const host = $("#labels");
    data.groups.forEach((group, i) => {
      const element = document.createElement("div");
      element.className = `space-label group${group.hub ? " hub" : ""}`;
      element.style.setProperty("--tint", COLORS[i]);
      element.style.setProperty("--tag", TAGS[i]);
      element.textContent = sectionName(group.key, group.name);
      host.appendChild(element);
      labels.push(group.hub
        ? { element, x: 0, y: 0, z: 0.14, kind: "group", group: i }
        : { element, x: Math.cos(group.angle) * 1.18, y: Math.sin(group.angle) * 1.18, z: 0.05, kind: "group", group: i });
    });
    if (data.site) return;
    for (const topic of data.topics) {
      const element = document.createElement("div");
      element.className = "space-label topic";
      element.textContent = topicName(topic.key, topic.name);
      host.appendChild(element);
      labels.push({ element, x: topic.x, y: topic.y, z: 0.16, kind: "topic", group: data.groups.findIndex((g) => g.key === topic.group) });
    }
  }

  // A section's centre, to fly to: the hub's is the island's.
  function sectionAt(g: number): [number, number, number] {
    const group = state.data!.groups[g];
    return group.hub ? [0, 0, 5] : [Math.cos(group.angle) * 0.74, Math.sin(group.angle) * 0.74, 7];
  }

  // A topic's English name, as the backend writes it in a search's reason, to its key.
  function topicKeyOf(name: string): string | undefined {
    return state.data?.topics.find((topic) => topic.name === name)?.key;
  }

  // ---- the network of names ---------------------------------------------

  let allNodes: NetworkNode[] = [];
  let nodes: NetworkNode[] = [];
  const kindsOn = new Set<KindKey>(KINDS.map((k) => k.key));
  let networkOn = true;
  let nodeLabels: { element: HTMLElement; node: number }[] = [];
  let minStories = 2;
  let labelledNodes = LABELS_FEW;

  function buildNetwork(data: Universe): void {
    const stories = new Map<number, number[]>();
    data.entitiesOf.forEach((refs, i) => refs.forEach((ref) => (stories.get(ref) ?? stories.set(ref, []).get(ref)!).push(i)));

    // A name floats over the topic its stories are about: above its main
    // topic's cluster, pulled towards its second as far as that one's share
    // allows, at a height that grows with its stories, scattered a little
    // (fixed by its key) so names of one topic do not sit on each other.
    // A name no topic dominates floats over the centre, higher: it
    // connects everywhere. Not a ring round the rim, which said nothing
    // about what a name is related to (the author, 29 Oct); and not the
    // mean of its stories' places, which put every broad name at the
    // centre, one on another.
    const anchors = data.topics.map((topic) => ({ x: topic.x, y: topic.y }));
    allNodes = [];
    stories.forEach((named, ref) => {
      const entity = data.entities[ref];
      const kind = entity ? kindOf(entity.t) : null;
      // An outlet a story cites is not what it is about (2026-12-02, web.ts).
      if (!kind || named.length < minStories || notASubject(entity.n)) return;

      const byTopic = new Map<number, number>();
      for (const i of named) {
        const main = data.topicsOf[i]?.[0];
        if (main !== undefined) byTopic.set(main, (byTopic.get(main) ?? 0) + 1);
      }
      const ranked = Array.from(byTopic.entries()).sort((a, b) => b[1] - a[1]);
      const [r1, r2, r3] = scatter(entity.k);
      const lift = 1.1 + 0.45 * Math.log2(named.length) + 0.5 * r3;
      let x: number;
      let y: number;
      let z = lift;

      if (ranked.length && ranked[0][1] / named.length >= BROAD_SHARE) {
        const first = anchors[ranked[0][0]];
        x = first.x;
        y = first.y;
        if (ranked[1]) {
          const second = anchors[ranked[1][0]];
          const pull = 0.5 * (ranked[1][1] / (ranked[0][1] + ranked[1][1]));
          x += (second.x - first.x) * pull;
          y += (second.y - first.y) * pull;
        }
        const angle = r1 * Math.PI * 2;
        x += Math.cos(angle) * NAME_SCATTER * Math.sqrt(r2);
        y += Math.sin(angle) * NAME_SCATTER * Math.sqrt(r2);
      } else {
        const angle = r1 * Math.PI * 2;
        x = Math.cos(angle) * (0.12 + 0.2 * r2);
        y = Math.sin(angle) * (0.12 + 0.2 * r2);
        z = lift + 1.2;
      }

      allNodes.push({ key: entity.k, name: entity.n, kind, x, y, z, stories: named });
    });
    allNodes.sort((a, b) => b.stories.length - a.stories.length);
    allNodes = allNodes.slice(0, MAX_NODES);
    makeConnectionsLegend();
    applyNetwork();
  }

  function applyNetwork(): void {
    nodes = allNodes.filter((n) => kindsOn.has(n.kind));
    scene.setNetwork(nodes);
    scene.setNetworkVisible(networkOn);
    const host = $("#labels");
    nodeLabels.forEach((l) => l.element.remove());
    nodeLabels = nodes.slice(0, labelledNodes).map((node, i) => {
      const element = document.createElement("div");
      element.className = "space-label node";
      element.style.setProperty("--tint", KINDS.find((k) => k.key === node.kind)!.color);
      element.textContent = node.name;
      // A label is easier to hit than a diamond.
      element.addEventListener("click", () => selectNode(i));
      host.appendChild(element);
      return { element, node: i };
    });
  }

  function makeConnectionsLegend(): void {
    const list = $("#kinds");
    list.innerHTML = "";
    for (const kind of KINDS) {
      const count = allNodes.filter((n) => n.kind === kind.key).length;
      const item = document.createElement("li");
      item.innerHTML = `<button type="button" aria-pressed="true"><span class="diamond" style="--tint:${kind.color}"></span>${kindName(kind.key)}<span class="count">${count}</span></button>`;
      item.querySelector("button")!.addEventListener("click", (event) => {
        const button = event.currentTarget as HTMLButtonElement;
        if (kindsOn.has(kind.key)) kindsOn.delete(kind.key);
        else kindsOn.add(kind.key);
        button.setAttribute("aria-pressed", String(kindsOn.has(kind.key)));
        applyNetwork();
      });
      list.appendChild(item);
    }
  }

  // How many names, and how many labelled: two small switches under the kinds.
  function pressOnly(selector: string, pressed: HTMLElement): void {
    document.querySelectorAll<HTMLButtonElement>(selector).forEach((b) => b.setAttribute("aria-pressed", String(b === pressed)));
  }
  document.querySelectorAll<HTMLButtonElement>("[data-min-stories]").forEach((button) =>
    button.addEventListener("click", () => {
      minStories = Number(button.dataset.minStories);
      pressOnly("[data-min-stories]", button);
      if (state.data) buildNetwork(state.data);
    }),
  );
  document.querySelectorAll<HTMLButtonElement>("[data-labels]").forEach((button) =>
    button.addEventListener("click", () => {
      labelledNodes = button.dataset.labels === "many" ? LABELS_MANY : LABELS_FEW;
      pressOnly("[data-labels]", button);
      applyNetwork();
    }),
  );

  const networkButton = $("#network-button");
  networkButton.addEventListener("click", () => {
    networkOn = !networkOn;
    networkButton.setAttribute("aria-pressed", String(networkOn));
    networkButton.textContent = networkOn ? T.on : T.off;
    scene.setNetworkVisible(networkOn);
  });

  function showNodeTooltip(node: number, screen: { x: number; y: number } | null): void {
    const tip = $("#tooltip");
    const n = nodes[node];
    if (node < 0 || !screen || !n) {
      tip.hidden = true;
      return;
    }
    const kind = KINDS.find((k) => k.key === n.kind)!;
    tip.innerHTML = `<strong>${escape(n.name)}</strong><span>${kindName(kind.key, true)} · ${T.namedIn(n.stories.length)}</span>`;
    tip.style.left = `${Math.min(screen.x + 16, window.innerWidth - 320)}px`;
    tip.style.top = `${screen.y + 16}px`;
    tip.hidden = false;
  }

  function selectNode(node: number): void {
    const n = nodes[node];
    if (!state.data || !n) return;
    const kind = KINDS.find((k) => k.key === n.kind)!;
    showStories(n.stories, { kind: kindName(kind.key, true), color: kind.color, name: n.name, note: T.named(n.name), lead: T.namedInLead, extra: together(n.key) }, false);
    scene.highlightNode(node);
    scene.flyToNode(node);
  }

  // The names a name comes up with (web.ts namedTogether), for its panel:
  // who and what its stories are also about, each a way to its own stories.
  function together(key: string): string {
    const data = state.data!;
    const ref = data.entities.findIndex((e) => e.k === key);
    const found = ref >= 0 ? namedTogether(data, ref) : [];
    if (!found.length) return "";
    return `
      <p class="hud-label">${T.namedTogether}</p>
      <div class="chips">${found.map((f) => `<button type="button" class="chip" data-entity="${escape(f.key)}" title="${escape(T.inSameStories(f.count))}"><span class="diamond" style="--tint:${f.color}"></span>${escape(f.name)} · ${f.count}</button>`).join("")}</div>`;
  }

  // ---- a concept, clicked -------------------------------------------------
  //
  // Asked for by the author (2026-11-23): "every time I click on something I
  // would like to get clicked that concept inside the universe". A name, a
  // topic, a section, a source or a WordPress label, wherever it
  // is clicked: its stories lit and the rest dimmed, the camera on them, and
  // their list in the panel. Only the article's own link leaves, to the web.

  interface Concept {
    kind: string;
    color: string;
    name: string;
    // For the status line: "12 of 199 stories · about Climate".
    note: string;
    // "Named in 12 stories", "About it: 12 stories".
    lead: string;
    // More of the panel under the lead, before the list: a name's company.
    extra?: string;
  }

  function storiesWhere(test: (i: number) => boolean): number[] {
    const found: number[] = [];
    for (let i = 0; i < state.data!.count; i++) if (test(i)) found.push(i);
    return found;
  }

  // The camera on a set of stories: one is flown to like a selected story,
  // a group spread across the galaxy shows the whole view.
  function flyToStories(stories: number[]): void {
    const p = state.data!.positions;
    if (!stories.length) return;
    let x = 0;
    let y = 0;
    let z = 0;
    for (const i of stories) {
      x += p[i * 3];
      y += p[i * 3 + 1];
      z += p[i * 3 + 2];
    }
    x /= stories.length;
    y /= stories.length;
    z /= stories.length;
    let spread = 0;
    for (const i of stories) spread = Math.max(spread, Math.hypot(p[i * 3] - x, p[i * 3 + 1] - y));
    if (stories.length === 1) scene.flyTo(x, y, z, 3.2);
    else if (spread > 0.65) scene.home();
    else scene.flyTo(x, y, z, Math.min(9, Math.max(3.5, 3 + spread * 9)));
  }

  function showStories(stories: number[], concept: Concept, fly = true): void {
    const data = state.data!;
    state.selected = -1;
    state.related = [];
    scene.mark(-1);
    scene.setLinks(-1, []);
    scene.highlightNode(-1);
    state.strong = new Set(stories);
    state.section = null;
    $("#legend").querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", "false"));
    refresh();
    status(state.strong, concept.note);
    if (fly) flyToStories(stories);
    syncPhotos();
    const url = new URL(window.location.href);
    url.searchParams.delete("story");
    window.history.replaceState(null, "", url);

    const newest = [...stories].sort((a, b) => (data.days[b] ?? "").localeCompare(data.days[a] ?? "")).slice(0, 40);
    const panel = $("#panel");
    panel.hidden = false;
    panel.innerHTML = `
      <button type="button" class="close" aria-label="${escape(T.close)}">×</button>
      <p class="hud-label" style="color:${concept.color}">${escape(concept.kind)}</p>
      <h2>${escape(concept.name)}</h2>
      ${concept.extra ?? ""}
      <p class="muted">${escape(T.storiesLead(concept.lead, stories.length, newest.length))}</p>
      <ol class="related with-thumbs">${newest.map((i) => `<li>${thumb(data.thumbs[i])}<div><button type="button" class="link" data-story="${data.ids[i]}">${escape(data.titles[i])}</button><span class="muted"> · ${escape(data.sources[data.sourceOf[i]])}${data.days[i] ? ` · ${dayText(data.days[i])}` : ""}</span></div></li>`).join("")}</ol>`;
    panel.querySelector(".close")!.addEventListener("click", () => {
      panel.hidden = true;
      scene.highlightNode(-1);
      state.strong = null;
      refresh();
    });
    panel.querySelectorAll<HTMLButtonElement>("[data-story]").forEach((b) => b.addEventListener("click", () => void select(data.indexOf.get(b.dataset.story!)!)));
    bindConcepts(panel);
  }

  function focusEntity(key: string): void {
    const data = state.data!;
    // A name drawn in the network is flown to as if its diamond were clicked.
    const node = nodes.findIndex((n) => n.key === key);
    if (node >= 0) {
      selectNode(node);
      return;
    }
    const ref = data.entities.findIndex((e) => e.k === key);
    const entity = data.entities[ref];
    const kindKey = entity ? kindOf(entity.t) : null;
    const kind = KINDS.find((k) => k.key === kindKey);
    const name = entity?.n ?? key.split(":").slice(1).join(":");
    showStories(storiesWhere((i) => data.entitiesOf[i].includes(ref)), { kind: kind ? kindName(kind.key, true) : T.name, color: kind?.color ?? "#587069", name, note: T.named(name), lead: T.namedInLead, extra: together(key) });
  }

  function focusTopic(key: string): void {
    const data = state.data!;
    const t = data.topics.findIndex((topic) => topic.key === key);
    if (t < 0) return;
    const topic = data.topics[t];
    const g = data.groups.findIndex((group) => group.key === topic.group);
    const name = topicName(topic.key, topic.name);
    showStories(storiesWhere((i) => data.topicsOf[i].includes(t)), { kind: T.topic, color: g >= 0 ? COLORS[g] : "#587069", name, note: T.about(name), lead: T.aboutLead }, false);
    scene.flyTo(topic.x, topic.y, 0, 5);
  }

  function focusSection(g: number): void {
    const data = state.data!;
    const group = data.groups[g];
    if (!group) return;
    const name = sectionName(group.key, group.name);
    showStories(storiesWhere((i) => data.group[i] === g), { kind: T.section, color: COLORS[g], name, note: T.inSection(name), lead: T.inLead }, false);
    const [x, y, distance] = sectionAt(g);
    scene.flyTo(x, y, 0, distance);
  }

  function focusSource(s: number): void {
    const data = state.data!;
    const name = data.sources[s] ?? "";
    showStories(storiesWhere((i) => data.sourceOf[i] === s), { kind: T.source, color: "#587069", name, note: T.from(name), lead: T.fromLead });
  }

  function focusLabel(ref: number): void {
    const data = state.data!;
    const label = data.labels[ref];
    if (!label) return;
    const name = label.k === "tag" ? `#${label.n}` : label.n;
    showStories(storiesWhere((i) => data.labelsOf[i].includes(ref)), { kind: label.k === "tag" ? T.tagOnSite : T.categoryOnSite, color: "#587069", name, note: T.labelled(name), lead: T.labelledLead });
  }

  function labelOf(kind: "category" | "tag", name: string): number {
    return state.data!.labels.findIndex((label) => label.k === kind && label.n === name.trim());
  }

  // Every concept button under `root`, wherever it was drawn.
  function bindConcepts(root: ParentNode): void {
    root.querySelectorAll<HTMLButtonElement>("[data-topic]").forEach((b) => b.addEventListener("click", () => focusTopic(b.dataset.topic!)));
    root.querySelectorAll<HTMLButtonElement>("[data-entity]").forEach((b) => b.addEventListener("click", () => focusEntity(b.dataset.entity!)));
    root.querySelectorAll<HTMLButtonElement>("[data-wp]").forEach((b) => b.addEventListener("click", () => focusLabel(Number(b.dataset.wp))));
    root.querySelectorAll<HTMLButtonElement>("[data-section]").forEach((b) => b.addEventListener("click", () => focusSection(Number(b.dataset.section))));
    root.querySelectorAll<HTMLButtonElement>("[data-source]").forEach((b) => b.addEventListener("click", () => focusSource(Number(b.dataset.source))));
  }

  // ---- photos in space ----------------------------------------------------

  type PhotoKind = "selected" | "related" | "near";
  const photoLayer = $("#photos");
  const floating = new Map<number, { element: HTMLButtonElement; kind: PhotoKind }>();
  // Photos on, unless this reader turned them off here before, or the
  // connection asks to save data or is slow (2026-11-23: "prioritise the
  // interaction"); the switch, or P, turns them on.
  let photosOn = photosByDefault();
  // None float until the universe is drawn and the browser is idle: the
  // first thing a reader gets is the universe to move, not photos to fetch.
  let photosReady = false;
  let photoFrame = 0;

  function inFocus(i: number): boolean {
    return (!state.strong || state.strong.has(i)) && (state.section === null || state.data!.group[i] === state.section);
  }

  // Which stories show their photo now, and how.
  function wantedPhotos(): Map<number, PhotoKind> {
    const data = state.data;
    const wanted = new Map<number, PhotoKind>();
    if (!data || !photosOn) return wanted;

    // The ones a reader asked for by clicking, at once.
    if (state.selected >= 0 && data.images[state.selected]) wanted.set(state.selected, "selected");
    for (const i of state.related) if (data.thumbs[i] && !wanted.has(i)) wanted.set(i, "related");

    // The ones around, only once the universe is ready, and never while the
    // reader moves it: those already up stay, new ones wait for it to settle.
    if (!photosReady) return wanted;
    if (scene.busy) {
      for (const [i, shown] of floating) if (shown.kind === "near" && !wanted.has(i)) wanted.set(i, "near");
      return wanted;
    }

    const focus = state.strong && state.section === null ? state.strong : null;
    if (focus && focus.size <= ALL_PHOTOS_UNDER) {
      for (const i of focus) if (data.thumbs[i] && !wanted.has(i)) wanted.set(i, "near");
      return wanted;
    }

    const seen: { i: number; d: number }[] = [];
    for (let i = 0; i < data.count; i++) {
      if (!data.thumbs[i] || wanted.has(i) || !inFocus(i)) continue;
      const p = scene.projectStory(i);
      if (p && !underHud(p.x, p.y - 40)) seen.push({ i, d: p.distance });
    }
    seen.sort((a, b) => a.d - b.d);
    for (const { i } of seen.slice(0, scene.viewDistance < NEAR_VIEW ? NEAR_PHOTOS : FAR_PHOTOS)) wanted.set(i, "near");
    return wanted;
  }

  // The panels over the scene, measured with each choice of photos: a photo
  // whose story is under one is not drawn through the glass.
  let hud: DOMRect[] = [];
  function measureHud(): void {
    hud = [".top", ".legend", "#panel", ".status"]
      .map((selector) => document.querySelector<HTMLElement>(selector))
      .filter((element): element is HTMLElement => Boolean(element) && !element!.hidden)
      .map((element) => element.getBoundingClientRect());
  }
  function underHud(x: number, y: number): boolean {
    if (x < 0 || y < 0 || x > window.innerWidth || y > window.innerHeight) return true;
    return hud.some((r) => x > r.left - 24 && x < r.right + 24 && y > r.top - 24 && y < r.bottom + 24);
  }

  function syncPhotos(): void {
    const data = state.data;
    if (!data) return;
    measureHud();
    const wanted = wantedPhotos();
    for (const [i, shown] of floating) {
      if (wanted.get(i) !== shown.kind) {
        shown.element.remove();
        floating.delete(i);
      }
    }
    for (const [i, kind] of wanted) {
      if (floating.has(i)) continue;
      const element = document.createElement("button");
      element.type = "button";
      element.className = `space-photo ${kind}`;
      element.tabIndex = -1;
      element.title = data.titles[i];
      const src = kind === "selected" ? data.images[i] : data.thumbs[i];
      // The selected story's photo is what the reader asked for; the rest can wait.
      element.innerHTML = `<img src="${escape(src!)}" alt="" decoding="async" fetchpriority="${kind === "selected" ? "high" : "low"}" />`;
      if (kind !== "selected" && data.group[i] !== NO_GROUP) {
        element.style.setProperty("--tint", COLORS[data.group[i]]);
        element.style.setProperty("--tag", TAGS[data.group[i]]);
      }
      element.addEventListener("click", () => (i === state.selected ? openPhoto(data.images[i]!, data.titles[i], null) : void select(i)));
      element.addEventListener("pointerenter", () => {
        const box = element.getBoundingClientRect();
        showTooltip(i, { x: box.right - 8, y: box.top });
      });
      element.addEventListener("pointerleave", () => showTooltip(-1, null));
      photoLayer.appendChild(element);
      floating.set(i, { element, kind });
    }
  }

  function placePhotos(): void {
    for (const [i, shown] of floating) {
      const p = scene.projectStory(i);
      const emphasis = scene.emphasisOf(i);
      if (!p || emphasis < 0.2 || underHud(p.x, p.y - 40)) {
        shown.element.style.opacity = "0";
        continue;
      }
      // Nearer is larger and on top; the selected one stays readable at any distance.
      const scale = shown.kind === "selected" ? 1 : Math.max(0.55, Math.min(1.35, 7 / p.distance));
      shown.element.style.opacity = "1";
      shown.element.style.zIndex = String(shown.kind === "selected" ? 9999 : Math.round(5000 - p.distance * 100));
      shown.element.style.transform = `translate(${p.x}px, ${p.y}px) translate(-50%, calc(-100% - 10px)) scale(${scale.toFixed(3)})`;
    }
  }

  const photosButton = $("#photos-button");
  function setPhotos(on: boolean, chosen = true): void {
    photosOn = on;
    photosButton.setAttribute("aria-pressed", String(on));
    photosButton.textContent = on ? T.on : T.off;
    if (chosen) {
      try {
        window.localStorage.setItem(LOCAL_PHOTOS, on ? "on" : "off");
      } catch {
        // Kept for this visit only.
      }
    }
    syncPhotos();
  }
  photosButton.addEventListener("click", () => setPhotos(!photosOn));
  setPhotos(photosOn, false);

  // ---- a photo, large ------------------------------------------------------

  function openPhoto(src: string, alt: string, caption: string | null): void {
    const image = $<HTMLImageElement>("#photo-large");
    image.src = src;
    image.alt = alt;
    $("#photo-caption").textContent = caption ?? "";
    $("#photo-caption").hidden = !caption;
    open("#photo-overlay");
  }

  scene.onFrame = () => {
    // Which photos float is decided every few frames (a pass over every
    // story when near); where they are, every frame, as the island turns.
    if (photoFrame++ % 12 === 0) syncPhotos();
    placePhotos();
    for (const label of nodeLabels) {
      const p = networkOn ? scene.projectNode(label.node) : null;
      label.element.style.opacity = p ? "1" : "0";
      if (p) label.element.style.transform = `translate(${p.x}px, ${p.y}px) translate(-50%, -140%)`;
    }
    for (const label of labels) {
      const p = scene.project(label.x, label.y, label.z);
      // Topics only when the camera is near enough for them to be apart,
      // and with a section in focus, only that section's names.
      const inFocus = state.section === null || label.group === state.section;
      const visible = p !== null && inFocus && (label.kind === "group" || p.distance < 11);
      label.element.style.opacity = visible ? (label.kind === "topic" ? String(Math.min(1, (11 - p!.distance) / 3)) : "1") : "0";
      if (p) label.element.style.transform = `translate(${p.x}px, ${p.y}px) translate(-50%, -50%)`;
    }
  };

  // ---- loading ------------------------------------------------------------

  api
    .universe()
    .then((data) => {
      state.data = data;
      COLORS = sectionColors(data.groups);
      TAGS = sectionTags(data.groups);
      scene.setData(data);
      makeLabels(data);
      makeLegend(data);
      buildNetwork(data);
      // A map with no photos (the lake's, the synthetic preview) has no switch for them.
      if (!data.images.some(Boolean)) photosButton.closest("p")!.hidden = true;
      $("#loading").classList.add("gone");
      setTimeout(() => $("#loading").remove(), 1200);
      whenIdle(() => {
        photosReady = true;
        syncPhotos();
      });
      const shared = new URLSearchParams(window.location.search);
      if (shared.get("mode") === "month") setMode("month");
      else refresh();
      const story = shared.get("story");
      if (story && data.indexOf.has(story)) select(data.indexOf.get(story)!);
    })
    .catch((error: Error) => {
      $("#loading").innerHTML = `<p>${T.notLoaded} ${escape(error.message)}</p>`;
    });

  // ---- what is shown ------------------------------------------------------

  function refresh(): void {
    const data = state.data;
    if (!data) return;
    let strong = state.strong;
    if (state.section !== null) {
      const inSection = new Set<number>();
      for (let i = 0; i < data.count; i++) if (data.group[i] === state.section && (!strong || strong.has(i))) inSection.add(i);
      strong = inSection;
    }
    scene.focus(strong);
    status(strong);
  }

  function status(strong: Set<number> | null, note = ""): void {
    const data = state.data!;
    const shown = strong ? strong.size : data.count;
    const mode = { universe: "", month: T.theLastMonth }[state.mode];
    const group = state.section !== null ? data.groups[state.section] : null;
    const where = group ? sectionName(group.key, group.name) : mode || note ? "" : T.wholeUniverse;
    const parts = [T.shown(count(shown), count(data.count)), mode, where, note].filter(Boolean);
    $("#status").textContent = parts.join(" · ");
  }

  function setMode(mode: Mode): void {
    const data = state.data;
    if (!data) return;
    state.mode = mode;
    document.querySelectorAll<HTMLButtonElement>(".modes button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
    const url = new URL(window.location.href);
    if (mode === "universe") url.searchParams.delete("mode");
    else url.searchParams.set("mode", mode);
    window.history.replaceState(null, "", url);

    if (mode === "universe") {
      state.strong = null;
      refresh();
      return;
    }

    // The thirty days to today, Madrid's; with nothing in them, the thirty
    // days to the newest story, and the status says so.
    const days = Array.from(new Set(data.days.filter((d): d is string => Boolean(d)))).sort().reverse();
    const today = madridToday();
    const recent = (end: string) => {
      const start = new Date(`${end}T12:00:00Z`);
      start.setUTCDate(start.getUTCDate() - (MONTH_DAYS - 1));
      return start.toISOString().slice(0, 10);
    };
    let end = today;
    if (!days.some((d) => d <= end && d >= recent(end))) end = days[0] ?? today;
    const start = recent(end);
    state.strong = new Set<number>();
    for (let i = 0; i < data.count; i++) {
      const day = data.days[i];
      if (day && day >= start && day <= end) state.strong.add(i);
    }
    refresh();
    status(state.strong, end === today ? T.toToday(dayText(start)) : T.nothingThisMonth(dayText(start), dayText(end)));
  }

  document.querySelectorAll<HTMLButtonElement>(".modes button").forEach((button) =>
    button.addEventListener("click", () => setMode(button.dataset.mode as Mode)),
  );

  // ---- legend -------------------------------------------------------------

  function makeLegend(data: Universe): void {
    const list = $("#legend");
    data.groups.forEach((group, i) => {
      const item = document.createElement("li");
      item.innerHTML = `<button type="button" aria-pressed="false"><span class="dot" style="--tint:${COLORS[i]}"></span>${escape(sectionName(group.key, group.name))}<span class="count"></span></button>`;
      let n = 0;
      for (let s = 0; s < data.count; s++) if (data.group[s] === i) n++;
      item.querySelector(".count")!.textContent = count(n);
      item.querySelector("button")!.addEventListener("click", () => {
        state.section = state.section === i ? null : i;
        list.querySelectorAll("button").forEach((b, j) => b.setAttribute("aria-pressed", String(state.section === j)));
        refresh();
        if (state.section === null) scene.home();
        else {
          const [x, y, distance] = sectionAt(i);
          scene.flyTo(x, y, 0, distance);
        }
      });
      list.appendChild(item);
    });
  }

  $("#home-button").addEventListener("click", () => scene.home());
  const motionButton = $("#motion-button");
  motionButton.setAttribute("aria-pressed", String(scene.moving));
  motionButton.addEventListener("click", () => {
    scene.setMotion(!scene.moving);
    motionButton.setAttribute("aria-pressed", String(scene.moving));
  });
  $("#list-button").addEventListener("click", openList);

  // ---- the selected story -------------------------------------------------

  function showTooltip(index: number, screen: { x: number; y: number } | null): void {
    const tip = $("#tooltip");
    const data = state.data;
    if (index < 0 || !screen || !data) {
      tip.hidden = true;
      return;
    }
    // The 480 px copy (`images`), never the panel's 768 px: the pointer
    // crosses many stories. None with the photos off.
    const photo = photosOn ? (data.images[index] ?? data.thumbs[index]) : null;
    tip.classList.toggle("with-photo", Boolean(photo));
    tip.innerHTML = `${photo ? `<img src="${escape(photo)}" alt="" decoding="async" />` : ""}<strong>${escape(data.titles[index])}</strong><span>${escape(data.sources[data.sourceOf[index]])}${data.days[index] ? ` · ${dayText(data.days[index])}` : ""}</span>`;
    tip.style.left = `${Math.min(screen.x + 16, window.innerWidth - 320)}px`;
    tip.style.top = `${screen.y + 16}px`;
    tip.hidden = false;
  }

  async function select(index: number): Promise<void> {
    const data = state.data;
    const panel = $("#panel");
    state.selected = index;
    state.related = [];
    scene.mark(index);
    const url = new URL(window.location.href);

    if (index < 0 || !data) {
      panel.hidden = true;
      scene.setLinks(-1, []);
      url.searchParams.delete("story");
      window.history.replaceState(null, "", url);
      return;
    }

    url.searchParams.set("story", data.ids[index]);
    window.history.replaceState(null, "", url);
    // Shown whatever is in focus, its arcs to come.
    scene.setLinks(index, []);
    scene.flyTo(data.positions[index * 3], data.positions[index * 3 + 1], data.positions[index * 3 + 2], 3.2);

    panel.hidden = false;
    const hero = data.images[index];
    panel.innerHTML = `
      <button type="button" class="close" aria-label="${escape(T.close)}">×</button>
      ${hero ? `<figure class="photo-hero"><button type="button" class="photo-open" aria-label="${escape(T.openPhoto)}"><img id="panel-photo" src="${escape(hero)}" alt="" decoding="async" fetchpriority="high" /></button><figcaption id="panel-photo-caption" hidden></figcaption></figure>` : ""}
      ${data.group[index] === NO_GROUP
        ? `<p class="hud-label" style="color:#8a90a6">${T.notPlaced}</p>`
        : `<p class="hud-label"><button type="button" class="concept tag" data-section="${data.group[index]}" style="--tag:${TAGS[data.group[index]]}" title="${escape(T.sectionTitle)}">${escape(sectionName(data.groups[data.group[index]].key, data.groups[data.group[index]].name))}</button></p>`}
      <h2>${escape(data.titles[index])}</h2>
      <p class="muted"><button type="button" class="concept" data-source="${data.sourceOf[index]}" title="${escape(T.itsStories)}">${escape(data.sources[data.sourceOf[index]])}</button>${data.days[index] ? ` · ${dayText(data.days[index])}` : ""}</p>
      <section id="panel-story" hidden></section>
      <p class="read-links" id="panel-read"></p>
      <div id="panel-links"><p class="muted">${T.tracing}</p></div>`;
    panel.querySelector(".close")!.addEventListener("click", () => void select(-1));
    bindConcepts(panel);
    let main: Photo | null = hero ? { src: hero, thumb: data.thumbs[index], full: null, alt: null, caption: null, featured: true } : null;
    panel.querySelector(".photo-open")?.addEventListener("click", () => {
      // main's addresses are resolved already (photoUrl), once.
      if (main) openPhoto(main.full ?? main.src, main.alt ?? data.titles[index], main.caption);
    });
    syncPhotos();

    // Its opening comes alongside, and only shown if it comes: a story with
    // none of ours (another outlet's) answers 404, an error nothing at all.
    // With it, the link under it reads "the whole story".
    let opened = false;
    const readWhole = () => {
      const link = document.querySelector<HTMLAnchorElement>("#panel-read a[data-web]");
      if (opened && link) link.textContent = T.readWholeOn(link.dataset.web!);
    };
    api
      .text(data.ids[index])
      .then((text) => {
        if (!text || state.selected !== index || !text.paragraphs.length) return;
        const section = $("#panel-story");
        section.innerHTML = storyText(text);
        section.hidden = false;
        opened = true;
        readWhole();
      })
      .catch(() => undefined);

    let links: Links;
    try {
      links = await api.links(data.ids[index]);
    } catch (error) {
      $("#panel-links").innerHTML = `<p class="error">${escape(T.linksFailed((error as Error).message))}</p>`;
      return;
    }
    if (state.selected !== index) return;

    // The article itself, on the web where it was published (23 Nov: "if you
    // click to the article link it should be linked with the actual web");
    // the newsroom's reader page beside it only when it has the story.
    const web = webUrl(links.url);
    const reader = links.readerPage !== false && READER !== null;
    $("#panel-read").innerHTML = [
      web ? `<a class="primary-link" data-web="${escape(hostOf(web))}" href="${escape(web)}" target="_blank" rel="noopener noreferrer">${escape(T.readOn(hostOf(web)))}</a>` : "",
      reader ? `<a class="${web ? "secondary-link" : "primary-link"}" href="${READER}/reader/${data.ids[index]}">${web ? T.itsChecks : T.readWithChecks}</a>` : "",
    ]
      .filter(Boolean)
      .join("");
    readWhole();

    // The photos, as served: the main one's alt and caption, and the rest of the post's.
    const photos = (links.photos ?? [])
      .map((photo) => ({ ...photo, src: photoUrl(photo.src)!, thumb: photoUrl(photo.thumb), full: photoUrl(photo.full) }))
      .filter((photo) => photo.src);
    if (main && photos[0]) {
      main = photos[0];
      const image = $<HTMLImageElement>("#panel-photo");
      // The panel's own size, 768 px, where the screen needs it: the 480 px
      // one it opened with (already in the cache from the hover) stays on a
      // plain screen or a phone.
      const small = photoUrl(photos[0].small);
      if (small && main.src !== small) {
        image.sizes = "(max-width: 640px) 100vw, 26rem";
        image.srcset = `${small} 480w, ${main.src} 768w`;
      }
      image.alt = main.alt ?? "";
      const caption = $("#panel-photo-caption");
      caption.textContent = main.caption ?? "";
      caption.hidden = !main.caption;
    }
    // How it connects (web.ts): the names it shares and the stories they
    // reach. The arcs in space go to those same stories; only a story that
    // shares no name falls back on the backend's, joined by a topic. Only
    // to stories on the map: until 2026-12-14 one the map did not show got
    // an arc to where it would have been, to no star.
    const connections = storyWeb(data, index);
    state.related = connections.stories.length
      ? connections.stories.map((story) => story.index)
      : links.related.map((r) => data.indexOf.get(r.id)).filter((j): j is number => j !== undefined);
    scene.setLinks(index, state.related);
    syncPhotos();
    const colorOf = (j: number) => (data.group[j] === NO_GROUP ? "#8a90a6" : COLORS[data.group[j]]);
    const viaOf = (v: { kind: string; via: string }) =>
      v.kind === "entity" ? T.bothName([v.via]) : v.kind === "topic" ? T.bothAbout(topicName(topicKeyOf(v.via) ?? "", v.via)) : v.kind === "claim" ? T.sameClaim : T.sharedSource;

    const gallery = photos.slice(main ? 1 : 0);
    $("#panel-links").innerHTML = `
      ${connections.stories.length
        ? `<p class="hud-label">${T.howItConnects}</p>
           <figure class="web-figure">${webSvg(connections, { title: (j) => data.titles[j], color: colorOf })}<figcaption id="web-caption" aria-live="polite"></figcaption></figure>
           <p class="muted small">${escape(T.webNote(connections.names.length, connections.stories.length, connections.reachable))}</p>
           <ol class="related with-thumbs">${connections.stories.map((story) => `<li>${thumb(data.thumbs[story.index])}<div><button type="button" class="link" data-story="${data.ids[story.index]}">${escape(data.titles[story.index])}</button><span class="muted"> ${escape(viaText(connections, story.via))}</span></div></li>`).join("")}</ol>`
        : `<p class="hud-label">${T.connected}</p>
           ${links.related.length ? `<p class="muted small">${T.noSharedName}</p><ol class="related with-thumbs">${links.related.map((r) => `<li>${thumb(photoUrl(r.thumb))}<div><button type="button" class="link" data-story="${r.id}">${escape(r.title)}</button><span class="muted"> ${escape(r.via.slice(0, 2).map(viaOf).join("; "))}</span></div></li>`).join("")}</ol>` : `<p class="muted">${T.nothingShared}</p>`}`}
      ${gallery.length ? `<p class="hud-label">${T.itsPhotos}</p><div class="gallery">${gallery.map((photo, g) => `<button type="button" class="gallery-photo" data-photo="${g}" aria-label="${escape(photo.alt ?? photo.caption ?? T.aPhoto)}"><img src="${escape(photo.thumb ?? photo.src)}" alt="" loading="lazy" decoding="async" /></button>`).join("")}</div>` : ""}
      ${data.site || !links.topics.length ? "" : `<p class="hud-label">${T.topics}</p>
      <div class="chips">${links.topics.map((t) => `<button type="button" class="chip" data-topic="${escape(t.key)}">${escape(topicName(t.key, t.name))}</button>`).join("")}</div>`}
      ${links.entities.length ? `<p class="hud-label">${T.names}</p><div class="chips">${links.entities.map((e) => `<button type="button" class="chip" data-entity="${escape(e.key)}">${escape(e.name)}${e.articles > 1 ? ` · ${e.articles}` : ""}</button>`).join("")}</div>` : ""}
      ${links.wordpress ? wordpressLabels(links.wordpress, labelOf, data.site) : ""}`;

    const caption = document.querySelector<HTMLElement>("#web-caption");
    const idle = `<span class="muted">${escape(T.pointAt)}</span>`;
    if (caption) {
      caption.innerHTML = idle;
      bindWeb($("#panel-links"), caption, idle);
    }
    $("#panel-links").querySelectorAll<SVGGElement>(".web-node.story").forEach((node) => {
      const go = () => void select(Number(node.dataset.storyIndex));
      node.addEventListener("click", go);
      node.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          go();
        }
      });
    });
    $("#panel-links").querySelectorAll<SVGGElement>(".web-node.name").forEach((node) => {
      node.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          focusEntity(node.dataset.entity!);
        }
      });
    });

    $("#panel-links").querySelectorAll<HTMLButtonElement>("[data-photo]").forEach((b) =>
      b.addEventListener("click", () => {
        const photo = gallery[Number(b.dataset.photo)];
        openPhoto(photo.full ?? photo.src, photo.alt ?? data.titles[index], photo.caption);
      }),
    );

    $("#panel-links").querySelectorAll<HTMLButtonElement>("[data-story]").forEach((b) =>
      b.addEventListener("click", () => {
        const j = data.indexOf.get(b.dataset.story!);
        if (j !== undefined) void select(j);
      }),
    );
    bindConcepts($("#panel-links"));
  }

  // ---- search -------------------------------------------------------------

  const input = $<HTMLInputElement>("#search-input");
  const results = $<HTMLUListElement>("#search-results");
  let active = -1;
  let found: SearchResult[] = [];
  let typing = 0;

  function showResults(items: SearchResult[], note: string): void {
    found = items;
    active = -1;
    results.innerHTML =
      items.map((r, i) => `<li role="option" id="result-${i}" data-i="${i}"><span class="kind">${r.kind === "entity" ? T.name : T.story}</span>${escape(r.kind === "entity" ? `${r.name} · ${r.articles}` : r.title ?? "")}<span class="muted"> · ${escape(reasonText(r.reason, topicKeyOf))}</span></li>`).join("") +
      `<li class="note" aria-disabled="true">${escape(items.length ? note : T.nothingMatches)}</li>`;
    results.hidden = false;
    input.setAttribute("aria-expanded", "true");
    results.querySelectorAll<HTMLLIElement>("[data-i]").forEach((li) => {
      li.addEventListener("mousedown", (e) => e.preventDefault());
      li.addEventListener("click", () => choose(found[Number(li.dataset.i)]));
    });
  }

  function choose(result: SearchResult): void {
    results.hidden = true;
    input.setAttribute("aria-expanded", "false");
    const data = state.data!;
    if (result.kind === "article" && result.id && data.indexOf.has(result.id)) void select(data.indexOf.get(result.id)!);
    // Flown to by focusEntity, like a name clicked anywhere else.
    if (result.kind === "entity" && result.key) focusEntity(result.key);
  }

  input.addEventListener("input", () => {
    window.clearTimeout(typing);
    if (!input.value.trim()) {
      results.hidden = true;
      return;
    }
    // Names and words only while typing: no embedding per keystroke.
    typing = window.setTimeout(() => {
      api.search(input.value, false).then((a) => showResults(a.results, STATIC ? T.byNameWord : T.pressEnter)).catch(() => undefined);
    }, 160);
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      active = Math.max(-1, Math.min(found.length - 1, active + (event.key === "ArrowDown" ? 1 : -1)));
      results.querySelectorAll("[data-i]").forEach((li, i) => li.classList.toggle("active", i === active));
      input.setAttribute("aria-activedescendant", active >= 0 ? `result-${active}` : "");
    } else if (event.key === "Enter") {
      event.preventDefault();
      if (active >= 0) choose(found[active]);
      else api.search(input.value, true).then((a) => showResults(a.results, a.semantic === "used" ? T.byNameWordMeaning : T.byNameWord)).catch((e: Error) => showResults([], e.message));
    } else if (event.key === "Escape") {
      results.hidden = true;
      input.blur();
    }
  });
  input.addEventListener("blur", () => setTimeout(() => (results.hidden = true), 150));

  // ---- the list -------------------------------------------------------------

  function openList(): void {
    const data = state.data;
    if (!data) return;
    const shown: number[] = [];
    for (let i = 0; i < data.count && shown.length < 300; i++) {
      if ((!state.strong || state.strong.has(i)) && (state.section === null || data.group[i] === state.section)) shown.push(i);
    }
    $("#list").innerHTML = shown
      .map((i) => `<li>${thumb(data.thumbs[i])}<div><button type="button" class="link" data-story="${data.ids[i]}">${escape(data.titles[i])}</button><span class="muted"> · ${escape(data.sources[data.sourceOf[i]])}${data.days[i] ? ` · ${dayText(data.days[i])}` : ""}${data.group[i] === NO_GROUP ? "" : ` · ${escape(sectionName(data.groups[data.group[i]].key, data.groups[data.group[i]].name))}`}</span></div></li>`)
      .join("");
    // A title opens the story in the universe, like everything else here.
    $("#list").querySelectorAll<HTMLButtonElement>("[data-story]").forEach((b) =>
      b.addEventListener("click", () => {
        close("#list-overlay");
        void select(data.indexOf.get(b.dataset.story!)!);
      }),
    );
    open("#list-overlay");
  }

  // ---- overlays and keys -----------------------------------------------------

  function open(selector: string): void {
    const overlay = $(selector);
    overlay.hidden = false;
    overlay.querySelector<HTMLElement>("button, a, input")?.focus();
  }

  function close(selector: string): void {
    $(selector).hidden = true;
  }

  document.querySelectorAll<HTMLElement>(".overlay").forEach((overlay) => {
    overlay.addEventListener("click", (event) => {
      if (event.target === overlay || (event.target as HTMLElement).closest("[data-close]")) overlay.hidden = true;
    });
  });

  document.addEventListener("keydown", (event) => {
    const typingIn = (event.target as HTMLElement).closest("input, textarea");
    if (event.key === "Escape") {
      document.querySelectorAll<HTMLElement>(".overlay").forEach((o) => (o.hidden = true));
      if (!typingIn) void select(-1);
      return;
    }
    if (typingIn) return;
    if (event.key === "/") {
      event.preventDefault();
      input.focus();
    } else if (event.key === "h") scene.home();
    else if (event.key === "m") motionButton.click();
    else if (event.key === "l") openList();
    else if (event.key === "p") setPhotos(!photosOn);
  });
}
