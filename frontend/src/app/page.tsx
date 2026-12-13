"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AnalysisJob,
  ClaimResult,
  QualityScores,
  SentimentScores,
  ThresholdOverrides,
  TopicPrediction,
} from "@/lib/types";
import { VerdictBadge } from "@/components/VerdictBadge";
import { StageTimeline } from "@/components/StageTimeline";
import { SourcesPlot } from "@/components/SourcesPlot";
import { SentimentBar } from "@/components/SentimentBar";
import { ImpactProfile } from "@/components/ImpactProfile";
import { TopicPanel } from "@/components/TopicPanel";
import { PhaseStepper } from "@/components/PhaseStepper";
import { FlowSteps } from "@/components/FlowSteps";
import { WriteArticleLink } from "@/components/drafts/WriteArticleLink";
import { TraceLink } from "@/components/TraceLink";
import { follow } from "@/lib/following";
import { ArticleTiming, ClaimTimingPanel } from "@/components/TimingBreakdown";
import { buildTrace, ClaimStep } from "@/lib/liveTrace";
import { Edition, editionName, useEdition } from "@/lib/edition";
import { useAnalysisJob } from "@/lib/useAnalysisJob";
import { useBatchAnalysisJobs } from "@/lib/useBatchAnalysisJobs";

export default function AnalyzerPage() {
  const [input, setInput] = useState("");
  const [forceRefresh, setForceRefresh] = useState(false);
  // Per run, not in backend/.env: the evaluation harness reads .env, and
  // restating changes what is searched and judged (restatement.py).
  const [restate, setRestate] = useState(false);
  const [runRestate, setRunRestate] = useState(false);
  const [bulkMode, setBulkMode] = useState(false);
  const [urls, setUrls] = useState<string[]>([]);

  // The edition the header shows when Analyse is pressed: the jobs on the
  // page keep it, so flipping the switch afterwards does not re-run them.
  const { edition } = useEdition();
  const [runEdition, setRunEdition] = useState<Edition>("positive");

  // ?url=<article>: prefilled from Trace's "Analyse again" (and any page
  // that links here with one). Only prefilled, never started - a run is
  // minutes of CPU and a request to someone else's server, a click each.
  useEffect(() => {
    const given = new URLSearchParams(window.location.search).getAll("url");
    if (given.length) setInput(given.join("\n"));
  }, []);

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();

    const parsed = input
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);

    if (parsed.length === 0) return;

    setRunEdition(edition);
    setRunRestate(restate);
    setUrls(parsed);
  }

  return (
    <>
      <FlowSteps current="analyze" />

      <h1>News Analyzer</h1>
      <p className="subtitle">
        Paste one or more article URLs (one per line) to run them through the
        full pipeline: scraping, enrichment, validation and fact-checking - for{" "}
        {editionName(edition)}, the edition chosen in the header: its topic labels, and{" "}
        {edition === "devastating" ? "how devastating" : "how positive"} a story must be to be checked.
        Progress updates every second as each phase completes. To find
        articles by topic instead, start from <Link href="/discover">Discover</Link>.
      </p>

      <form onSubmit={handleSubmit}>
        <label className="field-label" htmlFor="urls-input">
          Article URLs
        </label>
        <textarea
          id="urls-input"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder={
            "https://example.com/article-one\nhttps://example.com/article-two"
          }
        />
        <div className="form-row">
          <button type="submit">Analyze</button>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={forceRefresh}
              onChange={(event) => setForceRefresh(event.target.checked)}
            />
            Force refresh (skip cache)
          </label>
          <label className="checkbox-label">
            <input
              type="checkbox"
              checked={bulkMode}
              onChange={(event) => setBulkMode(event.target.checked)}
            />
            Bulk mode (one batch submission, with overall progress)
          </label>
          <label className="checkbox-label" title="One more model call per claim. Each claim then shows, on this page and on Live, what it was checked as.">
            <input type="checkbox" checked={restate} onChange={(event) => setRestate(event.target.checked)} />
            Work out what each claim asserts before searching it (who is speaking, the fact inside a quote)
          </label>
        </div>
      </form>

      {bulkMode ? (
        <BulkResults
          key={`${urls.join("\n")}:${forceRefresh}:${runEdition}:${runRestate}`}
          urls={urls}
          forceRefresh={forceRefresh}
          edition={runEdition}
          restate={runRestate}
        />
      ) : (
        urls.map((url) => (
          <JobCard
            key={`${url}:${forceRefresh}:${runEdition}:${runRestate}`}
            url={url}
            forceRefresh={forceRefresh}
            edition={runEdition}
            restate={runRestate}
          />
        ))
      )}
    </>
  );
}

