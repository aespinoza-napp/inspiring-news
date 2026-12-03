/**
 * The reader view: the shapes `GET /reader/articles` and
 * `GET /reader/articles/{id}` return (backend/src/services/reader/views.py),
 * and the few pure helpers both reader pages share.
 *
 * Kept apart from lib/types.ts, which mirrors the operator endpoints:
 * this is a different audience over the same lake, and its shapes change
 * for different reasons. Keep it in sync with views.py all the same.
 */

import type { Edition } from "@/lib/edition";
import type { ReaderText } from "@/lib/readerText";
import { EvidenceStance, QueryKind, Verdict } from "@/lib/types";

/**
 * Where a page asks for the reader's lists and articles, by edition
 * (docs/decisions/editions.md, "The public reader"). The public proxy
 * answers anyone, with the Positive edition only; the Devastating one is an
 * operator's question, through the proxy behind the site password.
 * `path`: "articles", "articles/<id>" or "stories", with its query.
 */
export function readerApi(path: string, edition: Edition = "positive"): string {
  if (edition === "positive") return `/api/reader/${path}`;
  return `/api/newsroom/reader/${path}${path.includes("?") ? "&" : "?"}edition=${edition}`;
}

/** An article's page. Its edition goes with the link: the page asks for it by that. */
export function readerHref(id: string, edition: Edition | null | undefined = "positive"): string {
  return `/reader/${id}${edition === "devastating" ? "?edition=devastating" : ""}`;
}

/**
 * Whether an operator's question was turned away at the door: 401 from
 * Caddy or the backend, or the 404 in plain text Caddy gives where the
 * site has no domain and so no password to ask for.
 */
export function refused(response: Response, edition: Edition): boolean {
  if (edition === "positive") return false;
  return response.status === 401 || !(response.headers.get("content-type") ?? "").includes("json");
}

/**
 * How a claim's check ended. The backend derives it once so the pages
 * phrase it rather than re-deriving it from four fields.
 *
 * - judged: the model weighed real sources and gave a verdict.
 * - ungrounded: it answered, but could not point to a source that bears
 *   it out, so the guardrail made it UNVERIFIED (its answer is kept).
 * - no_evidence: searched, and nothing addressing the claim came back.
 *   A real UNVERIFIED: looked for and not found.
 * - search_unavailable / llm_unreachable / no_answer: failures of ours,
 *   not findings about the claim. Never shown as a verdict.
 */
export type ClaimOutcome =
  | "judged"
  | "ungrounded"
  | "no_evidence"
  | "search_unavailable"
  | "llm_unreachable"
  | "no_answer";

export const NOT_JUDGED: ClaimOutcome[] = ["search_unavailable", "llm_unreachable", "no_answer"];

/** The article's headline verdict: NOT_CHECKED when no claim was judged at all. */
export type DisplayVerdict = Verdict | "NOT_CHECKED";

export interface ReaderVerdictSummary {
  /** What the pipeline decided: worst claim wins. */
  overall: Verdict;
  display: DisplayVerdict;
  /** The pipeline's overall_confidence - an average across the claims' verdicts. */
  confidence: number | null;
  claimsTotal: number;
  claimsChecked: number;
  /** Only claims that were actually judged, by verdict. */
  counts: Partial<Record<Verdict, number>>;
  /** Claims whose check failed on our side, counted apart from the verdicts. */
  notJudged: number;
  searchUnavailable: number;
  llmUnreachable: number;
  noAnswer: number;
  sourcesCited: number;
  /** Fewer anchor claims than an article is meant to be judged by. */
  belowAnchorFloor: boolean;
}

export interface ReaderSourceName {
  id: string | null;
  name: string;
  domain: string;
}

export interface ReaderCard {
  /** Host and path, hashed: stable across re-analyses of the same article. */
  id: string;
  url: string;
  headline: string;
  /** False when `headline` is a stand-in (the URL slug, the lead, the domain). */
  titleExtracted: boolean;
  source: ReaderSourceName;
  language: string | null;
  topic: string | null;
  publishedAt: string | null;
  checkedAt: string | null;
  excerpt: string;
  verdict: ReaderVerdictSummary;
}

