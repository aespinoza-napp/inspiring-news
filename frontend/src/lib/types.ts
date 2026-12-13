import type { Edition } from "@/lib/edition";

/** One of a topic's own keywords, scored against the article. */
export interface TopicKeyword {
  keyword: string;
  /** Cosine similarity to the whole article - only the order is meaningful. */
  score: number;
  /** Literal occurrences in the text; often 0 (the lists are English). */
  mentions: number;
}

export interface TopicPrediction {
  topic: string;
  confidence: number;
  probability: number;
  /** The topic's keywords, closest to the article first. */
  keywords?: TopicKeyword[];
}

export type Verdict =
  | "TRUE"
  /** Central assertion holds, but a source contradicts a detail of it. */
  | "PARTIALLY_TRUE"
  | "FALSE"
  | "MISLEADING"
  | "UNVERIFIED";

/** What one specific source says about a claim. */
// "silent": on the claim's subject, says nothing on its point (VERIFIER_RULES=stated).
export type EvidenceStance = "supports" | "contradicts" | "unrelated" | "silent";

export type PipelineStage =
  | "admission_filter"
  | "claim_selection"
  | "evidence_retrieval"
  | "evidence_ranking"
  | "llm_verification"
  | "confidence_recalibration"
  | "aggregation";

export type EvidenceOrigin = "web" | "internal";

/**
 * Which question one of a claim's search queries asks. The anchor query
 * alone retrieves the claim's subject, which is how a claim mentioning
 * ACME came back with pages on the Greek etymology of the word.
 */
// "specifics" only under the backend's query_plan=checkable (2026-11-04):
// the claim's figures, dates and identifiers, asked in the refutation's place.
export type QueryKind = "anchor" | "proposition" | "refutation" | "specifics";

export interface RejectedSource {
  url: string;
  title: string;
  origin: EvidenceOrigin;
  stage: PipelineStage;
  reason: string;
  score: number | null;
}

export interface EvidenceItem {
  url: string;
  title: string;
  origin: EvidenceOrigin;
  relevanceScore: number | null;
  sourceReliability: number | null;
  publishedAt: string | null;
  cited: boolean;
  /** Registrable domain - two items sharing one are not independent. */
  domain?: string | null;
  /** Which SearXNG engines surfaced this result. */
  engines?: string[];
  /**
   * Which of the claim's queries returned this page. A hit only the
   * anchor query found is about the claim's subject; one the proposition
   * query found too is about what the claim actually asserts.
   */
  foundBy?: QueryKind[];
  /** Reciprocal-rank fusion score - how much those queries agreed. */
  fusionScore?: number | null;
  /**
   * The four factors behind relevanceScore. Retained so the UI can say
   * why one source outranked another instead of only that it did.
   */
  semanticScore?: number | null;
  /** How much of the claim's own vocabulary the source contains. */
  lexicalScore?: number | null;
  /**
   * Whether the source addresses the claim at all, as opposed to how
   * highly it ranks among those that do. Below the run's threshold a
   * source is cut before verification and appears under rejectedSources.
   */
  pertinenceScore?: number | null;
  recencyScore?: number | null;
  reliabilityScore?: number | null;
  /**
   * False when reliabilityScore is only the default for a domain nobody
   * has rated, not a rating - it should not be drawn like one.
   */
  reliabilityKnown?: boolean;
  stance?: EvidenceStance | null;
  /** Only set when the span was found verbatim in the source. */
  quote?: string | null;
}

/**
 * What a claim was checked *as* (backend services/fact_checker/
 * restatement.py, CLAIM_RESTATEMENT=standalone): the sentence made
 * self-contained, and the one statement that was searched and judged. For
 * reported speech that is the fact inside the quote, not whether it was
 * said. `used: false` means the sentence was checked as written, and
 * `note` says why (an opinion, an invented figure, the model down...).
 */
export interface ClaimRestatement {
  kind: "fact" | "attributed" | "opinion";
  speaker: string | null;
  standalone: string;
  checkable: string;
  questions: string[];
  used: boolean;
  note: string | null;
}

export interface ClaimResult {
  text: string;
  confidence: number;
  verdict: Verdict | null;
  explanation: string | null;
  evidenceCount: number;
  evidence?: EvidenceItem[];
  rejectedSources?: RejectedSource[];
  reachedStage?: PipelineStage;
  stageNote?: string | null;
  rawVerdict?: Verdict | null;
  rawConfidence?: number | null;
  /** What the sources confirm, and where they diverge. */
  agreements?: string[];
  discrepancies?: string[];
  /** Distinct domains backing this claim, not raw evidence count. */
  independentDomains?: number;
  /** The first verdict, when a second, wider search replaced it. */
  secondLook?: SecondLook | null;
  /** What the sentence was checked as; absent before 2026-11-03 or with restating off. */
  restatement?: ClaimRestatement | null;
}

/** backend/src/services/fact_checker/second_look.py */
export interface SecondLook {
  trigger: "unverified" | "low_confidence" | string;
  firstVerdict: Verdict;
  firstConfidence: number;
  firstExplanation: string;
  queries: string[];
  newEvidence: number;
  searchUnavailable: boolean;
}