function BulkResults({
  urls,
  forceRefresh,
  edition,
  restate,
}: {
  urls: string[];
  forceRefresh: boolean;
  edition: Edition;
  restate: boolean;
}) {
  // A new object each render is fine: the hook keys on its JSON.
  const { jobsByUrl, error } = useBatchAnalysisJobs(urls, forceRefresh, runOptions(edition, restate));

  if (urls.length === 0) return null;

  if (error) {
    return (
      <div className="error-banner" role="alert">
        {error}
      </div>
    );
  }

  const jobs = urls.map((url) => jobsByUrl[url] ?? null);
  const doneCount = jobs.filter((job) => job?.status === "done").length;
  const failedCount = jobs.filter((job) => job?.status === "failed").length;

  return (
    <>
      <div className="batch-summary" role="status">
        <span className="badge badge-true">
          {doneCount} of {urls.length} done
        </span>
        {failedCount > 0 && (
          <span className="badge badge-false">{failedCount} failed</span>
        )}
      </div>

      {urls.map((url, index) => (
        <JobCardView key={`${url}:${index}`} url={url} job={jobs[index]} error={null} edition={edition} />
      ))}
    </>
  );
}

/** What a run is asked for: its edition, and restating only when ticked, so a plain run sends what it always did. */
function runOptions(edition: Edition, restate: boolean): ThresholdOverrides {
  return restate ? { edition, claim_restatement: "standalone" } : { edition };
}

function JobCard({
  url,
  forceRefresh,
  edition,
  restate,
}: {
  url: string;
  forceRefresh: boolean;
  edition: Edition;
  restate: boolean;
}) {
  const { job, error } = useAnalysisJob(url, forceRefresh, runOptions(edition, restate));

  return <JobCardView url={url} job={job} error={error} edition={edition} />;
}

