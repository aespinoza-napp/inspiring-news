// The universe in the reader's language (2026-12-14, asked for by the
// author: "adapt it to the language of the user that is visiting the web").
// Spanish or English, the first of the browser's languages that is one of
// them (navigator.languages, in the reader's order); neither, the site's own,
// Spanish. `?lang=es` or `?lang=en` in the address chooses, for a link and
// for the browser checks. The stories themselves are the site's, in Spanish,
// and are not translated; their categories and tags are the site's words.

export type Lang = "es" | "en";

function chosen(): Lang {
  const asked = new URLSearchParams(window.location.search).get("lang");
  if (asked === "es" || asked === "en") return asked;
  const languages = navigator.languages?.length ? navigator.languages : [navigator.language ?? ""];
  for (const tag of languages) {
    const primary = (tag || "").toLowerCase().split("-")[0];
    if (primary === "es" || primary === "en") return primary;
  }
  return "es";
}

export const LANG: Lang = chosen();

const EN = {
  description: "Inspiring News Universe: every story inspiringnews.ai publishes, on a floating island of its sections, with its photos and the people, places and organisations that join them, in three dimensions.",
  loading: "Entering Inspiring News Universe…",
  home: "Inspiring News Universe, home",
  searchLabel: "Search stories and names",
  searchPlaceholder: "Search a name, a place, a topic…  ( / )",
  modes: "What to show",
  universe: "Universe",
  lastMonth: "Last month",
  sections: "Sections",
  connections: "Connections",
  networkTitle: "Show or hide the names and their threads",
  namesWhich: "Which names are drawn",
  namesIn: "Names in",
  twoStories: "2+ stories",
  twoStoriesTitle: "Names two stories or more share",
  any: "any",
  anyTitle: "Every name of every story",
  labelsHowMany: "How many names are labelled",
  labels: "Labels",
  few: "few",
  many: "many",
  photos: "Photos",
  photosTitle: "Show or hide the stories' photos floating over them (P)",
  on: "on",
  off: "off",
  wholeView: "⌂ Whole view",
  wholeViewTitle: "The whole universe (H)",
  motion: "◐ Motion",
  motionTitle: "Motion on or off (M)",
  list: "☰ List",
  listTitle: "Every story shown, as a list (L)",
  panel: "The selected story",
  hint: "Drag to turn · scroll to zoom · click a story or its photo",
  listHeading: "The stories shown",
  close: "Close",
  photoDialog: "A story's photo",
  noWebgl: "This browser could not start WebGL, so the universe cannot be drawn.",
  readOnSite: "Read the stories on the site",
  readStories: "Read the stories",
  instead: "instead.",
  notLoaded: "The universe could not be loaded:",
  namedIn: (n: number) => `named in ${n} ${n === 1 ? "story" : "stories"}`,
  named: (name: string) => `named ${name}`,
  namedInLead: "Named in",
  namedTogether: "Named together with it",
  inSameStories: (n: number) => `In ${n} of the same stories`,
  storiesLead: (lead: string, n: number, newest: number) =>
    `${lead} ${n} ${n === 1 ? "story" : "stories"}${n > newest ? `; the ${newest} newest` : ""}${n ? ":" : "."}`,
  name: "Name",
  topic: "Topic",
  about: (name: string) => `about ${name}`,
  aboutLead: "About it:",
  section: "Section",
  inSection: (name: string) => `in ${name}`,
  inLead: "In it:",
  source: "Source",
  from: (name: string) => `from ${name}`,
  fromLead: "Published by it:",
  tagOnSite: "Tag on the site",
  categoryOnSite: "Category on the site",
  labelled: (name: string) => `labelled ${name} on the site`,
  labelledLead: "Labelled with it:",
  shown: (shown: string, count: string) => `${shown} of ${count} stories`,
  theLastMonth: "the last month",
  wholeUniverse: "the whole universe",
  toToday: (start: string) => `${start} to today`,
  nothingThisMonth: (start: string, end: string) => `nothing this month: ${start} to ${end}`,
  notPlaced: "Not placed",
  sectionTitle: "The section in the universe",
  itsStories: "Its stories in the universe",
  openPhoto: "Open the photo",
  tracing: "Tracing its connections…",
  linksFailed: (message: string) => `Its connections could not be loaded (${message}).`,
  readOn: (host: string) => `Read it on ${host} ↗`,
  readWholeOn: (host: string) => `Read the whole story on ${host} ↗`,
  itsChecks: "Its checks →",
  readWithChecks: "Read the story and its checks →",
  theStory: "The story",
  words: (n: string) => `${n} words`,
  howItConnects: "How it connects",
  webNote: (names: number, closest: number, reachable: number) =>
    `${names} ${names === 1 ? "name" : "names"} it shares, and the ${closest} closest of the ${reachable} ${reachable === 1 ? "story" : "stories"} they reach. A rare name joins two stories more than a common one.`,
  bothName: (names: string[]) => `both name ${names.length > 2 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : names.join(" and ")}`,
  connected: "Connected",
  noSharedName: "It shares no name with another story yet; these are joined to it by a topic or a claim.",
  bothAbout: (name: string) => `both about ${name}`,
  sameClaim: "the same claim",
  sharedSource: "a shared source",
  nothingShared: "Nothing else published shares a claim, a source, a name or a topic with it yet.",
  itsPhotos: "Its photos",
  aPhoto: "A photo of the story",
  topics: "Topics",
  names: "Names",
  onTheSite: "On the WordPress site",
  siteLabels: "Its categories and tags on the site",
  labelsPointTo: "Its labels point to",
  placedByLabels: "Placed by these labels: our classifier gave it no topic.",
  pointAt: "Point at a story or a name; click to go to it.",
  story: "Story",
  nothingMatches: "Nothing published matches.",
  pressEnter: "Press Enter to search by meaning too.",
  byNameWord: "By name and word.",
  byNameWordMeaning: "By name, word and meaning.",
  theName: "the name",
  similarName: "a similar name",
  inTitle: "in the title",
  closeInMeaning: (score: string) => `close in meaning (${score})`,
  webStory: (title: string, via: string) => `${title}. Both name ${via}.`,
  webVia: (via: string) => `Both name ${via}`,
  webName: (name: string, n: number) => `${name}, named in ${n} stories`,
  webNamedIn: (n: number) => `Named in ${n} stories`,
  webLabel: (names: number, stories: number) => `How this story connects: ${names} names it shares, ${stories} stories they reach`,
  tooMany: (wait: string | null) => `Too many requests from here; try again in ${wait ? `${wait} s` : "a moment"}.`,
  failed: (status: number) => `The request failed (${status}).`,
  otherVersion: "This universe and its data are not of the same version; reload the page.",
};