export interface ValidityInfo {
  isValid: boolean;
  isDuplicate: boolean;
  reasons: string[];
  // Admission's topic and tone gates, removed on 2026-12-10 (it is the
  // duplicate check alone since; cache schema 17): only a result from
  // before carries them.
  hasTopic?: boolean;
  impactScore?: number;
  impactReasons?: string[];
  failedStage?: PipelineStage | null;
}

export interface SentimentScores {
  label: string;
  positive: number;
  neutral: number;
  negative: number;
  polarity: number;
  subjectivity: number;
  confidence: number;
  emotionalIntensity: number;
}

export interface QualityScores {
  readability: number;
  objectivity: number;
  constructiveness: number;
  inspirationalScore: number;
  hopefulness: number;
  societalImpact: number;
  novelty: number;
}

export interface FactCheckSummary {
  overallVerdict: Verdict;
  overallConfidence: number;
  claimsTotal: number;
  claimsChecked: number;
  /**
   * The article yielded fewer anchor claims than the run required, so
   * the verdict rests on less than it should. A caveat on the whole
   * report rather than on any single claim.
   */
  belowAnchorFloor?: boolean;
  /**
   * What was found, apart from how much could be checked (cache schema
   * 13): the worst verdict among the claims that reached a definitive
   * one (null when none did), and how the others ended. overallVerdict
   * is worst-claim-wins over every claim, UNVERIFIED and outages included.
   * Absent from results cached before schema 13.
   */
  foundVerdict?: Verdict | null;
  claimsJudged?: number;
  claimsUnverified?: number;
  claimsNotChecked?: number;
}

/**
 * Per-run threshold overrides. Send only the knobs you want to change -
 * anything omitted falls back to the backend's environment default
 * (settings.*). Field names mirror the backend's ThresholdOverrides;
 * out-of-range or unknown names come back as a 422.
 */
export interface ThresholdOverrides {
  /** The edition the run is for (backend src/config/editions.py): its topic labels and tone gate. */
  edition?: Edition;
  /** Restate each claim as a standalone, checkable statement before searching it (backend restatement.py). */
  claim_restatement?: "off" | "standalone";
  opinion_claims?: "attribution" | "as_written";
  devastation_min_score?: number;
  topic_classifier_threshold?: number;
  entity_threshold?: number;
  claim_min_confidence?: number;
  opinion_max_score?: number;
  min_body_length?: number;
  topic_min_confidence?: number;
  positive_impact_min_score?: number;
  /** Whether low objectivity / strong negative sentiment reject outright. */
  positive_impact_hard_fail_enabled?: boolean;
  duplicate_threshold?: number;
  relatedness_threshold?: number;
  anchor_claims_min?: number;
  anchor_claims_max?: number;
  min_independent_domains?: number;
  claim_dedup_threshold?: number;
  evidence_fetch_candidates?: number;
  max_evidence_per_claim?: number;
  min_evidence_for_verdict?: number;
  evidence_min_pertinence?: number;
  /** A second, wider search for a verdict in doubt (second_look.py). */
  second_look_enabled?: boolean;
  second_look_below_confidence?: number;
}

/** The fully-resolved set a run actually used: defaults + overrides. */
export type ResolvedThresholds = Required<ThresholdOverrides>;

/**
 * Where this run was written in the backend's three storage layers, and
 * whether the article cleared the editorial bar. `null` when the backend
 * has persistence switched off (settings.LAKE_ENABLED).
 */
export interface StorageInfo {
  /** True only when all three layers were written. */
  persisted: boolean;
  runId?: string;
  contentHash?: string;
  publishable?: boolean;
  /**
   * Record id per layer, or null for a layer whose write failed - the
   * layers are written independently as each stage completes, so one
   * failing does not stop the others.
   */
  records?: {
    raw: string | null;
    processed: string | null;
    exploitation: string | null;
  };
  error?: string;
}

export interface AnalysisResult {
  url: string;
  title?: string;
  error?: string;
  cached?: boolean;
  keywords?: string[];
  entities?: Record<string, string[]>;
  topics?: TopicPrediction[];
  sentiment?: SentimentScores;
  quality?: QualityScores;
  claims?: ClaimResult[];
  validity?: ValidityInfo;
  factCheck?: FactCheckSummary;
  storage?: StorageInfo | null;
  thresholds?: ResolvedThresholds;
}

export interface AnalyzeResponse {
  results: AnalysisResult[];
}

export type JobStatus = "queued" | "running" | "done" | "failed";

export interface PhaseEvent {
  phase: string;
  data: Record<string, unknown>;
  at: string;
}

export interface AnalysisJob {
  jobId: string;
  /** For a claim check, the claim text itself. */
  url: string;
  /** "claim" for POST /verify-claim, otherwise a full article run. */
  kind?: "article" | "claim";
  status: JobStatus;
  events: PhaseEvent[];
  /** Total events, even when `events` was left out of a list response. */
  eventCount?: number;
  result: AnalysisResult | null;
  error: string | null;
  createdAt?: string;
  updatedAt?: string;
}

/** GET /analyze/jobs - what is running now and what ran recently. */
export interface LiveJobsResponse {
  jobs: AnalysisJob[];
}

/**
 * POST /analyze/jobs/batch - bulk form of POST /analyze/jobs. One entry
 * per input url, in input order; two urls that dedupe onto the same
 * backend job (identical url, or one already in flight) share a jobId.
 */
export interface BatchJobRef {
  url: string;
  jobId: string;
}

