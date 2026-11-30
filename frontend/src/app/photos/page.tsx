"use client";

import { useCallback, useEffect, useState } from "react";
import type { DraftSummary } from "@/lib/drafts";
import {
  BUSY_LABEL,
  imageUrl,
  photosApi,
  type PhotoConfig,
  type PhotoSession,
  type PhotoSessionSummary,
  type PhotoSummary,
} from "@/lib/photos";
import { PaintControls } from "@/components/photos/PaintControls";
import { PhotoCard } from "@/components/photos/PhotoCard";
import { PhotoSummaryPanel } from "@/components/photos/PhotoSummaryPanel";
import { PrepromptPanel } from "@/components/photos/PrepromptPanel";
import { PromptPanel } from "@/components/photos/PromptPanel";
import styles from "@/components/photos/photos.module.css";

const POLL_MS = 2000;

// The session open is written to ?session= (replaceState, like Discover's
// ?round=), so a reload resumes it.
function readSessionParam(): string | null {
  return new URLSearchParams(window.location.search).get("session");
}

function writeSessionParam(id: string | null) {
  const url = new URL(window.location.href);
  if (id) url.searchParams.set("session", id);
  else url.searchParams.delete("session");
  window.history.replaceState(null, "", url.toString());
}

// /photos (docs/decisions/photos.md): an article's text to its opening
// photo. An LLM writes the prompt under the newsroom's pre-prompt, an image
// model (SD 3.5 or FLUX.1) paints it on a Modal GPU, and a person judges each photo - the
// verdicts counted per pre-prompt below, so the brief is judged by what
// it produced.
export default function PhotosPage() {
  const [config, setConfig] = useState<PhotoConfig | null>(null);
  const [sessions, setSessions] = useState<PhotoSessionSummary[]>([]);
  const [summary, setSummary] = useState<PhotoSummary | null>(null);
  const [drafts, setDrafts] = useState<DraftSummary[]>([]);
  const [session, setSession] = useState<PhotoSession | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [draftId, setDraftId] = useState("");
  const [indications, setIndications] = useState("");
  const [creating, setCreating] = useState(false);

  const refreshLists = useCallback(async () => {
    try {
      const [list, totals] = await Promise.all([
        photosApi<{ sessions: PhotoSessionSummary[] }>("sessions"),
        photosApi<PhotoSummary>("summary"),
      ]);
      setSessions(list.sessions);
      setSummary(totals);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    }
  }, []);

  useEffect(() => {
    photosApi<PhotoConfig>("config").then(setConfig).catch((exc) => setError(exc instanceof Error ? exc.message : String(exc)));
    refreshLists();
    // The drafts to take an article from; a failure only leaves the list empty.
    fetch("/api/drafts", { cache: "no-store" })
      .then((response) => (response.ok ? response.json() : []))
      .then((list) => setDrafts(Array.isArray(list) ? list : []))
      .catch(() => setDrafts([]));
    setOpenId(readSessionParam());
  }, [refreshLists]);

  const load = useCallback(async (id: string) => {
    try {
      const next = await photosApi<PhotoSession>(`sessions/${id}`);
      setSession(next);
      setError(null);
      return next;
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
      return null;
    }
  }, []);

  const busy = session?.id === openId ? session?.busy ?? null : null;

  // Re-read the open session every 2 s while it is busy. Rescheduled only
  // behind `cancelled` (frontend/CLAUDE.md, the useAnalysisJob incident).
  useEffect(() => {
    if (!openId) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    async function tick() {
      const next = await load(openId as string);
      if (cancelled) return;
      if (next?.busy) {
        timer = setTimeout(tick, POLL_MS);
      } else {
        refreshLists();
      }
    }

    tick();

    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [openId, busy, load, refreshLists]);

  function open(id: string | null) {
    setOpenId(id);
    writeSessionParam(id);
    if (!id) setSession(null);
  }

  // A step answered: show it, and let the poll pick it up if it is busy.
  function changed(next: PhotoSession) {
    setSession(next);
    if (!next.busy) refreshLists();
  }

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const next = await photosApi<PhotoSession>("sessions", {
        method: "POST",
        body: { text, title, indications, draftId: draftId || null },
      });
      setSession(next);
      open(next.id);
      setText("");
      setTitle("");
      setIndications("");
      setDraftId("");
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setCreating(false);
    }
  }

  const shown = session && session.id === openId ? session : null;

  return (
    <>
      <h1>Photos</h1>
      <p className="subtitle">
        The opening photo for an article. A language model reads the text and writes the prompt under your pre-prompt, an
        image model (Stable Diffusion 3.5 or FLUX.1) paints it on a GPU on Modal, and you judge each photo for its story.
      </p>

      {config && !config.configured && (
        <div className={styles.setup} role="note">
          <strong>Painting is not set up yet.</strong> Prompts can be written; photos need your Modal token. Put{" "}
          <code>MODAL_TOKEN_ID</code>, <code>MODAL_TOKEN_SECRET</code> and <code>HF_TOKEN</code> in <code>.env_global</code>,
          run <code>./scripts/photos.sh deploy</code> once, then <code>./scripts/init_env.sh</code>, and restart the backend
          (<code>imagegen/README.md</code>).
        </div>
      )}

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      <div className={styles.layout}>
        <PrepromptPanel onSaved={refreshLists} />

        <section className="card" aria-labelledby="new-heading">
          <h2 id="new-heading">A new photo</h2>
          <form onSubmit={create}>
            <label className="field-label" htmlFor="photo-draft" style={{ marginTop: "0.75rem" }}>
              From a draft
            </label>
            <select
              id="photo-draft"
              value={draftId}
              onChange={(event) => setDraftId(event.target.value)}
              style={{
                display: "block",
                width: "100%",
                padding: "0.5rem 0.6rem",
                marginBottom: "0.75rem",
                border: "1px solid var(--border)",
                borderRadius: "var(--radius)",
                background: "var(--surface)",
                color: "var(--fg)",
                font: "inherit",
              }}
            >
              <option value="">- or paste the article below -</option>
              {drafts.map((draft) => (
                <option key={draft.id} value={draft.id}>
                  {draft.title || draft.id} ({draft.status})
                </option>
              ))}
            </select>

            {!draftId && (
              <>
                <label className="field-label" htmlFor="photo-title">
                  Headline (optional)
                </label>
                <input id="photo-title" type="text" value={title} maxLength={300} onChange={(event) => setTitle(event.target.value)} />
                <label className="field-label" htmlFor="photo-text">
                  The article
                </label>
                <textarea
                  id="photo-text"
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  placeholder="Paste the news text…"
                  style={{ minHeight: "10rem" }}
                />
                {config && text.length > config.limits.articleCharsRead && (
                  <p className={styles.note}>
                    The model reads the first {config.limits.articleCharsRead.toLocaleString("en")} characters, where the story is.
                  </p>
                )}
              </>
            )}

            <label className="field-label" htmlFor="photo-indications" style={{ marginTop: "0.75rem" }}>
              Indications for this photo (optional)
            </label>
            <textarea
              id="photo-indications"
              className={styles.small}
              value={indications}
              maxLength={2000}
              onChange={(event) => setIndications(event.target.value)}
              placeholder="e.g. the volunteers' hands in the soil, early morning"
            />

            <button type="submit" disabled={creating || (!draftId && !text.trim())}>
              {creating && <span className="spinner" aria-hidden="true" />}
              Write the prompt
            </button>
            {config?.promptModel && <span className={styles.muted}> · asks {config.promptModel} first</span>}
          </form>
        </section>

        {shown && config && (
          <>
            <section className="card" aria-labelledby="session-heading">
              <div className={styles.row} style={{ justifyContent: "space-between", alignItems: "baseline" }}>
                <h2 id="session-heading">{shown.title || "Untitled article"}</h2>
                <button type="button" className={styles.secondary} onClick={() => open(null)}>
                  Close
                </button>
              </div>
              {shown.busy && (
                <p className={styles.status} role="status">
                  <span className="spinner" aria-hidden="true" /> {BUSY_LABEL[shown.busy]} {shown.progress}
                </p>
              )}
              {shown.error && !shown.busy && !(shown.errorStep === "prompting" || shown.errorStep === "generating") && (
                <div className="error-banner" role="alert">
                  {shown.error}
                </div>
              )}
              <details style={{ marginTop: "0.5rem" }}>
                <summary className={styles.muted}>The article ({shown.text.length.toLocaleString("en")} characters)</summary>
                <p style={{ whiteSpace: "pre-wrap", fontSize: "0.9rem" }}>{shown.text}</p>
              </details>
            </section>

            <PromptPanel session={shown} config={config} onChange={changed} />

            <PaintControls session={shown} config={config} summary={summary} onChange={changed} />

            {shown.photos.length > 0 && (
              <section aria-labelledby="photos-heading">
                <h2 id="photos-heading">Photos ({shown.photos.length})</h2>
                <div className={styles.grid}>
                  {[...shown.photos].reverse().map((photo) => (
                    <PhotoCard
                      key={photo.id}
                      session={shown}
                      photo={photo}
                      number={shown.photos.indexOf(photo) + 1}
                      config={config}
                      onSaved={changed}
                    />
                  ))}
                </div>
              </section>
            )}
          </>
        )}

        {summary && summary.cost.photos > 0 && <PhotoSummaryPanel summary={summary} />}

        {sessions.length > 0 && (
          <section className="card" aria-labelledby="sessions-heading">
            <h2 id="sessions-heading">Recent articles</h2>
            <ul className={styles.sessions}>
              {sessions.map((item) => (
                <li key={item.id}>
                  {item.latestPhotoId ? (
                    <img src={imageUrl(item.id, item.latestPhotoId)} alt="" loading="lazy" />
                  ) : (
                    <span style={{ display: "inline-block", width: "4rem" }} aria-hidden="true" />
                  )}
                  <a
                    href={`?session=${item.id}`}
                    aria-current={item.id === openId ? "true" : undefined}
                    onClick={(event) => {
                      event.preventDefault();
                      open(item.id);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  >
                    {item.title || item.id}
                  </a>
                  <span className={styles.muted}>
                    {item.photos} photo{item.photos === 1 ? "" : "s"}
                    {item.judged > 0 && ` · ${item.verdicts.use} use, ${item.verdicts.almost} almost, ${item.verdicts.reject} reject`}
                    {item.busy && ` · ${BUSY_LABEL[item.busy]}`}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}