type Strings = typeof EN;

const ES: Strings = {
  description: "Inspiring News Universe: todas las historias que publica inspiringnews.ai, en una isla flotante de sus secciones, con sus fotos y las personas, lugares y organizaciones que las unen, en tres dimensiones.",
  loading: "Entrando en Inspiring News Universe…",
  home: "Inspiring News Universe, inicio",
  searchLabel: "Busca historias y nombres",
  searchPlaceholder: "Busca un nombre, un lugar, un tema…  ( / )",
  modes: "Qué mostrar",
  universe: "Universo",
  lastMonth: "Último mes",
  sections: "Secciones",
  connections: "Conexiones",
  networkTitle: "Muestra u oculta los nombres y sus hilos",
  namesWhich: "Qué nombres se dibujan",
  namesIn: "Nombres en",
  twoStories: "2+ historias",
  twoStoriesTitle: "Nombres que comparten dos historias o más",
  any: "todas",
  anyTitle: "Todos los nombres de todas las historias",
  labelsHowMany: "Cuántos nombres llevan etiqueta",
  labels: "Etiquetas",
  few: "pocas",
  many: "muchas",
  photos: "Fotos",
  photosTitle: "Muestra u oculta las fotos que flotan sobre las historias (P)",
  on: "sí",
  off: "no",
  wholeView: "⌂ Vista completa",
  wholeViewTitle: "Todo el universo (H)",
  motion: "◐ Movimiento",
  motionTitle: "Movimiento sí o no (M)",
  list: "☰ Lista",
  listTitle: "Todas las historias que se ven, en una lista (L)",
  panel: "La historia elegida",
  hint: "Arrastra para girar · rueda para acercar · pulsa una historia o su foto",
  listHeading: "Las historias que se ven",
  close: "Cerrar",
  photoDialog: "La foto de una historia",
  noWebgl: "Este navegador no ha podido iniciar WebGL, así que el universo no se puede dibujar.",
  readOnSite: "Lee las historias en la web",
  readStories: "Lee las historias",
  instead: "en su lugar.",
  notLoaded: "No se ha podido cargar el universo:",
  namedIn: (n: number) => `en ${n} ${n === 1 ? "historia" : "historias"}`,
  named: (name: string) => `con ${name}`,
  namedInLead: "Aparece en",
  namedTogether: "Aparece junto a",
  inSameStories: (n: number) => `En ${n} de las mismas historias`,
  storiesLead: (lead: string, n: number, newest: number) =>
    `${lead} ${n} ${n === 1 ? "historia" : "historias"}${n > newest ? `; las ${newest} más recientes` : ""}${n ? ":" : "."}`,
  name: "Nombre",
  topic: "Tema",
  about: (name: string) => `sobre ${name}`,
  aboutLead: "Sobre él:",
  section: "Sección",
  inSection: (name: string) => `en ${name}`,
  inLead: "En ella:",
  source: "Fuente",
  from: (name: string) => `de ${name}`,
  fromLead: "Publicadas por ella:",
  tagOnSite: "Etiqueta en la web",
  categoryOnSite: "Categoría en la web",
  labelled: (name: string) => `con ${name} en la web`,
  labelledLead: "Con ella:",
  shown: (shown: string, count: string) => `${shown} de ${count} historias`,
  theLastMonth: "el último mes",
  wholeUniverse: "todo el universo",
  toToday: (start: string) => `del ${start} a hoy`,
  nothingThisMonth: (start: string, end: string) => `nada este mes: del ${start} al ${end}`,
  notPlaced: "Sin sección",
  sectionTitle: "La sección en el universo",
  itsStories: "Sus historias en el universo",
  openPhoto: "Abre la foto",
  tracing: "Buscando sus conexiones…",
  linksFailed: (message: string) => `No se han podido cargar sus conexiones (${message}).`,
  readOn: (host: string) => `Léela en ${host} ↗`,
  readWholeOn: (host: string) => `Lee la historia completa en ${host} ↗`,
  itsChecks: "Sus comprobaciones →",
  readWithChecks: "Lee la historia y sus comprobaciones →",
  theStory: "La historia",
  words: (n: string) => `${n} palabras`,
  howItConnects: "Cómo se conecta",
  webNote: (names: number, closest: number, reachable: number) =>
    `${names} ${names === 1 ? "nombre" : "nombres"} que comparte, y ${closest === 1 ? "la más cercana" : `las ${closest} más cercanas`} de ${reachable === 1 ? "la historia" : `las ${reachable} historias`} a las que llegan. Un nombre poco común une dos historias más que uno frecuente.`,
  bothName: (names: string[]) => `las dos nombran a ${names.length > 2 ? `${names.slice(0, -1).join(", ")} y ${names[names.length - 1]}` : names.join(" y ")}`,
  connected: "Conectadas",
  noSharedName: "Aún no comparte ningún nombre con otra historia; a estas la une un tema o una afirmación.",
  bothAbout: (name: string) => `las dos sobre ${name}`,
  sameClaim: "la misma afirmación",
  sharedSource: "una fuente en común",
  nothingShared: "Nada más de lo publicado comparte aún con ella una afirmación, una fuente, un nombre o un tema.",
  itsPhotos: "Sus fotos",
  aPhoto: "Una foto de la historia",
  topics: "Temas",
  names: "Nombres",
  onTheSite: "En la web de WordPress",
  siteLabels: "Sus categorías y etiquetas en la web",
  labelsPointTo: "Sus etiquetas apuntan a",
  placedByLabels: "La sitúan estas etiquetas: nuestro clasificador no le dio ningún tema.",
  pointAt: "Señala una historia o un nombre; púlsalo para ir a él.",
  story: "Historia",
  nothingMatches: "Nada de lo publicado coincide.",
  pressEnter: "Pulsa Intro para buscar también por significado.",
  byNameWord: "Por nombre y palabra.",
  byNameWordMeaning: "Por nombre, palabra y significado.",
  theName: "el nombre",
  similarName: "un nombre parecido",
  inTitle: "en el título",
  closeInMeaning: (score: string) => `de sentido parecido (${score})`,
  webStory: (title: string, via: string) => `${title}. Las dos nombran a ${via}.`,
  webVia: (via: string) => `Las dos nombran a ${via}`,
  webName: (name: string, n: number) => `${name}, en ${n} historias`,
  webNamedIn: (n: number) => `En ${n} historias`,
  webLabel: (names: number, stories: number) => `Cómo se conecta esta historia: ${names} nombres que comparte, ${stories} historias a las que llegan`,
  tooMany: (wait: string | null) => `Demasiadas peticiones desde aquí; vuelve a intentarlo ${wait ? `en ${wait} s` : "dentro de un momento"}.`,
  failed: (status: number) => `La petición ha fallado (${status}).`,
  otherVersion: "Este universo y sus datos no son de la misma versión; recarga la página.",
};

