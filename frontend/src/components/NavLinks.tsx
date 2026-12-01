"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

// Two groups, because the pages are two kinds of thing. The newsroom is
// the path an article takes - found, analysed, followed, published - and
// FlowSteps draws it on those pages. The lab is every tool for looking
// inside one stage on its own: one claim, one enrichment, the scraper,
// the sources, the graph, the evaluation. Trace leads them: it is the one
// that joins every stage for one article, and links out to the rest.
type NavLink = { href: string; label: string; elsewhere?: boolean };

const GROUPS: { label: string; links: NavLink[] }[] = [
  {
    label: "Newsroom",
    links: [
      { href: "/discover", label: "Discover" },
      { href: "/", label: "Analyze" },
      { href: "/live", label: "Live" },
      { href: "/reader", label: "Reader" },
      { href: "/drafts", label: "Drafts" },
      // The article's opening photo, painted by AI and judged by a person
      // (docs/decisions/photos.md). Behind the site password like Drafts.
      { href: "/photos", label: "Photos" },
    ],
  },
  {
    // The readers' app (docs/decisions/news-map.md): public, like the reader.
    label: "Readers",
    links: [
      // Another site: /universe only redirects to it (app/universe/route.ts).
      { href: "/universe", label: "Universe", elsewhere: true },
      { href: "/map", label: "Map" },
      { href: "/today", label: "Today" },
      { href: "/for-you", label: "For you" },
      { href: "/account", label: "Account" },
    ],
  },
  {
    label: "Lab",
    links: [
      { href: "/trace", label: "Trace" },
      { href: "/claim", label: "Claim Check" },
      { href: "/enrich", label: "Enrichment" },
      { href: "/corrector", label: "Corrector" },
      { href: "/scraper", label: "Scraper" },
      { href: "/sources", label: "Sources" },
      { href: "/graph", label: "Graph" },
      { href: "/evaluation", label: "Evaluation" },
    ],
  },
];

// The pages served without the site password (docker/caddy/Caddyfile,
// @reader). Everything else answers a public visitor with 401.
const PUBLIC = ["/reader", "/map", "/today", "/for-you", "/account"];

function isActive(pathname: string, href: string): boolean {
  // "/" would match every page by prefix; it is active only on itself.
  if (href === "/") return pathname === "/";
  // A section's own pages count too: /reader/<id> is still Reader.
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function NavLinks() {
  const pathname = usePathname();
  const onPublicPage = PUBLIC.some((page) => isActive(pathname, page));

  return (
    <nav className="nav-groups">
      {GROUPS.map((group) => (
        <div className="nav-group" key={group.label} role="group" aria-label={group.label}>
          <span className="nav-group-label" aria-hidden="true">
            {group.label}
          </span>
          {group.links.map((link) => {
            const active = isActive(pathname, link.href);
            // A plain link: next/link would prefetch the redirect and try to
            // render the other site as one of this app's pages.
            if (link.elsewhere) {
              return (
                <a key={link.href} href={link.href} className="nav-link">
                  {link.label}
                </a>
              );
            }
            return (
              <Link
                key={link.href}
                href={link.href}
                // Next.js prefetches every visible link in production. On the
                // public reader that is a request per link a visitor's browser
                // cannot pass the password for - a 401 each, and possibly a
                // password prompt nobody asked for. A click still navigates.
                prefetch={onPublicPage && !PUBLIC.includes(link.href) ? false : undefined}
                className={active ? "nav-link is-active" : "nav-link"}
                aria-current={active ? "page" : undefined}
              >
                {link.label}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}
