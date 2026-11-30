"use client";

import { useEffect, useState } from "react";
import {
  imageUrl,
  photosApi,
  usd,
  type Photo,
  type PhotoConfig,
  type PhotoSession,
  type PhotoVerdict,
  type ReasonPart,
} from "@/lib/photos";
import styles from "./photos.module.css";

const PARTS: { part: ReasonPart; label: string }[] = [
  { part: "good", label: "What works" },
  { part: "prompt", label: "The prompt - what was asked" },
  { part: "image", label: "The image - how it came out" },
];

// One photo, what made it, and a person's verdict: Use it / Almost /
// Reject, the reasons (each naming the part it blames, so the summary can
// say whether to change the brief or the painting), and a note. Saving is
// allowed while the session paints its next photo.
export function PhotoCard({
  session,
  photo,
  number,
  config,
  onSaved,
}: {
  session: PhotoSession;
  photo: Photo;
  number: number;
  config: PhotoConfig;
  onSaved: (session: PhotoSession) => void;
}) {
  const saved = photo.judgement;
  const [verdict, setVerdict] = useState<PhotoVerdict | null>(saved?.verdict ?? null);
  const [reasons, setReasons] = useState<string[]>(saved?.reasons ?? []);
  const [note, setNote] = useState(saved?.note ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // A verdict saved elsewhere (another tab) shows here when the session is
  // re-read. Keyed on its time, not the object: the session is re-read
  // every 2 s while a later photo is painted, and a new object each time
  // would wipe what the person is choosing.
  const savedAt = saved?.at;
  useEffect(() => {
    setVerdict(saved?.verdict ?? null);
    setReasons(saved?.reasons ?? []);
    setNote(saved?.note ?? "");
  }, [savedAt]);

  const changed =
    verdict !== (saved?.verdict ?? null) ||
    note.trim() !== (saved?.note ?? "") ||
    reasons.join("|") !== (saved?.reasons ?? []).join("|");

  function toggle(id: string) {
    setReasons((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  async function save() {
    if (!verdict) return;
    setSaving(true);
    setError(null);
    try {
      onSaved(
        await photosApi<PhotoSession>(`sessions/${session.id}/photos/${photo.id}/judgement`, {
          method: "PUT",
          body: { verdict, reasons, note },
        })
      );
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setSaving(false);
    }
  }

  const prompt = session.prompts[photo.promptIndex];
  const alt = prompt?.alt || `Illustration for "${session.title || "the article"}"`;

  return (
    <article className={styles.photo} aria-label={`Photo ${number}`}>
      <div className={styles.frame}>
        <a href={imageUrl(session.id, photo.id)} target="_blank" rel="noreferrer">
          <img src={imageUrl(session.id, photo.id)} alt={alt} width={photo.width} height={photo.height} loading="lazy" />
        </a>
        <span className={styles.aiLabel}>AI-generated illustration</span>
      </div>

      <div className={styles.photoBody}>
        <div className={styles.meta}>
          <span>#{number}</span>
          <span>
            {photo.aspect} · {photo.width}×{photo.height}
          </span>
          <span>
            {config.models.find((item) => item.model === photo.variant)?.label ?? photo.variant} · {photo.steps} steps
            {photo.guidance > 0 && ` · guidance ${photo.guidance}`}
          </span>
          <span title={photo.device || undefined}>on {photo.gpu}</span>
          <span>seed {photo.seed}</span>
          <span title="The GPU's seconds painting it; the round trip includes a cold start">
            {photo.seconds !== null ? `${photo.seconds.toFixed(0)} s on the GPU` : "GPU time not reported"} · {usd(photo.costUsd)}
            {photo.roundTripSeconds - (photo.seconds ?? 0) > 20 && ` · waited ${photo.roundTripSeconds.toFixed(0)} s (cold start)`}
          </span>
          <span>
            prompt {photo.promptIndex + 1} ({photo.promptOrigin === "person" ? "your edit" : "the model's"})
          </span>
        </div>

        <div className={styles.verdicts} role="group" aria-label="Verdict">
          {config.verdicts.map((option) => (
            <button
              type="button"
              key={option.verdict}
              className={styles[option.verdict]}
              aria-pressed={verdict === option.verdict}
              onClick={() => setVerdict(option.verdict)}
            >
              {option.label}
            </button>
          ))}
        </div>

        {PARTS.map(({ part, label }) => (
          <div key={part}>
            <div className={styles.part}>{label}</div>
            <div className="reason-chips" role="group" aria-label={label}>
              {config.reasons
                .filter((reason) => reason.part === part)
                .map((reason) => {
                  const on = reasons.includes(reason.id);
                  return (
                    <button
                      type="button"
                      key={reason.id}
                      className={on ? "reason-chip is-on" : "reason-chip"}
                      aria-pressed={on}
                      onClick={() => toggle(reason.id)}
                    >
                      {reason.label}
                    </button>
                  );
                })}
            </div>
          </div>
        ))}

        <label className={styles.muted} htmlFor={`note-${photo.id}`}>
          Note
        </label>
        <textarea
          id={`note-${photo.id}`}
          className={styles.small}
          value={note}
          maxLength={2000}
          onChange={(event) => setNote(event.target.value)}
          placeholder="What you would change"
        />

        <div className={styles.row}>
          <button type="button" onClick={save} disabled={!verdict || saving || !changed}>
            {saving && <span className="spinner" aria-hidden="true" />}
            {saved && !changed ? "Verdict saved" : saved ? "Save the new verdict" : "Save verdict"}
          </button>
          <a className={styles.muted} href={imageUrl(session.id, photo.id)} download>
            Download
          </a>
        </div>

        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}

        <details>
          <summary className={styles.muted}>The prompt it was painted from</summary>
          <p className={styles.prompt}>{photo.prompt}</p>
          <p className={styles.note}>
            Pre-prompt {photo.prepromptId} · {photo.model} on {photo.device || photo.gpu}
          </p>
        </details>
      </div>
    </article>
  );
}