export const T: Strings = LANG === "es" ? ES : EN;

// The kinds of name (scene.ts KINDS), by key: plural for the legend, one for a name.
const KIND_NAMES: Record<Lang, Record<string, [string, string]>> = {
  en: { place: ["Places", "Place"], company: ["Organisations", "Organisation"], person: ["People", "Person"], brand: ["Brands", "Brand"], event: ["Events", "Event"] },
  es: { place: ["Lugares", "Lugar"], company: ["Organizaciones", "Organización"], person: ["Personas", "Persona"], brand: ["Marcas", "Marca"], event: ["Eventos", "Evento"] },
};

export function kindName(key: string, one = false): string {
  const names = KIND_NAMES[LANG][key];
  return names ? names[one ? 1 : 0] : key;
}

// The sections, the site's (site_layout.py) and our classifier's groups
// (topics.py), by key; one the universe does not know keeps the map's name.
const SECTION_NAMES: Record<Lang, Record<string, string>> = {
  es: {
    sociedad: "Sociedad", ciencia: "Ciencia", tecnologia: "Tecnología", salud: "Salud", "medio-ambiente": "Medio ambiente",
    cultura: "Cultura", "buenas-de-la-semana": "Buenas de la semana",
    society: "Sociedad", science: "Ciencia", environment: "Medio ambiente", culture: "Cultura", health: "Salud",
  },
  en: {
    sociedad: "Society", ciencia: "Science", tecnologia: "Technology", salud: "Health", "medio-ambiente": "Environment",
    cultura: "Culture", "buenas-de-la-semana": "Good news of the week",
    society: "Society", science: "Science", environment: "Environment", culture: "Culture", health: "Health",
  },
};

