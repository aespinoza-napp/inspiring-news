"use client";

import { usd, type PhotoSummary } from "@/lib/photos";
import styles from "./photos.module.css";

function rate(value: number | null): string {
  return value === null ? "–" : `${Math.round(value * 100)}%`;
}

// What the verdicts say: per pre-prompt version, how many photos were
// worth using; per who wrote the prompt; and of the photos not used,
// whether their reasons blame the prompt (change the brief) or the image
// (another seed, more steps). Counts, not a benchmark: a handful of
// verdicts per brief says which way to look, not that one is better.
export function PhotoSummaryPanel({ summary }: { summary: PhotoSummary }) {
  const used = summary.reasons.filter((reason) => reason.count > 0).sort((a, b) => b.count - a.count);

  return (
    <section className="card" aria-labelledby="summary-heading">
      <h2 id="summary-heading">What the verdicts say</h2>

      <div className={styles.tableWrap}>
        <table className={styles.table}>
          <thead>
            <tr>
              <th>Pre-prompt</th>
              <th className={styles.num}>Photos</th>
              <th className={styles.num}>Judged</th>
              <th className={styles.num}>Use it</th>
              <th className={styles.num}>Almost</th>
              <th className={styles.num}>Reject</th>
              <th className={styles.num}>Usable</th>
            </tr>
          </thead>
          <tbody>
            {summary.preprompts.map((row) => (
              <tr key={row.id}>
                <td>
                  <strong>{row.id}</strong>
                  {row.isDefault && " · built-in"}
                  {row.current && " · current"}
                  {row.note && ` · ${row.note}`}
                  <div className={styles.muted}>{row.excerpt}…</div>
                </td>
                <td className={styles.num}>{row.photos}</td>
                <td className={styles.num}>{row.judged}</td>
                <td className={styles.num}>{row.use}</td>
                <td className={styles.num}>{row.almost}</td>
                <td className={styles.num}>{row.reject}</td>
                <td className={styles.num}>{rate(row.useRate)}</td>
              </tr>
            ))}
            {(["model", "person"] as const).map((origin) => (
              <tr key={origin}>
                <td>{origin === "model" ? "Prompts as the model wrote them" : "Prompts you edited"}</td>
                <td className={styles.num}>{summary.byOrigin[origin].photos}</td>
                <td className={styles.num}>{summary.byOrigin[origin].judged}</td>
                <td className={styles.num}>{summary.byOrigin[origin].use}</td>
                <td className={styles.num}>{summary.byOrigin[origin].almost}</td>
                <td className={styles.num}>{summary.byOrigin[origin].reject}</td>
                <td className={styles.num}>{rate(summary.byOrigin[origin].useRate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className={styles.note}>
        Of {summary.notUsed.photos} photo{summary.notUsed.photos === 1 ? "" : "s"} not used as they are,{" "}
        {summary.notUsed.namingPrompt} name a reason in the prompt (change the brief or the prompt),{" "}
        {summary.notUsed.namingImage} in the image (another seed, more steps), and {summary.notUsed.namingNeither} neither.
      </p>

      {used.length > 0 && (
        <div className="reason-chips" aria-label="Reasons given">
          {used.map((reason) => (
            <span key={reason.id} className="reason-chip is-on is-read">
              {reason.label} · {reason.count}
            </span>
          ))}
        </div>
      )}

      <p className={styles.note}>
        {summary.cost.photos} photo{summary.cost.photos === 1 ? "" : "s"}, {summary.cost.gpuSeconds} s on the GPU,{" "}
        {usd(summary.cost.usd)} painting
        {summary.cost.medianSeconds !== null && ` (median ${summary.cost.medianSeconds.toFixed(0)} s a photo)`}. Cold starts
        and idle minutes are billed on top: Modal&apos;s dashboard has the real total.{" "}
        <a href="/api/photos/dataset?format=csv">Verdicts as CSV</a> · <a href="/api/photos/dataset?format=jsonl">JSONL</a>
      </p>
    </section>
  );
}