function JobCardView({
  url,
  job,
  error,
  edition,
}: {
  url: string;
  job: AnalysisJob | null;
  error: string | null;
  /** The edition the job was asked for; the result's own wins once it is in. */
  edition: Edition;
}) {
  // Into the corner dock as soon as the backend names the job, so it can
  // be followed from any page after this one is left.
  const jobId = job?.jobId;
  useEffect(() => {
    if (jobId) follow([{ jobId, url, from: "analyze" }]);
  }, [jobId, url]);

  if (error) {
    return (
      <div className="card">
        <span className="card-url">{url}</span>
        <div className="error-banner" role="alert">
          {error}
        </div>
      </div>
    );
  }

  if (!job) {
    return (
      <div className="card">
        <span className="card-url">{url}</span>
        <div className="stepper-status" role="status">
          <span className="spinner" aria-hidden="true" />
          <span>Starting…</span>
        </div>
      </div>
    );
  }

  const partial = summarizeJob(job);

  // Where the time went: the article's stages and, per claim, its
  // searches, pages and model call - folded from the events like the
  // Live screen's, matched to the finished claims by their text.
  const trace = buildTrace(job.events);
  const timingByClaim = new Map(trace.claims.map((claim) => [claim.claim, claim.timing]));
  const isFailed = job.status === "failed";
  const isRunning = job.status === "queued" || job.status === "running";
  const cached = job.result?.cached ?? false;
  const sortedTopics = [...partial.topics].sort(
    (a, b) => b.confidence - a.confidence
  );
  const validity = job.result?.validity;
  const runEdition: Edition = job.result?.thresholds?.edition ?? edition;
  const checkedCount = partial.claims.filter((claim) => !claim.step).length;
  const claimsChecked = job.result?.factCheck?.claimsChecked ?? 0;
  const showUncheckedNote =
    !!validity && !validity.isValid && claimsChecked === 0 && partial.claims.length > 0;

  return (
    <div className="card">
      <h2>
        {partial.title ||
          (isFailed ? "Analysis failed" : isRunning ? "Analyzing…" : "(untitled)")}
        {cached && <span className="cached-tag">Cached</span>}
      </h2>
      <span className="card-url">{url}</span>{" "}
      <TraceLink q={job.jobId || url} />

      {cached ? (
        <div className="stepper-status stepper-status-cached">
          Loaded instantly from cache
        </div>
      ) : (
        <PhaseStepper events={job.events} status={job.status} />
      )}

      {!cached && <ArticleTiming timing={trace.timing} />}

      {isFailed && (
        <div className="error-banner" role="alert">
          {job.error ?? "Analysis failed."}
        </div>
      )}

      {validity && (
        <div className="validity-block">
          <div className="validity-row">
            <span className={`badge ${validity.isValid ? "badge-true" : "badge-false"}`}>
              {validity.isValid ? "Valid" : "Invalid"}
            </span>
            {validity.isDuplicate && (
              <span className="badge badge-misleading">Duplicate</span>
            )}
            {validity.hasTopic === false && (
              <span className="badge badge-unverified">No matching topic</span>
            )}
          </div>
          {!validity.isValid && validity.reasons.length > 0 && (
            <p className="validity-reasons">Why: {validity.reasons.join(", ")}</p>
          )}
          {!validity.isValid && validity.failedStage && (
            <StageTimeline reachedStage={validity.failedStage} stageNote={validity.reasons.join(", ")} />
          )}
        </div>
      )}

      {job.status === "done" && job.result?.storage?.publishable && (
        // The writing flow starts from an article the reader publishes
        // (docs/decisions/writing.md), so the link is offered only for
        // one that passed.
        <WriteArticleLink url={job.result.url || url} />
      )}

      {partial.entityCount > 0 && (
        <>
          <div className="section-label">Entities ({partial.entityCount})</div>
          <div className="entity-groups">
            {Object.entries(partial.entities).map(([label, values]) => (
              <div className="entity-group" key={label}>
                <span className="entity-group-tag">{label}</span>
                <div className="chip-row">
                  {values.map((value) => (
                    <span className="chip" key={`${label}-${value}`}>
                      {value}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </>
      )}

      {sortedTopics.length > 0 && (
        <TopicPanel
          topics={sortedTopics}
          threshold={job.result?.thresholds?.topic_classifier_threshold}
        />
      )}

      {(partial.sentiment || partial.quality) && (
        <div className="metrics-row">
          {partial.sentiment && (
            <div className="metrics-col">
              <div className="section-label">Sentiment</div>
              <SentimentBar
                sentiment={partial.sentiment}
                flagged={validity?.impactReasons?.includes("Strong negative sentiment")}
              />
            </div>
          )}
          {partial.quality && (
            <div className="metrics-col metrics-col-wide">
              <div className="section-label">Positive impact &amp; quality</div>
              <ImpactProfile
                quality={partial.quality}
                score={validity?.impactScore}
                minimum={job.result?.thresholds?.positive_impact_min_score}
                reasons={validity?.impactReasons}
              />
            </div>
          )}
        </div>
      )}

      {partial.claims.length > 0 && (
        <>
          <div className="section-label">
            Claims ({partial.claims.length}
            {job.result?.factCheck ? `/${job.result.factCheck.claimsChecked}` : ""})
            {isRunning && checkedCount < partial.claims.length && (
              <span className="section-label-note">
                {checkedCount}/{partial.claims.length} checked
              </span>
            )}
          </div>
          {showUncheckedNote && (
            <p className="claims-note">
              This article didn&apos;t pass validation, so these claims were
              not fact-checked.
            </p>
          )}
          {job.result?.factCheck?.claimsJudged !== undefined && (
            // Worst-claim-wins makes one UNVERIFIED outweigh any number of
            // TRUE; this line says what the definitive claims found, apart
            // from how much could be checked.
            <p className="claims-note">
              {job.result.factCheck.claimsJudged} judged
              {job.result.factCheck.foundVerdict ? `, finding at worst ${job.result.factCheck.foundVerdict}` : ""}
              {" · "}
              {job.result.factCheck.claimsUnverified ?? 0} unverified · {job.result.factCheck.claimsNotChecked ?? 0} not
              checked (search or model failed)
            </p>
          )}
          {job.result?.factCheck?.belowAnchorFloor && (
            <p className="claims-note">
              Fewer load-bearing claims were found than this run asks for, so
              the verdict rests on less than a full set of anchors.
            </p>
          )}
          {partial.claims.map((claim, index) => (
            <div
              className={`claim claim-verdict-${(claim.verdict ?? "none").toLowerCase()}`}
              key={`${claim.text}-${index}`}
            >
              <p className="claim-text">{claim.text}</p>
              {/* What it was searched and judged as, when restated: only
                  when it differs from the sentence, so a plain run reads
                  as it always did. The full block is on Live. */}
              {claim.restatement?.used && claim.restatement.checkable !== claim.text && (
                <p className="claim-checked-as">
                  <span className="trace-muted">
                    Checked as{claim.restatement.kind === "attributed" ? " (the fact inside the quote)" : ""}:
                  </span>{" "}
                  {claim.restatement.checkable}
                </p>
              )}
              {claim.step ? (
                // Still being checked. Its own progress, not the job's:
                // claims run concurrently, so one can be judged while
                // another is still searching, and a single job-wide line
                // could only describe one of them.
                <ClaimProgress step={claim.step} />
              ) : (
                <div className="claim-meta">
                  <VerdictBadge verdict={claim.verdict} />
                  <span>confidence {Math.round(claim.confidence * 100)}%</span>
                  {claim.explanation && <span>{claim.explanation}</span>}
                </div>
              )}
              {claim.reachedStage && (
                <StageTimeline reachedStage={claim.reachedStage} stageNote={claim.stageNote} />
              )}
              {!claim.step && timingByClaim.get(claim.text) && (
                <ClaimTimingPanel timing={timingByClaim.get(claim.text)!} />
              )}
              {claim.rawVerdict && claim.rawVerdict !== claim.verdict && (
                <p className="claims-note">
                  The LLM originally said {claim.rawVerdict} (
                  {Math.round((claim.rawConfidence ?? 0) * 100)}% confidence) — recalibration
                  changed the final verdict to {claim.verdict ?? "UNVERIFIED"}.
                </p>
              )}
              {claim.secondLook && (
                <p className="claims-note">
                  Second look: the first search ended {claim.secondLook.firstVerdict} (
                  {Math.round(claim.secondLook.firstConfidence * 100)}% confidence), so it searched
                  again for {claim.secondLook.queries.map((q) => `“${q}”`).join(", ")}
                  {claim.secondLook.searchUnavailable
                    ? " — that search failed."
                    : ` and found ${claim.secondLook.newEvidence} new source${claim.secondLook.newEvidence === 1 ? "" : "s"} among the evidence above.`}
                </p>
              )}
              <ClaimComparison claim={claim} />
              <SourcesPlot claim={claim} />
            </div>
          ))}
        </>
      )}
    </div>
  );
}

function ClaimComparison({ claim }: { claim: ClaimResult }) {
  const agreements = claim.agreements ?? [];
  const discrepancies = claim.discrepancies ?? [];

  if (agreements.length === 0 && discrepancies.length === 0) {
    return null;
  }

  return (
    <div className="comparison-block">
      {agreements.length > 0 && (
        <div className="comparison-agreements">
          <p className="comparison-group-title">
            Confirmed by {claim.independentDomains ?? agreements.length} source
            {(claim.independentDomains ?? agreements.length) === 1 ? "" : "s"}
          </p>
          <ul className="comparison-list">
            {agreements.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
      {discrepancies.length > 0 && (
        <div className="comparison-discrepancies">
          <p className="comparison-group-title">Where sources differ</p>
          <ul className="comparison-list">
            {discrepancies.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

interface PartialResult {
  title: string | null;
  keywords: string[];
  entities: Record<string, string[]>;
  entityCount: number;
  topics: TopicPrediction[];
  sentiment: SentimentScores | null;
  quality: QualityScores | null;
  /** `step` is set only while a claim is still being checked. */
  claims: (ClaimResult & { step?: ClaimStep | null })[];
}

function summarizeJob(job: AnalysisJob): PartialResult {
  if (job.result) {
    const entities = job.result.entities ?? {};
    return {
      title: job.result.title ?? null,
      keywords: job.result.keywords ?? [],
      entities,
      entityCount: Object.values(entities).reduce((n, v) => n + v.length, 0),
      topics: job.result.topics ?? [],
      sentiment: job.result.sentiment ?? null,
      quality: job.result.quality ?? null,
      claims: job.result.claims ?? [],
    };
  }

  const enrichedEvent = job.events.find((event) => event.phase === "enriched");
  const scrapedEvent = job.events.find((event) => event.phase === "scraped");

  // Since 2026-11-17 an article's entities come after its check, and only
  // when it checked out: from their own event, else (an older run) the
  // enrichment's.
  const entitiesEvent = job.events.find((event) => event.phase === "article_entities_extracted");
  const entities =
    (entitiesEvent?.data.entities as Record<string, string[]>) ??
    (enrichedEvent?.data.entities as Record<string, string[]>) ??
    {};

  // The same fold the Live screen uses, rather than a second pass over
  // the same events that matches the same phase literals. It already
  // knows how to read interleaved per-claim events - the backend checks
  // claims concurrently, so a claim can be judged while another is still
  // searching - and it gives every selected claim a row the moment
  // `claims_selected` arrives, which is what turns a minute of silence
  // into a list filling in.
  const trace = buildTrace(job.events);

  return {
    title:
      (enrichedEvent?.data.title as string) ??
      (scrapedEvent?.data.title as string) ??
      null,
    keywords: (enrichedEvent?.data.keywords as string[]) ?? [],
    entities,
    entityCount: Object.values(entities).reduce((n, v) => n + v.length, 0),
    topics: (enrichedEvent?.data.topics as TopicPrediction[]) ?? [],
    sentiment: (enrichedEvent?.data.sentiment as SentimentScores) ?? null,
    quality: (enrichedEvent?.data.quality as QualityScores) ?? null,
    claims: trace.claims.map((claim) => ({
      text: claim.claim,
      confidence: claim.confidence ?? 0,
      verdict: claim.verdict,
      explanation: claim.explanation,
      evidenceCount: claim.ranked.length,
      // Only while it is still being worked on; a finished claim shows
      // its verdict instead.
      step: claim.step === "done" ? null : claim.step,
      restatement: claim.restatement,
    })),
  };
}

// What each per-claim step is called while it is happening. Matched to
// liveTrace's ClaimStep rather than to the backend phases directly, so
// there is one place that reads the phase literals.
const CLAIM_STEP_LABELS: Record<ClaimStep, string> = {
  restating: "Working out what exactly to check…",
  searching: "Searching for evidence…",
  found: "Sources found",
  scraping: "Reading the sources…",
  ranking: "Rating the sources…",
  judging: "Asking the model to judge it…",
  done: "Checked",
};

function ClaimProgress({ step }: { step: ClaimStep }) {
  return (
    <div className="claim-progress" role="status">
      <span className="spinner" aria-hidden="true" />
      <span>{CLAIM_STEP_LABELS[step]}</span>
    </div>
  );
}