export interface CreateAnalysisJobsBatchResponse {
  jobs: BatchJobRef[];
}

/**
 * GET /analyze/jobs/batch?ids=... - one entry per requested job id.
 * "not_found" only happens after a backend restart (the in-memory job
 * store is single-process and does not survive one).
 */
export type BatchJobStatusEntry =
  | AnalysisJob
  | { jobId: string; status: "not_found" };

export interface AnalysisJobsBatchStatusResponse {
  jobs: BatchJobStatusEntry[];
}

export interface CorrectionMetric {
  score: number;
  summary: string;
  issues: string[];
  // The review model's own score, when the review set it aside because it
  // contradicted the model's summary (backend draft_reviewer.follow_the_check).
  reported?: number | null;
}

export interface CorrectionReport {
  grammar: CorrectionMetric;
  factConsistency: CorrectionMetric;
  coverageVerification: CorrectionMetric;
  seo: CorrectionMetric;
  readability: CorrectionMetric;
  hallucinationIndex: CorrectionMetric;
  style: CorrectionMetric;
}


/**
 * POST /verify-claim - one claim checked on its own, with no article
 * around it. Runs the same verification stage the article pipeline uses,
 * so the verdict matches what a full run would produce for that claim.
 */
export interface ClaimEvidence {
  url: string;
  title: string;
  snippet?: string;
  origin: EvidenceOrigin;
  relevanceScore?: number | null;
  sourceReliability?: number | null;
  publishedAt?: string | null;
  cited: boolean;
}

export interface ClaimVerification {
  claim: string;
  entities: Record<string, string[]>;
  verdict: Verdict;
  confidence: number;
  explanation: string;
  evidenceCount: number;
  evidence: ClaimEvidence[];
  rejectedSources: RejectedSource[];
  reachedStage: PipelineStage;
  stageNote: string | null;
  /**
   * What the LLM said before the confidence scorer recalibrated it. It
   * differs from `verdict` exactly when the verdict was forced down -
   * no evidence retrieved, or a definitive answer citing nothing.
   */
  rawVerdict: Verdict | null;
  rawConfidence: number | null;
  thresholds: ResolvedThresholds;
}

/**
 * POST /enrich - the NLP stage on its own, over pasted text. Nothing is
 * fetched and nothing is stored.
 */
export interface EnrichedClaim {
  text: string;
  confidence: number;
  entities: Record<string, string[]>;
}

export interface EnrichmentResult {
  title: string;
  /** Detected from the body unless the request named one. */
  language: string | null;
  keywords: string[];
  entities: Record<string, string[]>;
  topics: TopicPrediction[];
  claims: EnrichedClaim[];
  sentiment: SentimentScores;
  quality: QualityScores;
  /**
   * The vector is 1024 floats - too big to be useful here, so the
   * backend sends its shape plus the first few values.
   */
  embedding: {
    model: string;
    dimension: number;
    preview: number[];
  };
  thresholds: ResolvedThresholds;
  extraction: ExtractionReport;
}

/**
 * Where one extracted field's value came from: typed in by the caller,
 * pulled from the fetched page, or absent from both.
 */
export type FieldOrigin = "supplied" | "extracted" | "missing";

export interface ExtractedField {
  value: string | null;
  origin: FieldOrigin;
}

/**
 * What `/enrich` started from. With a URL, the page is fetched with the
 * same extractor the article analyzer uses, so this is what a real run
 * would have had to work with.
 */
export interface ExtractionReport {
  url: string | null;
  fetched: boolean;
  /** Why the page could not be fetched, when a URL was given and it failed. */
  error: string | null;
  title: ExtractedField;
  author: ExtractedField;
  /** ISO date (YYYY-MM-DD). */
  publishedAt: ExtractedField;
  imageUrl: string | null;
  body: {
    origin: FieldOrigin;
    length: number;
    preview: string;
  };
}

/**
 * What one scraper request came to. Only `ok` produced an article; the
 * rest say which fix a failing source needs.
 */
export type ScrapeOutcome =
  | "ok"
  | "too_short"
  | "no_content"
  | "http_error"
  | "timeout"
  | "connection_error"
  | "blocked"
  | "error"
  | "unavailable";

/** GET /scraper/stats - one row per domain the scraper has fetched from. */
export interface ScraperDomainStats {
  domain: string;
  /** One per page wanted; outcomes and the success rate are per extraction. */
  extractions: number;
  /**
   * HTTP requests actually sent. Fewer than extractions when a fallback
   * parser read a page already fetched, or the guard refused the URL.
   */
  requests: number;
  ok: number;
  failed: number;
  /** ok / requests, 0-1; null before any request. */
  successRate: number | null;
  outcomes: Partial<Record<ScrapeOutcome, number>>;
  /** article | evidence | enrichment | ingestion | discovery | source_check | probe | labelling */
  purposes: Record<string, number>;
  /** Which strategy produced the article, for extractions that got one. */
  strategies: Record<string, number>;
  /** How often each strategy was tried at all. */
  tried: Record<string, number>;
  /** Configured source ids; "web" for a URL no source owns. */
  sources: string[];
  avgMs: number | null;
  lastAt: string | null;
  lastUrl: string | null;
  lastOutcome: ScrapeOutcome | null;
  lastStatus: number | null;
  /** The most recent failure, kept even after the domain recovers. */
  lastError: string | null;
  lastErrorAt: string | null;
}

