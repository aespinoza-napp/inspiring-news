import { Fragment } from "react";
import { JobStatus, PhaseEvent } from "@/lib/types";

type StageStatus = "pending" | "active" | "complete" | "skipped" | "error";

interface Stage {
  id: string;
  label: string;
  status: StageStatus;
  note?: string;
}

// One-line description of what's happening right now, keyed by the most
// recent phase event seen. Distinct from the stepper's per-stage labels,
// which describe the five coarse-grained stages, not every fine-grained
// backend phase.
export const CURRENT_PHASE_LABELS: Record<string, string> = {
  restating_claim: "Working out what exactly to check…",
  claim_restated: "Claim restated; searching…",
  planning_questions: "Writing the questions to search…",
  questions_planned: "Questions ready; searching…",
  initializing: "Warming up (loading local AI models, first run only)…",
  initialized: "Models ready",
  scraping: "Fetching the article…",
  scraped: "Article fetched",
  enriching: "Extracting keywords, topics & claims…",
  enriched: "Enrichment complete",
  validating: "Checking topic & positivity…",
  validated: "Validation complete",
  skipped: "Fact-check skipped — the same story is already stored",
  fact_check_skipped: "Not fact-checked — the Devastating edition publishes as reported",
  selecting_claims: "Selecting claims to verify…",
  claims_selected: "Claims selected",
  retrieving_evidence: "Searching for evidence…",
  searching_web: "Searching the web…",
  web_results: "Sources found",
  scraping_sources: "Reading the top sources…",
  sources_scraped: "Sources read",
  evidence_retrieved: "Evidence found",
  evidence_ranked: "Sources rated",
  verifying_claim: "Asking the model to judge the claim…",
  extracting_entities: "Reading the claim…",
  verifying: "Checking the claim…",
  claim_checked: "Claim checked",
  fact_check_done: "Fact-check complete",
  // Since 2026-11-17 the article's entities wait for its check: extracted
  // only when it checked out (backend AnalysisService).
  article_entities: "Checked out: extracting the article's entities…",
  article_entities_extracted: "Entities extracted",
  article_entities_skipped: "Entities not extracted — the article did not check out",
  storing: "Storing…",
  stored_layer: "Stored",
  stored: "All layers stored",
  store_failed: "A storage layer failed — the analysis itself succeeded",
  graph_storing: "Writing to the graph…",
  graph_stored: "Written to the graph",
  graph_failed: "The graph write failed (is Neo4j up?) — the analysis itself succeeded",
};

/**
 * Renders the job's phase events (see useAnalysisJob) as a five-stage
 * progress timeline: Fetch -> Enrich -> Validate -> Fact-check -> Store
 * -> Done.
 * Several fine-grained backend phases collapse into each stage (e.g.
 * "scraping"/"scraped" both belong to "Fetch"); the stage is "active"
 * while its start phase has fired but not yet its end phase.
 */
