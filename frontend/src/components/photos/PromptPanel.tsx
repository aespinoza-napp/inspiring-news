"use client";

import { useEffect, useState } from "react";
import { photosApi, type PhotoConfig, type PhotoSession } from "@/lib/photos";
import styles from "./photos.module.css";

// The session's latest prompt: what the model chose to show and why, what
// it left out, the alt text, and the prompt itself - editable, a person's
// edit kept as a prompt of its own beside the model's. "Write it again"
// asks the model anew under the current pre-prompt, with this photo's
// indications.
export function PromptPanel({
  session,
  config,
  onChange,
}: {
  session: PhotoSession;
  config: PhotoConfig;
  onChange: (session: PhotoSession) => void;
}) {
  const latest = session.prompts[session.prompts.length - 1] ?? null;
  const [text, setText] = useState(latest?.prompt ?? "");
  const [indications, setIndications] = useState(latest?.indications ?? "");
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const latestAt = latest?.at;
  useEffect(() => {
    setText(latest?.prompt ?? "");
    setIndications(latest?.indications ?? "");
  }, [latestAt]); // a new prompt arrived

  async function run(action: () => Promise<PhotoSession>) {
    setWorking(true);
    setError(null);
    try {
      onChange(await action());
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setWorking(false);
    }
  }

  const prompting = session.busy === "prompting";
  const edited = latest !== null && text.trim() !== latest.prompt;

  return (
    <section className="card" aria-labelledby="prompt-heading">
      <h2 id="prompt-heading">The prompt</h2>

      {!latest ? (
        <p className={styles.muted}>
          {prompting ? "The model is reading the article…" : "No prompt yet. Ask the model to write one."}
        </p>
      ) : (
        <>
          <dl className={styles.facts}>
            <dt>Shows</dt>
            <dd>{latest.scene || "–"}</dd>
            <dt>Why</dt>
            <dd>{latest.rationale || "–"}</dd>
            {latest.avoid.length > 0 && (
              <>
                <dt>Left out</dt>
                <dd>{latest.avoid.join("; ")}</dd>
              </>
            )}
            <dt>Alt text</dt>
            <dd lang={latest.language ?? undefined}>{latest.alt || "–"}</dd>
            <dt>Written by</dt>
            <dd>
              {latest.origin === "person"
                ? "you, from the model's"
                : `${latest.model ?? "the model"}${latest.seconds !== null ? ` in ${latest.seconds.toFixed(1)} s` : ""}`}
              {" · pre-prompt "}
              {latest.prepromptId}
              {latest.readChars > 0 && latest.readChars >= config.limits.articleCharsRead && " · read the article's opening only"}
            </dd>
          </dl>

          <label className="field-label" htmlFor="prompt-text" style={{ marginTop: "1rem" }}>
            Prompt for the image model ({text.length} / {config.limits.promptChars})
          </label>
          <textarea
            id="prompt-text"
            value={text}
            maxLength={config.limits.promptChars}
            onChange={(event) => setText(event.target.value)}
            disabled={prompting}
          />
          <div className={styles.row}>
            <button
              type="button"
              disabled={!edited || working || prompting || !text.trim()}
              onClick={() =>
                run(() => photosApi<PhotoSession>(`sessions/${session.id}/prompt`, { method: "PUT", body: { prompt: text } }))
              }
            >
              Keep my edit
            </button>
            {edited && (
              <button type="button" className={styles.secondary} onClick={() => setText(latest.prompt)}>
                Undo my changes
              </button>
            )}
          </div>
        </>
      )}

      <label className="field-label" htmlFor="prompt-indications" style={{ marginTop: "1.25rem" }}>
        Indications for this photo (optional)
      </label>
      <textarea
        id="prompt-indications"
        className={styles.small}
        value={indications}
        maxLength={2000}
        onChange={(event) => setIndications(event.target.value)}
        placeholder="e.g. close on the hands; the river, not the people; winter light"
        disabled={prompting}
      />
      <div className={styles.row}>
        <button
          type="button"
          className={latest ? styles.secondary : undefined}
          disabled={working || session.busy !== null}
          onClick={() =>
            run(() => photosApi<PhotoSession>(`sessions/${session.id}/prompt`, { method: "POST", body: { indications } }))
          }
        >
          {prompting && <span className="spinner" aria-hidden="true" />}
          {latest ? "Write it again" : "Write the prompt"}
        </button>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}

      {!session.busy && session.error && session.errorStep === "prompting" && (
        <div className="error-banner" role="alert">
          The prompt could not be written: {session.error}
        </div>
      )}

      {session.prompts.length > 1 && (
        <details style={{ marginTop: "1rem" }}>
          <summary className={styles.muted}>Every prompt of this session ({session.prompts.length})</summary>
          <ol className={styles.history}>
            {session.prompts.map((prompt, index) => (
              <li key={prompt.at + index}>
                <strong>{prompt.origin === "person" ? "Your edit" : prompt.model ?? "Model"}</strong>
                {prompt.indications && <> · indications: “{prompt.indications}”</>}
                <br />
                {prompt.prompt}
              </li>
            ))}
          </ol>
        </details>
      )}
    </section>
  );
}