export interface ScraperStats {
  since: string;
  totals: {
    domains: number;
    extractions: number;
    requests: number;
    ok: number;
    failed: number;
    outcomes: Partial<Record<ScrapeOutcome, number>>;
    strategies: Record<string, number>;
  };
  domains: ScraperDomainStats[];
}

/** GET /scraper/articles - articles stored in the lake, per domain. */
export interface ScrapedDomainStats {
  domain: string;
  /** Raw records: every stored fetch, re-analyses included. */
  scraped: number;
  /** Distinct articles by host and path. */
  uniqueUrls: number;
  uniqueContents: number;
  withTitle: number;
  withAuthor: number;
  withDate: number;
  avgLength: number | null;
  languages: Record<string, number>;
  processed: number;
  stored: number;
  publishable: number;
  rejected: number;
  /** YYYY-MM-DD */
  firstScraped: string | null;
  lastScraped: string | null;
}

export interface ScrapedArticles {
  totals: {
    domains: number;
    scraped: number;
    uniqueUrls: number;
    withTitle: number;
    withAuthor: number;
    withDate: number;
    processed: number;
    stored: number;
    publishable: number;
    rejected: number;
  };
  /** Days with at least one scrape, oldest first. */
  daily: { date: string; scraped: number }[];
  domains: ScrapedDomainStats[];
}

/** GET /ingest/sources */
export interface IngestSource {
  id: string;
  name: string;
  language: string;
  rssUrl: string | null;
  requiresJavascript: boolean;
  /** The topic groups this source is read for (its YAML's `groups`). */
  groups: string[];
}

/** One of the five topic groups (backend src/config/topics.py TOPIC_GROUPS). */
export interface TopicGroup {
  id: string;
  name: string;
  topics: { id: string; name: string }[];
  /** Enabled sources that cover it. */
  sources: number;
}

/** GET /ingest/sources */
export interface IngestSourcesResponse {
  /** The edition these groups, sources and signals are for; absent before the editions (positive). */
  edition?: Edition;
  editions?: { id: Edition; name: string }[];
  sources: IngestSource[];
  groups: TopicGroup[];
  maxGroups: number;
  maxSelected: number;
  /** The most a person records, and the AI picks, to compare the two (5); absent before 2026-11-24. */
  compared?: number;
  /** Why a person may say they chose a story, in this edition (several at once); absent before 2026-11-24. */
  pickReasons?: PickReason[];
  /** Why a person may say a story is not for us (selection/feedback.py learns from those). */
  rejectReasons?: PickReason[];
  /** Candidates a round shows, best first, and the most it shows when asked for more. */
  listed: number;
  maxListed: number;
  /**
   * The default topic emphasis, 0-1 (backend ranking.DEFAULT_TOPIC_EMPHASIS):
   * where the positive-impact-or-topic control starts. Absent from a backend
   * older than 2026-10-13.
   */
  topicEmphasis?: number;
  /** The trend signals a trending round reads (backend data/trends/*.yaml). Absent before 2026-10-26. */
  signals?: TrendSignal[];
  /** The trending lens's limits (backend src/services/trends/trending.py). */
  trending?: TrendingLimits;
  lastRun: IngestReport | null;
}

/** A public feed that says what is spreading right now (docs/decisions/trends.md). */
export interface TrendSignal {
  id: string;
  name: string;
  kind: "google_trends" | "ranked_feed";
  language: string;
  country: string | null;
  /** Its items are chosen for being good news (r/UpliftingNews, Upworthy). The screen still reads them. */
  positive: boolean;
  /** Its items lean to bad news (r/worldnews): read only by the Devastating edition. */
  devastating?: boolean;
}

export interface TrendingLimits {
  perTrend: number;
  maxPerTrend: number;
  maxTrendAgeHours: number;
  maxArticleAgeDays: number;
  /** The most a trending round keeps, with no topic, one or three; absent from a backend before 2026-11-23. */
  maxCandidates?: number;
}

/** A TikTok video a person gave with a seed: shown only through TikTok's own player, after a click. */
export interface TrendVideo {
  provider: "tiktok";
  /** The player's id; null for a short link oEmbed did not resolve. */
  id: string | null;
  url: string;
  title: string | null;
  author: string | null;
}

/** What a trending round's candidate carries of the trend it explains (backend Trend.card). */
export interface TrendCard {
  id: string;
  name: string;
  signal: string;
  signalName: string;
  /** Its place in the signal's feed, 1 first. */
  position: number;
  /** Google's approximate searches; null elsewhere. */
  traffic: number | null;
  startedAt: string | null;
  /** Where the trend itself can be seen: Google's explore page, a Reddit thread, the outlet's page. */
  link: string | null;
  video: TrendVideo | null;
  /** Typed by a person rather than read from a signal. */
  seed: boolean;
  positive: boolean;
}

/** A trend in a trending round, with what became of its articles. */
export interface RoundTrend extends TrendCard {
  language: string | null;
  /** Its place among its own signal's trends, 0-1; null for a seed. */
  virality: number | null;
  articles: number;
  candidates: number;
  screened: number;
  /** Started rising longer ago than the lens's limit. */
  stale: boolean;
  notes: string[];
}

/**
 * How much a round's order weighed fitting its groups against positive
 * impact (backend ranking.described). 0 all positive impact, 1 all topic.
 */
