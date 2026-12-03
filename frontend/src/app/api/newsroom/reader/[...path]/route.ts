import { NextRequest, NextResponse } from "next/server";

// 127.0.0.1, not "localhost" - see app/api/analyze/route.ts for why.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

/**
 * The reader's lists and articles for an operator, who may ask for the
 * edition the public reader does not show (docs/decisions/editions.md,
 * "The public reader"). The same backend routes as app/api/reader/, with
 * `edition` forwarded - and the key, without which the backend answers a
 * Devastating question with a 401.
 *
 * Not under /api/reader/ on purpose: Caddy serves that without the site
 * password (docker/caddy/Caddyfile, @reader), and everything else, this
 * included, behind it. That password is what makes an operator one, so
 * this route must never move into @reader
 * (backend/tests/test_deployment_config.py holds it out).
 */
const PATHS = /^(articles(\/[0-9a-f]{16})?|stories)$/;

const FORWARDED = ["topic", "language", "offset", "limit", "edition"];

// Read here, on the server; it never reaches the browser.
function headers(json: boolean): HeadersInit {
  const apiKey = process.env.STORAGE_API_KEY;

  return {
    ...(json ? { "Content-Type": "application/json" } : {}),
    ...(apiKey ? { "X-API-Key": apiKey } : {}),
  };
}

export async function GET(request: NextRequest, { params }: { params: { path: string[] } }) {
  const path = params.path.join("/");

  if (!PATHS.test(path)) {
    return NextResponse.json({ error: "Not found" }, { status: 404 });
  }

  const query = new URLSearchParams();

  for (const name of FORWARDED) {
    const value = request.nextUrl.searchParams.get(name);
    if (value) query.set(name, value);
  }

  let response: Response;

  try {
    // no-store, as in app/api/reader/articles/route.ts.
    response = await fetch(`${BACKEND_URL}/reader/${path}?${query}`, {
      cache: "no-store",
      headers: headers(false),
    });
  } catch {
    return NextResponse.json(
      {
        error: `Could not reach the backend at ${BACKEND_URL}. Is it running? (cd backend && uv run uvicorn src.main:app --reload)`,
      },
      { status: 502 }
    );
  }

  try {
    return NextResponse.json(await response.json(), { status: response.status });
  } catch {
    return NextResponse.json(
      { error: `The backend answered ${response.status} without JSON.` },
      { status: 502 }
    );
  }
}