export function sectionName(key: string, fallback: string): string {
  return SECTION_NAMES[LANG][key] ?? fallback;
}

// Our 23 topics in Spanish (topics.py names them in English).
const TOPIC_NAMES_ES: Record<string, string> = {
  education: "Educación", community: "Comunidad e impacto social", employment: "Empleo", cities: "Ciudades y sociedad",
  space: "Espacio", technology: "Tecnología", research: "Investigación científica", biology: "Biología",
  climate: "Clima", nature: "Naturaleza y biodiversidad", energy: "Energía", sustainability: "Sostenibilidad",
  food: "Alimentación y agricultura", arts: "Artes", entertainment: "Entretenimiento", heritage: "Historia y patrimonio",
  literature: "Literatura", inspiration: "Historias inspiradoras", medicine: "Medicina", mental_health: "Salud mental",
  nutrition: "Nutrición", fitness: "Deporte y forma física", public_health: "Salud pública",
};

export function topicName(key: string, fallback: string): string {
  return LANG === "es" ? (TOPIC_NAMES_ES[key] ?? fallback) : fallback;
}

// Why a search found what it found, as the backend says it (search.py, and
// offline.ts in the browser, both in English): in the reader's language.
// `topicKeyOf` turns a topic's English name back into its key.
export function reasonText(reason: string, topicKeyOf: (name: string) => string | undefined): string {
  if (LANG === "en") return reason;
  if (reason === "the name") return T.theName;
  if (reason === "a similar name") return T.similarName;
  if (reason === "in the title") return T.inTitle;
  const about = /^about (.+)$/.exec(reason);
  if (about) {
    const key = topicKeyOf(about[1]);
    return T.about(key ? topicName(key, about[1]) : about[1]);
  }
  const meaning = /^close in meaning \((.+)\)$/.exec(reason);
  if (meaning) return T.closeInMeaning(meaning[1]);
  return reason;
}

// A story's day (YYYY-MM-DD, Madrid's) as the reader writes dates.
const DAYS = new Intl.DateTimeFormat(LANG === "es" ? "es-ES" : "en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export function dayText(day: string | null | undefined): string {
  if (!day) return "";
  const date = new Date(`${day}T12:00:00Z`);
  return Number.isNaN(date.getTime()) ? day : DAYS.format(date);
}

export function count(n: number): string {
  return n.toLocaleString(LANG === "es" ? "es-ES" : "en-GB");
}

// The page's own words (index.astro), each element naming its string:
// data-i18n its text, data-i18n-title, -label (aria-label) and
// -placeholder its attributes.
export function translatePage(): void {
  document.documentElement.lang = LANG;
  const strings = T as unknown as Record<string, unknown>;
  const text = (key: string | undefined) => (key && typeof strings[key] === "string" ? (strings[key] as string) : null);
  document.querySelectorAll<HTMLElement>("[data-i18n]").forEach((element) => {
    const value = text(element.dataset.i18n);
    if (value !== null) element.textContent = value;
  });
  for (const [data, attribute] of [["i18nTitle", "title"], ["i18nLabel", "aria-label"], ["i18nPlaceholder", "placeholder"]] as const) {
    document.querySelectorAll<HTMLElement>(`[data-${data.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}]`).forEach((element) => {
      const value = text(element.dataset[data]);
      if (value !== null) element.setAttribute(attribute, value);
    });
  }
  document.querySelector('meta[name="description"]')?.setAttribute("content", T.description);
}
