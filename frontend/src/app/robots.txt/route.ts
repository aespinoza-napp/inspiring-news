import { siteOrigin } from "@/lib/publicSite";

export const dynamic = "force-dynamic";

/**
 * What a search engine may read: the pages Caddy serves without the site
 * password (docker/caddy/Caddyfile, @reader) that say the same to every
 * reader, with the scripts and data those pages draw from, and where the
 * sitemap is. Everything else answers a crawler 401, so it is told not to
 * ask; /for-you and /account are public but one person's own.
 *
 * Not a lock: the password is. And a route, not a file in public/, because
 * the sitemap's address must be absolute and is only known per request.
 */
const ALLOWED = ["/reader", "/map", "/today", "/api/reader/", "/api/map/", "/_next/static/"];

export async function GET(request: Request) {
  const lines = [
    "User-agent: *",
    ...ALLOWED.map((path) => `Allow: ${path}`),
    "Disallow: /",
    "",
    `Sitemap: ${siteOrigin(request)}/reader/sitemap.xml`,
    "",
  ];

  return new Response(lines.join("\n"), {
    headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=3600" },
  });
}