export interface TopicEmphasis {
  /** What the request asked for; null: the default. */
  asked: number | null;
  /** What the ranking used; null: the round had no topic to weigh (no group, or nothing read). */
  applied: number | null;
  /** The default when the round was made. */
  default: number;
}

/** How a round was ranked, recorded with it. */
export interface RoundRanking {
  /** news, topic, record, reliability: the weights its scores used; they sum to 1. */
  weights: Record<string, number>;
  /** Absent on rounds made before 2026-10-13. */
  topicEmphasis?: TopicEmphasis;
  /** The similarity at which two candidates are one story. */
  sameStory?: number;
  /** How far a candidate's fit may fall before it is listed after those that fit. */
  groupFit?: number;
}

/** What the embeddings said about a candidate (backend mission_screen.Reading), cosine similarities. */
export interface CandidateReading {
  nearestTopic: string;
  topic: number;
  nearestOff: string;
  off: number;
  /** Nearness to the description of positive impact. */
  impact: number;
  /**
   * Nearest topic of the round's groups minus nearest topic of any other:
   * below -0.05 the candidate is listed after those that fit. Null when no
   * group was picked; absent on rounds before 2026-10-09.
   */
  groupFit?: number | null;
}

/** A candidate's place in the ranking (backend src/services/selection/ranking.py). */
export interface CandidateRank {
  /**
   * 0-1, under the round's `ranking.weights`: the story's 60% split between
   * positive impact and topic by the round's topic emphasis (by default 24%
   * and 36%), source record 25%, reliability 15%.
   */
  score: number;
  /** 0-1, from the story's own title and summary; null when nothing was read. */
  news: number | null;
  /**
   * 0-1: how well it fits the topics the round asked for (its group fit,
   * scaled); null when no group was picked or nothing was read. Absent on
   * rounds before 2026-10-09.
   */
  topic?: number | null;
  /** 0-1: the share of the source's newest items the mission screen kept this round, smoothed. */
  record: number;
  /** The source's configured reliability rating, as is. Absent in a trending round. */
  reliability?: number;
  /** A trending round's in reliability's place: the trend's place among its signal's, 0-1; null for a seed. */
  virality?: number | null;
  /**
   * How much nearer the story comes to what the person marked not for us
   * than to what they chose (backend selection/feedback.py); a share of it
   * was taken off `news`. Absent without feedback.
   */
  lean?: number;
}

/** One article a round found, before anything about it is fetched. */
export interface Candidate {
  url: string;
  source: string;
  sourceName: string;
  language: string;
  groups: string[];
  /** The feed's title, or one made from the URL's slug (`titleFrom: "url"`). */
  title: string | null;
  /** In a trending round: the signal's title, or a news search's. */
  titleFrom: "feed" | "url" | "signal" | "search";
  summary: string | null;
  /**
   * The picture its feed (or trend signal) gives it, a link; null when it
   * gives none, absent on rounds before 2026-11-24. Never fetched by the
   * backend unless the story is a compared pick (`CandidateRound.photos`).
   */
  image?: string | null;
  publishedAt: string | null;
  method: string | null;
  /** Absent on rounds made before the ranking (2026-10-06). */
  reading?: CandidateReading | null;
  rank?: CandidateRank;
  /** The same story as this url, ranked better: placed after every distinct story. */
  sameStoryAs?: string;
  /** Nearer a topic of this other group than of the round's: placed after the candidates that fit. */
  otherGroup?: string;
  /** Its outlet mostly republishes what others reported (Infobae, 20minutos): ranked lower. */
  repost?: boolean;
  /** In a trending round: the trend this article explains. */
  trend?: TrendCard;
}

export interface CandidateSourceRow {
  source: string;
  name: string;
  language: string;
  method: string | null;
  discovered: number;
  alreadyStored: number;
  candidates: number;
  deferred: number;
  /** How many of its newest the mission screen ruled on (0 for a positive outlet); the source record's base. */
  judged?: number;
  /** Left out by the mission screen; absent on rounds before 2026-10-06. */
  screened?: number;
  /** Dropped as older than the discovery age limit. */
  stale?: number;
  /** In a trending round, a signal's row: its trends, items skipped, and links that were not articles. */
  trends?: number;
  skipped?: number;
  notArticles?: number;
  error: string | null;
}

/** A candidate the mission screen left out, and why. */
export interface ScreenedCandidate {
  url: string;
  source: string;
  sourceName: string;
  title: string | null;
  /**
   * politics, labour, crime, disaster, conflict, celebrity, sport, markets,
   * service or obituary; or, not an article at all: podcast, roundup, quiz,
   * gallery, advisory, promotion or shopping.
   */
  offMission: string;
  /** How much nearer that is than the nearest topic; null when the headline decided (obituary, not an article). */
  margin: number | null;
  nearestTopic: string | null;
  /** In a trending round: the trend it came from. */
  trend?: string;
}

export interface MissionScreenState {
  /** off: none configured; unavailable: inference/ unreachable, nothing left out. */
  status: "ok" | "off" | "unavailable";
  margin: number;
  /** Categories held to another margin (politics: 0). */
  margins?: Record<string, number>;
  error: string | null;
}

export interface ScoredCandidate {
  url: string;
  /** 0-10; null when the model left it out. */
  score: number | null;
  reason: string | null;
}

