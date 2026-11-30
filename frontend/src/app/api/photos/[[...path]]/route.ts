import { NextRequest, NextResponse } from "next/server";

// 127.0.0.1, not "localhost" - see app/api/analyze/route.ts for why.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const UNREACHABLE = `Could not reach the backend at ${BACKEND_URL}. Is it running? (cd backend && uv run uvicorn src.main:app --reload)`;

// AI photos (backend src/api/photo_routes.py, docs/decisions/photos.md).
// Like the packages proxy, this names every path it relays - a session or
// photo id is 16 hex characters - and forwards nothing else with the
// storage key attached: painting one is money on Modal's GPU. It relays
// the images and the dataset as they came.
const ID = /^[0-9a-f]{16}$/;

function headers(json: boolean): HeadersInit {
  const apiKey = process.env.STORAGE_API_KEY;

  return {
    ...(json ? { "Content-Type": "application/json" } : {}),
    ...(apiKey ? { "X-API-Key": apiKey } : {}),
  };
}

function notFound(path: string[]) {
  return NextResponse.json({ error: `Unknown photos endpoint: ${path.join("/")}` }, { status: 404 });
}

async function relayJson(url: string, init: RequestInit) {
  let response: Response;

  try {
    response = await fetch(url, init);
  } catch {
    return NextResponse.json({ error: UNREACHABLE }, { status: 502 });
  }

  const text = await response.text();

  try {
    return NextResponse.json(JSON.parse(text), { status: response.status });
  } catch {
    return NextResponse.json(
      { error: `The backend answered ${response.status} with something that is not JSON.` },
      { status: 502 }
    );
  }
}

async function relayFile(url: string) {
  let response: Response;

  try {
    response = await fetch(url, { cache: "no-store", headers: headers(false) });
  } catch {
    return NextResponse.json({ error: UNREACHABLE }, { status: 502 });
  }

  if (!response.ok) {
    const text = await response.text();
    try {
      return NextResponse.json(JSON.parse(text), { status: response.status });
    } catch {
      return NextResponse.json({ error: `The backend answered ${response.status}.` }, { status: response.status });
    }
  }

  // The file's own type, name and length, and nothing else of the
  // backend's response.
  const relayed = new NextResponse(response.body, { status: response.status });
  for (const name of ["content-type", "content-disposition", "content-length"]) {
    const value = response.headers.get(name);
    if (value) relayed.headers.set(name, value);
  }

  return relayed;
}

// GET /api/photos/config | preprompt | sessions | summary
// GET /api/photos/sessions/<id>
// GET /api/photos/sessions/<id>/photos/<pid>/image
// GET /api/photos/dataset?format=jsonl|csv&all=true
export async function GET(request: NextRequest, { params }: { params: { path?: string[] } }) {
  const path = params.path ?? [];
  const joined = path.join("/");
  const json = { cache: "no-store" as const, headers: headers(false) };

  // no-store everywhere: Next.js caches server-side GET fetches by default
  // (the incident behind app/api/jobs/[jobId]/route.ts), and a session is
  // polled while it is busy.
  if (["config", "preprompt", "sessions", "summary"].includes(joined)) {
    return relayJson(`${BACKEND_URL}/photos/${joined}`, json);
  }

  if (joined === "dataset") {
    const format = request.nextUrl.searchParams.get("format") === "csv" ? "csv" : "jsonl";
    const all = request.nextUrl.searchParams.get("all") === "true";
    return relayFile(`${BACKEND_URL}/photos/dataset?format=${format}&all=${all}`);
  }

  const [sessions, session, photos, photo, image] = path;

  if (sessions !== "sessions" || !session || !ID.test(session)) return notFound(path);

  if (path.length === 2) return relayJson(`${BACKEND_URL}/photos/sessions/${session}`, json);

  if (path.length === 5 && photos === "photos" && ID.test(photo) && image === "image") {
    return relayFile(`${BACKEND_URL}/photos/sessions/${session}/photos/${photo}/image`);
  }

  return notFound(path);
}

// POST /api/photos/sessions                  -> a new session ({text | draftId, title, indications})
// POST /api/photos/sessions/<id>/prompt      -> a new prompt from the model
// POST /api/photos/sessions/<id>/photos      -> paint ({aspect, steps, guidance, seed, count, promptIndex})
export async function POST(request: NextRequest, { params }: { params: { path?: string[] } }) {
  const path = params.path ?? [];
  const [sessions, session, action] = path;
  const body = (await request.text()) || "{}";
  const init = { method: "POST", headers: headers(true), body };

  if (path.length === 1 && sessions === "sessions") return relayJson(`${BACKEND_URL}/photos/sessions`, init);

  if (path.length === 3 && sessions === "sessions" && ID.test(session) && (action === "prompt" || action === "photos")) {
    return relayJson(`${BACKEND_URL}/photos/sessions/${session}/${action}`, init);
  }

  return notFound(path);
}

// PUT /api/photos/preprompt                               -> save it ({text, note})
// PUT /api/photos/sessions/<id>/prompt                    -> a person's edit ({prompt})
// PUT /api/photos/sessions/<id>/photos/<pid>/judgement    -> a verdict ({verdict, reasons, note})
export async function PUT(request: NextRequest, { params }: { params: { path?: string[] } }) {
  const path = params.path ?? [];
  const [first, session, action, photo, judgement] = path;
  const body = (await request.text()) || "{}";
  const init = { method: "PUT", headers: headers(true), body };

  if (path.length === 1 && first === "preprompt") return relayJson(`${BACKEND_URL}/photos/preprompt`, init);

  if (first !== "sessions" || !session || !ID.test(session)) return notFound(path);

  if (path.length === 3 && action === "prompt") return relayJson(`${BACKEND_URL}/photos/sessions/${session}/prompt`, init);

  if (path.length === 5 && action === "photos" && ID.test(photo) && judgement === "judgement") {
    return relayJson(`${BACKEND_URL}/photos/sessions/${session}/photos/${photo}/judgement`, init);
  }

  return notFound(path);
}
