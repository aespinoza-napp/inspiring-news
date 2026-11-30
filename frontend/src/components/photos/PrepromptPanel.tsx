"use client";

import { useEffect, useState } from "react";
import { photosApi, type PrepromptState } from "@/lib/photos";
import styles from "./photos.module.css";

// The newsroom's brief for its photos - what the model is told about
// them before it reads an article. Each saved text is a version (its id
// is the text's hash), and every photo names the one it was made under,
// so the summary below counts verdicts per brief. The fixed rules - the
// answer's shape, nothing the article does not say, no real person's
// likeness - are shown, not editable: they live in the backend's
// preprompt.py on purpose.
export function PrepromptPanel({ onSaved }: { onSaved: () => void }) {
  const [state, setState] = useState<PrepromptState | null>(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    photosApi<PrepromptState>("preprompt")
      .then((next) => {
        if (cancelled) return;
        setState(next);
        setText(next.current.text);
      })
      .catch((exc) => !cancelled && setError(exc instanceof Error ? exc.message : String(exc)));
    return () => {
      cancelled = true;
    };
  }, []);

  async function save(body: { text: string; note: string }) {
    setSaving(true);
    setError(null);
    try {
      const next = await photosApi<PrepromptState>("preprompt", { method: "PUT", body });
      setState(next);
      setText(next.current.text);
      setNote("");
      onSaved();
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setSaving(false);
    }
  }

  const changed = state !== null && text.trim() !== state.current.text.trim();

  return (
    <details className="card">
      <summary>
        <strong>Pre-prompt</strong>{" "}
        <span className={styles.muted}>
          - what you want from the photos, told to the model before every article
          {state && ` (now ${state.current.id}${state.current.id === state.defaultId ? ", the built-in one" : ""})`}
        </span>
      </summary>

      {state && (
        <>
          <label className="field-label" htmlFor="preprompt-text" style={{ marginTop: "1rem" }}>
            The brief
          </label>
          <textarea
            id="preprompt-text"
            value={text}
            maxLength={6000}
            onChange={(event) => setText(event.target.value)}
            style={{ minHeight: "16rem" }}
          />
          <div className={styles.row}>
            <label className={styles.field} style={{ flex: "1 1 16rem" }}>
              What changed (optional)
              <input type="text" value={note} maxLength={300} onChange={(event) => setNote(event.target.value)} style={{ marginBottom: 0 }} />
            </label>
            <button type="button" disabled={!changed || saving || !text.trim()} onClick={() => save({ text, note })}>
              Save as the current version
            </button>
            {state.current.id !== state.defaultId && (
              <button
                type="button"
                className={styles.secondary}
                disabled={saving}
                onClick={() => save({ text: state.defaultText, note: "" })}
              >
                Back to the built-in one
              </button>
            )}
          </div>
          <p className={styles.note}>
            A new prompt is written under the version current when it is asked for; photos keep the one they were made under.
          </p>

          {state.versions.length > 0 && (
            <details style={{ marginTop: "0.75rem" }}>
              <summary className={styles.muted}>Saved versions ({state.versions.length})</summary>
              <ol className={styles.history}>
                {[...state.versions].reverse().map((version) => (
                  <li key={version.id}>
                    <strong>{version.id}</strong>
                    {version.id === state.current.id && " (current)"}
                    {version.savedAt && ` · ${version.savedAt.slice(0, 16).replace("T", " ")}`}
                    {version.note && ` · ${version.note}`}{" "}
                    <button type="button" className={styles.secondary} style={{ padding: "0.1rem 0.6rem", marginTop: 0 }} onClick={() => setText(version.text)}>
                      Load
                    </button>
                  </li>
                ))}
              </ol>
            </details>
          )}

          <details style={{ marginTop: "0.75rem" }}>
            <summary className={styles.muted}>The rules that always hold (not editable here)</summary>
            <pre className={styles.pre}>{state.fixedRules}</pre>
          </details>
        </>
      )}

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
    </details>
  );
}
