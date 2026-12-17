// Task #660 (SW-16, the 13 Dec v2 pack: "set the title as soon as the route changes"): while a page's code is still loading, the tab named the page
// you left (/faq -> /screener kept "All FAQs · FinLit" for about 0.9 s after the FAQ was gone). The route's own loading screen now names the page it
// is opening, from the site's menus (lib/nav.ts), in the site's "<page> · FinLit" form; the page sets its own fuller title once it has loaded.
import { MENU, HEADER_ITEMS, isHere, type NavItem } from "./nav";

const ITEMS: NavItem[] = [...MENU.flatMap((g) => g.items), ...HEADER_ITEMS];
const NAMED: Record<string, string> = { "/": "FinLit Ventures", "/faq": "All FAQs", "/plans": "Plans", "/login": "Sign in", "/companies": "Companies A to Z", "/status": "Status" };

export function routeTitle(path: string): string {
  const p = path.replace(/\/+$/, "") || "/";
  if (NAMED[p]) return p === "/" ? NAMED[p] : `${NAMED[p]} · FinLit`;
  const co = /^\/stocks\/([^/]+)$/.exec(p);
  if (co) return `${decodeURIComponent(co[1]).toUpperCase()} · FinLit`;
  const exact = ITEMS.find((it) => it.to === p);
  if (exact) return `${exact.label} · FinLit`;
  const under = ITEMS.filter((it) => isHere(p, it)).sort((a, b) => b.to.length - a.to.length)[0];
  return under ? `${under.label} · FinLit` : "FinLit";
}