export interface AISelectionState {
  status: "running" | "done" | "failed";
  startedAt: string;
  finishedAt?: string;
  limit: number;
  minScore: number;
  picks?: ScoredCandidate[];
  scored?: ScoredCandidate[];
  model?: string;
  calls?: number;
  unusable?: number;
  elapsedMs?: number;
  notes?: string[];
  error?: string;
}

export interface QueuedSelection {
  at: string;
  urls: string[];
  jobs: { url: string; jobId: string | null; reused: boolean; error?: string }[];
  /** Worked out by the backend from the AI's proposal, not claimed by the page. */
  selectedBy: "user" | "ai" | "ai+user";
  aiProposed: number;
  aiKept: number;
  aiDropped: number;
  userAdded: number;
  /** Why each was sent, when the page said (2026-11-24). */
  notes?: Record<string, string>;
  reasons?: Record<string, string[]>;
}

/** A candidate marked not for us: why, and whether its whole site was blocked. */
export interface Rejection {
  at: string;
  reasons: string[];
  note: string | null;
  site: boolean;
}

/** What a round records of the feedback it was ranked with (backend selection/feedback.py). */
export interface RoundFeedback {
  /** off: nothing taught yet; unavailable: inference/ could not be reached, nothing lowered. */
  status: "off" | "ok" | "unavailable";
  rejected: number;
  chosen: number;
  blockedSites: number;
  /** Whether stories like the rejected ones were lowered: needs `lowerMinimum`. */
  lowered: boolean;
  /** The share of the lean taken off, 0 when not lowered. */
  weight: number;
  /** Whether clearly-like ones could be left out: needs `leaveOutMinimum`. */
  leavesOut: boolean;
  leaveOutLean: number;
  weights: { rejected: number; chosen: number; weight: number }[];
  lowerMinimum: { rejected: number; chosen: number };
  leaveOutMinimum: { rejected: number; chosen: number };
  /** Left out of this round: marked before, a blocked site's, or clearly like the rejected. */
  leftOut: number;
  error?: string;
}

/** GET /ingest/feedback: what the person taught the ranking in one edition. */
export interface FeedbackSummary {
  edition: Edition;
  rejected: {
    url: string;
    host: string;
    title: string | null;
    sourceName: string | null;
    reasons: string[];
    note: string | null;
    roundId: string;
    at: string;
  }[];
  blockedSites: { host: string; url: string | null; roundId: string; at: string }[];
  chosen: number;
  weights: RoundFeedback["weights"];
  leaveOutLean: number;
  lowerMinimum: RoundFeedback["lowerMinimum"];
  leaveOutMinimum: RoundFeedback["leaveOutMinimum"];
}

/** One reason offered for a pick (backend src/services/selection/reasons.py). */
export interface PickReason {
  /** What is stored: "positive", "trending", "diversity"... */
  id: string;
  label: string;
  hint: string;
}

/**
 * A person's own choice of at most five, recorded to compare with the AI's
 * (POST /ingest/rounds/{id}/person-selection; docs/decisions/selection.md,
 * "The person against the AI"). Nothing is sent to analysis by it.
 */
export interface PersonSelection {
  at: string;
  urls: string[];
  /** The most that could be recorded, and the AI's cap against it: 5. */
  limit: number;
  /** Worked out by the backend: no AI proposal was on the page when it was made. */
  blind: boolean;
  /** The candidates it was chosen from, in the ranking's order. */
  shown: string[];
  /** url -> why, for the picks the person wrote one for. */
  notes: Record<string, string>;
  /** url -> the reasons given for it (PickReason ids); absent on records before the reasons. */
  reasons?: Record<string, string[]>;
}

/** The person's recorded choice against the AI's finished one; null until both exist. */
export interface RoundComparison {
  blind: boolean;
  /** How many candidates both chose from. */
  over: number;
  person: number;
  ai: number;
  both: string[];
  personOnly: string[];
  aiOnly: string[];
  /** Of the AI's picks, the share the person chose. */
  precision: number | null;
  /** Of the person's picks, the share the AI chose. */
  recall: number | null;
  jaccard: number | null;
  /** Cohen's, over every candidate shown, chosen or not by each. */
  kappa: number | null;
  /** The AI's 0-10 for each of the person's picks. */
  aiScores: Record<string, number | null>;
  /** Reason id -> the person's picks given it, and how many of those the AI chose too. */
  reasons?: Record<string, { picks: number; aiAlso: number }>;
  /** What the person marked not for us, and which of it the AI chose. */
  rejected?: string[];
  aiPickedRejected?: string[];
  aiLimit: number | null;
  aiMinScore: number | null;
  aiModel: string | null;
  at: string;
}

/** What became of a compared pick's photo: kept (`file`) or why not (`error`). */
export interface KeptPhoto {
  image: string;
  file?: string;
  contentType?: string;
  bytes?: number;
  keptAt?: string;
  error?: string;
}

