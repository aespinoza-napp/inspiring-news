"use client";

import { useState } from "react";
import {
  BUSY_LABEL,
  photosApi,
  usd,
  type PhotoConfig,
  type PhotoModel,
  type PhotoSession,
  type PhotoSummary,
} from "@/lib/photos";
import styles from "./photos.module.css";

// What the next photos are painted with - the model, the GPU it runs on,
// shape, steps, seed - and what they will cost: the seconds per step and
// megapixel measured for that model on that GPU, times the GPU's price.
// The painting only: a cold start and the two idle minutes after the last
// photo are billed too.
export function PaintControls({
  session,
  config,
  summary,
  onChange,
}: {
  session: PhotoSession;
  config: PhotoConfig;
  summary: PhotoSummary | null;
  onChange: (session: PhotoSession) => void;
}) {
  const [model, setModel] = useState<PhotoModel>(config.defaults.model);
  const [gpu, setGpu] = useState(config.defaults.gpu);
  const [aspect, setAspect] = useState(config.defaults.aspect);
  const modelOption = config.models.find((item) => item.model === model) ?? config.models[0];
  const [steps, setSteps] = useState(modelOption.steps);
  const [guidance, setGuidance] = useState(modelOption.guidance ?? 0);
  const [seed, setSeed] = useState("");
  const [count, setCount] = useState(config.defaults.count);
  const [promptIndex, setPromptIndex] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const size = config.aspects.find((item) => item.aspect === aspect) ?? config.aspects[0];
  const gpuOption = config.gpus.find((item) => item.gpu === gpu) ?? config.gpus[0];
  const measured = summary?.cost.rates.find((rate) => rate.variant === model && rate.gpu === gpu) ?? null;
  const rate = measured?.secondsPerStepMegapixel ?? null;
  const seconds = rate !== null ? rate * steps * ((size.width * size.height) / 1e6) * count : null;
  const index = promptIndex ?? session.prompts.length - 1;
  const distilled = modelOption.guidance === null;

  function chooseModel(next: PhotoModel) {
    const option = config.models.find((item) => item.model === next);
    setModel(next);
    // Each model's own steps and guidance (the backend's painter.MODELS).
    if (option) {
      setSteps(option.steps);
      setGuidance(option.guidance ?? 0);
    }
  }

  async function paint() {
    setSending(true);
    setError(null);
    try {
      onChange(
        await photosApi<PhotoSession>(`sessions/${session.id}/photos`, {
          method: "POST",
          body: {
            model,
            gpu,
            aspect,
            steps,
            guidance,
            count,
            seed: seed.trim() === "" ? null : Number(seed),
            promptIndex,
          },
        })
      );
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="card" aria-labelledby="paint-heading">
      <h2 id="paint-heading">Paint</h2>
      <p className={styles.muted}>
        On Modal, quantised where needed so every GPU here holds every model: a larger GPU is faster, not better.{" "}
        {modelOption.note}
      </p>

      <div className={styles.row} style={{ marginTop: "0.75rem" }}>
        <label className={styles.field}>
          Model
          <select value={model} onChange={(event) => chooseModel(event.target.value as PhotoModel)}>
            {config.models.map((item) => (
              <option key={item.model} value={item.model}>
                {item.label} ({item.steps} steps)
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          GPU
          <select value={gpu} onChange={(event) => setGpu(event.target.value)}>
            {config.gpus.map((item) => (
              <option key={item.gpu} value={item.gpu}>
                {item.gpu} · {item.memoryGb} GB · ${(item.usdPerSecond * 3600).toFixed(2)}/h
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Shape
          <select value={aspect} onChange={(event) => setAspect(event.target.value)}>
            {config.aspects.map((item) => (
              <option key={item.aspect} value={item.aspect}>
                {item.aspect} ({item.width}×{item.height})
              </option>
            ))}
          </select>
        </label>
        <label className={styles.field}>
          Steps
          <input
            type="number"
            min={modelOption.stepRange[0]}
            max={modelOption.stepRange[1]}
            value={steps}
            onChange={(event) => setSteps(Number(event.target.value))}
          />
        </label>
        {!distilled && (
          <label className={styles.field}>
            Guidance
            <input
              type="number"
              step={0.5}
              min={1}
              max={config.limits.guidance[1]}
              value={guidance}
              onChange={(event) => setGuidance(Number(event.target.value))}
            />
          </label>
        )}
        <label className={styles.field}>
          Seed (empty: random)
          <input type="number" min={0} value={seed} onChange={(event) => setSeed(event.target.value)} />
        </label>
        <label className={styles.field}>
          Photos
          <select value={count} onChange={(event) => setCount(Number(event.target.value))}>
            {Array.from({ length: config.limits.count }, (_, n) => n + 1).map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        {session.prompts.length > 1 && (
          <label className={styles.field}>
            From prompt
            <select
              value={index}
              onChange={(event) => {
                const chosen = Number(event.target.value);
                setPromptIndex(chosen === session.prompts.length - 1 ? null : chosen);
              }}
            >
              {session.prompts.map((prompt, n) => (
                <option key={n} value={n}>
                  {n + 1} · {prompt.origin === "person" ? "your edit" : "model"}
                  {n === session.prompts.length - 1 ? " (latest)" : ""}
                </option>
              ))}
            </select>
          </label>
        )}
        <button type="button" onClick={paint} disabled={!config.configured || sending || session.busy !== null || session.prompts.length === 0}>
          {session.busy === "generating" && <span className="spinner" aria-hidden="true" />}
          {count === 1 ? "Paint it" : `Paint ${count}`}
        </button>
      </div>

      <p className={styles.note}>
        {seconds !== null
          ? `About ${Math.round(seconds)} s on the ${gpu}, ${usd(seconds * gpuOption.usdPerSecond)}, measured on ${measured?.photos} photo${measured?.photos === 1 ? "" : "s"} of this model on this GPU.`
          : `Not measured yet for ${modelOption.label} on the ${gpu} ($${(gpuOption.usdPerSecond * 3600).toFixed(2)} an hour of GPU); the first photo will say.`}{" "}
        After a pause the GPU starts cold first (a minute or two, billed too); the first start of a model on a GPU quantises it and
        takes longer, once.
        {" "}
        {modelOption.label}: {modelOption.licence}.
      </p>

      {session.busy === "generating" && (
        <p className={styles.status} role="status">
          <span className="spinner" aria-hidden="true" /> {BUSY_LABEL.generating} {session.progress}
        </p>
      )}

      {!session.busy && session.error && session.errorStep === "generating" && (
        <div className="error-banner" role="alert">
          The last photo failed: {session.error}
        </div>
      )}

      {!config.configured && <p className={styles.note}>Painting is off until your Modal token is in .env_global (above).</p>}

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
    </section>
  );
}