export function PhaseStepper({
  events,
  status,
}: {
  events: PhaseEvent[];
  status: JobStatus;
}) {
  const phases = new Set(events.map((event) => event.phase));
  const has = (phase: string) => phases.has(phase);
  const isQueuedOrRunning = status === "queued" || status === "running";
  const isFailed = status === "failed";
  const isDone = status === "done";
  // Rejected by admission, or admitted in the Devastating edition, which
  // is not fact-checked (backend AnalysisService._check).
  const isSkipped = has("skipped") || has("fact_check_skipped");

  const claimsSelectedEvent = events.find(
    (event) => event.phase === "claims_selected"
  );
  const claimsSelectedCount =
    (claimsSelectedEvent?.data.count as number | undefined) ?? null;
  const claimsCheckedCount = events.filter(
    (event) => event.phase === "claim_checked"
  ).length;

  // Storage is no longer one step at the end - the backend writes raw
  // after the fetch, processed after enrichment, then exploitation after
  // verification. While that is in flight, show which layers have landed;
  // once the final "stored" event arrives, show the editorial outcome.
  const storedEvent = events.find((event) => event.phase === "stored");
  const storedLayers = events.filter(
    (event) => event.phase === "stored_layer"
  ).length;

  const storageNote = storedEvent
    ? (storedEvent.data.publishable as boolean | undefined)
      ? "publishable"
      : "held back"
    : storedLayers > 0
    ? `${storedLayers}/4 writes`
    : undefined;

  const stages: Stage[] = [
    {
      id: "scrape",
      label: "Fetch",
      status:
        isFailed && !has("scraped")
          ? "error"
          : has("scraped")
          ? "complete"
          : has("scraping") || isQueuedOrRunning
          ? "active"
          : "pending",
    },
    {
      id: "enrich",
      label: "Enrich",
      status: has("enriched")
        ? "complete"
        : has("enriching")
        ? "active"
        : "pending",
    },
    {
      id: "validate",
      label: "Validate",
      status:
        has("validated") || isSkipped
          ? "complete"
          : has("validating")
          ? "active"
          : "pending",
    },
    {
      id: "factcheck",
      label: "Fact-check",
      status: isSkipped
        ? "skipped"
        : has("fact_check_done")
        ? "complete"
        : has("selecting_claims") ||
          has("claims_selected") ||
          has("retrieving_evidence") ||
          has("verifying_claim") ||
          has("claim_checked")
        ? "active"
        : "pending",
      note:
        !isSkipped && claimsSelectedCount
          ? `${claimsCheckedCount}/${claimsSelectedCount} claims`
          : undefined,
    },
    {
      // Persisting is fail-soft on the backend: a storage error is
      // reported as "persist_failed" and the analysis still completes,
      // so this stage shows an error without failing the whole run.
      id: "store",
      label: "Store",
      status: has("store_failed")
        ? "error"
        : has("stored")
        ? "complete"
        : has("storing")
        ? "active"
        : "pending",
      note: storageNote,
    },
    {
      id: "done",
      label: "Done",
      status: isDone ? "complete" : isFailed ? "error" : "pending",
    },
  ];

  const lastEvent = events[events.length - 1];

  // While claims are being checked, the last event belongs to whichever
  // of them happened to emit most recently - they run concurrently - so
  // a label taken from it flickers between "Searching the web…" and
  // "Sources rated" without describing the run. How many are done does
  // describe it. Every other stage is still sequential, so outside that
  // window the last event is exactly right.
  const checkingClaims =
    claimsSelectedCount !== null &&
    claimsSelectedCount > 1 &&
    !has("fact_check_done");

  const statusLine = isFailed
    ? "Failed"
    : isDone
    ? "Complete"
    : checkingClaims
    ? `Checking ${claimsSelectedCount} claims — ${claimsCheckedCount} done`
    : lastEvent
    ? CURRENT_PHASE_LABELS[lastEvent.phase] ?? lastEvent.phase
    : "Starting…";

  return (
    <div className="stepper-wrap">
      <ol className="stepper" aria-label="Analysis progress">
        {stages.map((stage, index) => (
          <Fragment key={stage.id}>
            {index > 0 && (
              <li
                className={`stepper-connector ${
                  stages[index - 1].status === "complete" ? "is-complete" : ""
                }`}
                aria-hidden="true"
              />
            )}
            <li className={`stepper-step is-${stage.status}`}>
              <span className="stepper-dot" aria-hidden="true">
                {stage.status === "complete" && <CheckIcon />}
                {stage.status === "error" && "!"}
              </span>
              <span className="stepper-label">
                {stage.label}
                {stage.status === "skipped" && " · skipped"}
              </span>
              {stage.note && <span className="stepper-note">{stage.note}</span>}
            </li>
          </Fragment>
        ))}
      </ol>
      {(isQueuedOrRunning || isFailed) && (
        <div className="stepper-status" role="status">
          {isQueuedOrRunning && <span className="spinner" aria-hidden="true" />}
          <span>{statusLine}</span>
        </div>
      )}
    </div>
  );
}

export function CheckIcon() {
  return (
    <svg viewBox="0 0 16 16" width="9" height="9" aria-hidden="true">
      <path
        d="M3 8.5l3 3 7-7"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