/** POST /ingest/rounds, GET /ingest/rounds/{id} */
export interface CandidateRound {
  id: string;
  startedAt: string;
  /** The round's edition; absent on rounds from before the editions (positive). */
  edition?: Edition;
  /** "trending": its candidates are the articles behind what is spreading (docs/decisions/trends.md). */
  lens?: "trending";
  /** A trending round's signals read, the seed typed and whether trends were searched for. */
  signals?: string[];
  seed?: string | null;
  search?: boolean;
  perTrend?: number;
  trends?: RoundTrend[];
  groups: string[];
  topics: string[];
  perSource: number;
  sources: CandidateSourceRow[];
  /** The ones shown and choosable, best first: 20, up to 40 when asked for more. */
  candidates: Candidate[];
  /** Ranked below those shown; POST .../more brings the next into view. */
  reserve?: Candidate[];
  /** Absent on rounds made before the ranking (2026-10-06). */
  ranking?: RoundRanking;
  /** Absent on rounds made before the screen existed. */
  screen?: MissionScreenState;
  screened?: ScreenedCandidate[];
  totals: {
    sources: number;
    discovered: number;
    alreadyStored: number;
    candidates: number;
    deferred: number;
    screened?: number;
    stale?: number;
    failed: number;
    /** The same story again, ranked after every distinct one. */
    sameStory?: number;
    /** A trending round's trends, and its links that were not articles. */
    trends?: number;
    notArticles?: number;
    /** Left out by what the person taught the ranking. */
    learned?: number;
  };
  aiSelection: AISelectionState | null;
  queued: QueuedSelection | null;
  /** Absent on rounds before 2026-11-24, and until a person records one. */
  personSelection?: PersonSelection | null;
  comparison?: RoundComparison | null;
  /** Candidate url -> its kept photo, for the compared picks that had one. */
  photos?: Record<string, KeptPhoto>;
  /** Candidate url -> marked not for us (2026-11-24). */
  rejected?: Record<string, Rejection>;
  /** How what the person taught the ranking applied to this round; absent before 2026-11-24. */
  feedback?: RoundFeedback;
}

/** GET /ingest/rounds */
export interface CandidateRoundSummary {
  id: string;
  startedAt: string | null;
  edition?: Edition;
  lens?: "trending" | null;
  groups: string[] | null;
  /** The topic emphasis the round was ranked at; null with no topic to weigh or before 2026-10-13. */
  topicEmphasis?: number | null;
  totals: CandidateRound["totals"] | null;
  aiStatus: AISelectionState["status"] | null;
  aiPicks: number;
  queued: number;
  selectedBy: QueuedSelection["selectedBy"] | null;
  /** The person's recorded choice (0 when none), whether blind, and how many the AI also chose. */
  personPicks?: number;
  personBlind?: boolean | null;
  bothPicked?: number | null;
  /** How many of its candidates the person marked not for us. */
  rejected?: number;
}

export interface IngestSourceRun {
  source: string;
  name: string;
  /** The discovery strategy that found the links; null when none did. */
  method: string | null;
  discovered: number;
  alreadyStored: number;
  queued: { url: string; jobId: string; reused: boolean }[];
  /** New articles beyond perSource, left for a later run. */
  deferred: number;
  error: string | null;
}

/** POST /ingest */
export interface IngestReport {
  startedAt: string;
  perSource: number;
  totals: {
    sources: number;
    discovered: number;
    alreadyStored: number;
    queued: number;
    deferred: number;
    failed: number;
  };
  sources: IngestSourceRun[];
}

/** GET /api/sources/check: every configured source YAML. */
export interface CheckableSource {
  id: string;
  name: string;
  language: string;
  enabled: boolean;
  rssUrl: string | null;
  requiresJavascript: boolean;
}

/** One sample article a source check tried to extract. */
export interface SourceCheckSample {
  url: string;
  outcome: ScrapeOutcome;
  /** The strategy that produced the article; null when none did. */
  strategy: string | null;
  tried: string[];
  status: number | null;
  error: string | null;
  elapsedMs: number;
  title: string | null;
  author: string | null;
  publishedAt: string | null;
  bodyLength: number;
  language: string | null;
  /** Of title / author / published_at, what an extracted article lacked. */
  missing: string[];
}

export type SourceVerdict = "ok" | "partial" | "broken";

export interface SourceCheckRow {
  source: string;
  name: string;
  language: string;
  enabled: boolean;
  requiresJavascript: boolean;
  baseUrl: string;
  rssUrl: string | null;
  verdict: SourceVerdict;
  discovery: {
    method: string | null;
    tried: string[];
    found: number;
    error: string | null;
  };
  samples: SourceCheckSample[];
  elapsedMs: number;
}

/** POST /api/sources/check */
export interface SourceCheckReport {
  startedAt: string;
  perSource: number;
  totals: { sources: number; ok: number; partial: number; broken: number };
  sources: SourceCheckRow[];
}

// ---------------------------------------------------------------------
// GET/POST /scraper/probe - is each source up, and can we read it?
// backend/src/services/scraper/source_probe.py
// ---------------------------------------------------------------------

export type ProbeStatus = "up" | "degraded" | "down";

export interface ProbeSection {
  url: string;
  advertised: boolean;
  status: number | null;
  outcome: string;
  error: string | null;
  links: number;
}

export interface ProbeSample {
  url: string;
  via: "feed" | "topic_page";
  ok: boolean;
  outcome: string;
  status: number | null;
  error: string | null;
  strategy: string | null;
  ms: number | null;
  title: boolean;
  author: boolean;
  date: boolean;
  chars: number;
}

