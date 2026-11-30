// AI photos for an article (docs/decisions/photos.md). Mirrors
// backend/src/models/photos/photo.py and src/api/photo_routes.py - keep
// the two in step, as lib/types.ts is kept with the analysis responses.

export type PhotoVerdict = "use" | "almost" | "reject";

export type PromptOrigin = "model" | "person";

export type PhotoBusy = "prompting" | "generating";

export type ReasonPart = "good" | "prompt" | "image";

/** A model id from the backend's painter.MODELS: sd35-large, sd35-large-turbo, sd35-medium, flux-dev, flux-schnell. */
export type PhotoModel = string;

export interface GpuOption {
  gpu: string;
  memoryGb: number;
  usdPerSecond: number;
}

export interface ModelOption {
  model: PhotoModel;
  label: string;
  steps: number;
  stepRange: [number, number];
  /** null: distilled, no guidance pass. */
  guidance: number | null;
  licence: string;
  note: string;
}

export interface PhotoPrompt {
  /** What the image model is asked, in English. */
  prompt: string;
  scene: string;
  rationale: string;
  avoid: string[];
  /** Alt text, in the article's language. */
  alt: string;
  language: string | null;
  origin: PromptOrigin;
  /** The LLM that answered; null for a person's edit. */
  model: string | null;
  prepromptId: string;
  indications: string;
  readChars: number;
  seconds: number | null;
  at: string;
}

export interface PhotoJudgement {
  verdict: PhotoVerdict;
  reasons: string[];
  note: string;
  at: string;
}

export interface Photo {
  id: string;
  file: string;
  promptIndex: number;
  prompt: string;
  promptOrigin: PromptOrigin;
  prepromptId: string;
  aspect: string;
  width: number;
  height: number;
  steps: number;
  guidance: number;
  seed: number;
  /** Which model was asked for (a PhotoModel id). */
  variant: PhotoModel;
  /** What the Modal app reported painting with. */
  model: string;
  /** The Modal GPU type asked for (sets the price). */
  gpu: string;
  /** The GPU it ran on, as CUDA named it. */
  device: string;
  /** The GPU's seconds painting it, as Modal measured. */
  seconds: number | null;
  /** Request to answer, cold start included. */
  roundTripSeconds: number;
  /** `seconds` times the GPU's price: the painting only. */
  costUsd: number | null;
  at: string;
  judgement: PhotoJudgement | null;
}

export interface PhotoSession {
  id: string;
  title: string;
  text: string;
  draftId: string | null;
  prompts: PhotoPrompt[];
  photos: Photo[];
  busy: PhotoBusy | null;
  progress: string | null;
  error: string | null;
  /** The step `error` came from, so it shows beside its button. */
  errorStep?: PhotoBusy | null;
  createdAt: string;
  updatedAt: string;
}

export interface PhotoSessionSummary {
  id: string;
  title: string;
  draftId: string | null;
  photos: number;
  judged: number;
  verdicts: Record<PhotoVerdict, number>;
  latestPhotoId: string | null;
  busy: PhotoBusy | null;
  createdAt: string;
  updatedAt: string;
}

export interface PhotoReason {
  id: string;
  label: string;
  part: ReasonPart;
}

export interface PhotoConfig {
  configured: boolean;
  gpus: GpuOption[];
  models: ModelOption[];
  promptModel: string | null;
  aspects: { aspect: string; width: number; height: number }[];
  defaults: { model: PhotoModel; gpu: string; aspect: string; count: number };
  limits: {
    guidance: [number, number];
    count: number;
    articleCharsRead: number;
    promptChars: number;
  };
  verdicts: { verdict: PhotoVerdict; label: string }[];
  reasons: PhotoReason[];
}

export interface PrepromptVersion {
  id: string;
  text: string;
  savedAt: string | null;
  note: string;
}

export interface PrepromptState {
  current: PrepromptVersion;
  versions: PrepromptVersion[];
  defaultId: string;
  defaultText: string;
  fixedRules: string;
}

export interface Tally {
  photos: number;
  judged: number;
  use: number;
  almost: number;
  reject: number;
  useRate: number | null;
}

export interface PhotoSummary {
  preprompts: (Tally & {
    id: string;
    savedAt: string | null;
    note: string;
    isDefault: boolean;
    current: boolean;
    excerpt: string;
  })[];
  byOrigin: Record<PromptOrigin, Tally>;
  reasons: (PhotoReason & { count: number })[];
  notUsed: { photos: number; namingPrompt: number; namingImage: number; namingNeither: number };
  cost: {
    photos: number;
    gpuSeconds: number;
    usd: number;
    medianSeconds: number | null;
    /** Measured per model and GPU on the photos so far. */
    rates: {
      variant: PhotoModel;
      gpu: string;
      photos: number;
      seconds: number;
      usd: number;
      secondsPerStepMegapixel: number | null;
    }[];
  };
}

export const BUSY_LABEL: Record<PhotoBusy, string> = {
  prompting: "Writing the prompt…",
  generating: "Painting on the GPU…",
};

export const VERDICT_CLASS: Record<PhotoVerdict, string> = {
  use: "badge-true",
  almost: "badge-misleading",
  reject: "badge-false",
};

export function imageUrl(sessionId: string, photoId: string): string {
  return `/api/photos/sessions/${sessionId}/photos/${photoId}/image`;
}

/** Every call through the one proxy, app/api/photos/[[...path]]/route.ts. */
export async function photosApi<T>(path: string, init?: { method?: "GET" | "POST" | "PUT"; body?: unknown }): Promise<T> {
  const response = await fetch(`/api/photos/${path}`, {
    method: init?.method ?? "GET",
    cache: "no-store",
    headers: init?.body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: init?.body !== undefined ? JSON.stringify(init.body) : undefined,
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail ?? data?.error;
    const message = Array.isArray(detail)
      ? detail.map((item: { msg?: string }) => item.msg ?? String(item)).join("; ")
      : detail;
    throw new Error(message ? String(message) : `Request failed (${response.status})`);
  }

  return data as T;
}

/** "$0.015" for cents, "$1.23" above a dollar. */
export function usd(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return value < 1 ? `$${value.toFixed(3)}` : `$${value.toFixed(2)}`;
}