export interface ReaderFeed {
  total: number;
  offset: number;
  limit: number;
  items: ReaderCard[];
  /** Counted under the language filter, so a chip says what clicking it shows. */
  topics: { topic: string; count: number }[];
  /** Counted under the topic filter. */
  languages: { language: string; count: number }[];
  /** Why a feed can be empty: nothing analysed, or nothing that passed. */
  lake: { analysed: number; publishable: number };
}

export interface ReaderScores {
  /** What the ranker combined the four below into. */
  relevance: number | null;
  /** How well the page addresses the claim; below the run's floor it is cut. */
  pertinence: number | null;
  semantic: number | null;
  lexical: number | null;
  recency: number | null;
  reliability: number | null;
}

export interface ReaderSource {
  url: string;
  title: string;
  domain: string;
  origin: "web" | "internal";
  publishedAt: string | null;
  snippet: string;
  /** Whether the model relied on it - resolved by index before any reordering. */
  cited: boolean;
  stance: EvidenceStance | null;
  quote: string | null;
  /** False: `scores.reliability` is the default every unrated domain gets. */
  reliabilityKnown: boolean;
  foundBy: QueryKind[];
  scores: ReaderScores;
}

export interface ReaderNotUsed {
  url: string;
  title: string;
  stage: string | null;
  reason: string;
}

export interface ReaderClaim {
  index: number;
  text: string;
  verdict: Verdict;
  confidence: number | null;
  outcome: ClaimOutcome;
  explanation: string;
  /** What the model itself said, when the guardrails changed it. */
  modelVerdict: Verdict | null;
  note: string | null;
  /** Set even when other evidence exists: then it rests on stored articles only. */
  searchUnavailable: boolean;
  independentDomains: number;
  agreements: string[];
  discrepancies: string[];
  sources: ReaderSource[];
  notUsed: ReaderNotUsed[];
  notUsedTotal: number;
  /** What was searched and judged, when the sentence was restated first; absent on older runs. */
  checkedAs?: { statement: string; kind: "fact" | "attributed" | "opinion"; speaker: string | null } | null;
}

export interface ReaderArticle extends ReaderCard {
  author: string | null;
  summary: string;
  topics: { topic: string | null; confidence: number | null }[];
  keywords: string[];
  /** False when the record holding the claims could not be read. */
  claimsAvailable: boolean;
  claims: ReaderClaim[];
  uncheckedClaims: string[];
  uncheckedTotal: number;
  checkedWith: { model: string | null; pipelineVersion: string | null };
}

// ---------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------

/** Worst first, the order the article verdict is decided in. */
export const VERDICT_ORDER: Verdict[] = ["FALSE", "MISLEADING", "UNVERIFIED", "PARTIALLY_TRUE", "TRUE"];

export function percent(value: number | null | undefined): string {
  return value === null || value === undefined ? "–" : `${Math.round(value * 100)}%`;
}

/**
 * A date for the operator pages (drafts): the runtime's locale. The
 * reader's pages use readerText's dateIn, in the page's language.
 */
export function readableDate(iso: string | null): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

/** The badge's verdict; null renders VerdictBadge's "Not checked". */
export function badgeVerdict(summary: ReaderVerdictSummary): Verdict | null {
  return summary.display === "NOT_CHECKED" ? null : summary.display;
}

/** "2 true, 1 unverified" - judged claims only, worst first, in the page's language. */
export function tally(summary: ReaderVerdictSummary, t: ReaderText): string {
  return VERDICT_ORDER.filter((verdict) => summary.counts[verdict])
    .map((verdict) => t.verdictTally(verdict, summary.counts[verdict] ?? 0))
    .join(", ");
}

/** Why claims went unjudged, e.g. "web search failed for 2, the model was unreachable for 1". */
export function notJudgedReasons(summary: ReaderVerdictSummary, t: ReaderText): string {
  return [
    summary.searchUnavailable && t.searchFailedFor(summary.searchUnavailable),
    summary.llmUnreachable && t.modelUnreachableFor(summary.llmUnreachable),
    summary.noAnswer && t.noAnswerFor(summary.noAnswer),
  ]
    .filter(Boolean)
    .join(", ");
}
