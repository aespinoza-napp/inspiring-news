export const dynamic = "force-dynamic";

/**
 * The menu's way to the readers' universe (universe/, its own site at its
 * own address): a redirect to wherever this deployment serves it.
 *
 * A route rather than a link with the address in it, because the pages are
 * prerendered: an address read while building would be the build
 * machine's, for good. Read here on each click instead, from the variable
 * Caddy serves the universe by (docker/caddy/Caddyfile), so the two cannot
 * disagree: a bare name is HTTPS, `http://<ip>` is as written. Unset is a
 * laptop, where scripts/preview_universe.py serves it on port 4321.
 *
 * The address comes from the environment only, never from the request, so
 * this cannot be made to send anyone anywhere else.
 */
export async function GET() {
  const address = process.env.UNIVERSE_ADDRESS || "http://127.0.0.1:4321";

  // The compose files' "no universe here": a name nothing resolves to.
  if (address.includes("universe.invalid")) {
    return new Response("This site does not serve the universe.", { status: 404 });
  }

  const url = /^https?:\/\//.test(address) ? address : `https://${address}`;

  return new Response(null, {
    status: 307,
    headers: { Location: `${url.replace(/\/+$/, "")}/`, "Cache-Control": "no-store" },
  });
}