export interface ProbeSource {
  source: string;
  name: string;
  language: string;
  status: ProbeStatus;
  reason: string;
  homepageStatus: number | null;
  homepageError: string | null;
  feedMethod: string | null;
  feedLinks: number;
  feedError: string | null;
  topicLinks: number;
  extraLinks: number;
  sections: ProbeSection[];
  sampled: number;
  extracted: number;
  sample: ProbeSample[];
  elapsedMs: number;
}

export interface SearchHealth {
  language: string;
  query: string;
  ok: boolean;
  results?: number;
  engines?: string[];
  unresponsive?: { engine: string; reason: string }[];
  /** The largest share of the query's words any one result holds. */
  queryCoverage?: number | null;
  /** Results came back, about something else (backend search.py, MIN_QUERY_COVERAGE). */
  offSubject?: boolean;
  error: string | null;
  ms?: number;
}

export interface ProbeReport {
  startedAt: string;
  finishedAt: string;
  perSource: number;
  totals: {
    sources: number;
    up: number;
    degraded: number;
    down: number;
    feedLinks: number;
    topicLinks: number;
    extraLinks: number;
    sampled: number;
    extracted: number;
  };
  sources: ProbeSource[];
  search: SearchHealth[];
}

export interface ProbeState {
  running: boolean;
  startedAt: string | null;
  error: string | null;
  report: ProbeReport | null;
}

// ---------------------------------------------------------------------
// Graph (/graph page) - mirrors backend/src/services/graph/ and the
// /graph/* endpoints in backend/src/api/routes.py.
// ---------------------------------------------------------------------

export type GraphMethod = "pipeline" | "manual";

export interface GraphNodeDecl {
  label: string;
  key: string;
  description: string;
  properties: string[];
}

export interface GraphRelationshipDecl {
  type: string;
  from: string;
  to: string;
  description: string;
  properties: string[];
}

export interface GraphPatternCount {
  from: string | null;
  type: string;
  to: string | null;
  count: number;
}

export interface GraphSchema {
  nodes: GraphNodeDecl[];
  relationships: GraphRelationshipDecl[];
  /** GLiNER entity type -> the second label an Entity node carries. */
  entityTypes: Record<string, string>;
  methods: GraphMethod[];
  live: {
    labels: Record<string, number>;
    patterns: GraphPatternCount[];
    methods: { type: string; method: GraphMethod; count: number }[];
  };
}

export interface GraphNode {
  kind: "node";
  /** Neo4j element id: stable within one query, not across restarts. */
  id: string;
  labels: string[];
  properties: Record<string, unknown>;
}

export interface GraphRelationship {
  kind: "relationship";
  id: string;
  type: string;
  start: string;
  end: string;
  properties: Record<string, unknown>;
}

export interface GraphData {
  nodes: GraphNode[];
  relationships: GraphRelationship[];
}

export interface GraphQueryResult {
  columns: string[];
  rows: Record<string, unknown>[];
  graph: GraphData;
  truncated: boolean;
  maxRows: number;
  elapsedMs: number;
  notices: string[];
}

export interface GraphPreset {
  id: string;
  title: string;
  description: string;
  view: "graph" | "table";
  cypher: string;
  params?: { name: string; label: string }[];
}

export interface GraphArticle {
  url: string;
  title: string | null;
  source: string | null;
  language: string | null;
  verdict: string | null;
  analyzedAt: string | null;
  labelled: boolean;
  claims: number;
  entities: number;
}

export interface RelatedArticle {
  url: string;
  title: string | null;
  source: string | null;
  verdict: string | null;
  score: number;
  shared: { kind: "claim" | "evidence" | "entity" | "topic"; via: string; weight: number }[];
}

export interface RelatedArticles {
  url: string;
  found: boolean;
  title: string | null;
  related: RelatedArticle[];
}

export interface GraphSyncReport {
  sources: number;
  facts: number;
  articles: number;
  errors: { item: string; error: string }[];
}

// GET /scraper/freshness (backend src/services/freshness.py): how long
// articles take to reach us after they are published.

export type FreshnessLag = "seen" | "queue" | "reception" | "processing" | "available";

export interface FreshnessStat {
  n: number;
  median: number | null;
  p90: number | null;
  /** Published after we fetched it: a wrong timezone or a rewritten feed time. Kept out of the median. */
  negative: number;
}

export interface FreshnessSummary {
  articles: number;
  ingested: number;
  publishable: number;
  publishedFrom: { feed: number; page: number; date: number; none: number };
  noTimezone: number;
  /** Lags in hours, between precise times only. */
  hours: Record<FreshnessLag, FreshnessStat>;
  /** Fetched date minus published date, for articles that state only a date. */
  receptionDays: FreshnessStat;
}

export interface FreshnessArticle {
  key: string;
  url: string;
  sourceId: string | null;
  domain: string;
  title: string | null;
  via: "ingestion" | "posted";
  publishedAt: string | null;
  publishedFrom: "feed" | "page" | "date" | null;
  noTimezone: boolean;
  firstSeenAt: string | null;
  fetchedAt: string | null;
  analysedAt: string | null;
  availableAt: string | null;
  publishable: boolean;
  lagHours: Record<FreshnessLag, number | null>;
  receptionDays: number | null;
}

export interface Freshness {
  totals: FreshnessSummary;
  sources: (FreshnessSummary & { source: string })[];
  articles: FreshnessArticle[];
  sightings: number;
}
