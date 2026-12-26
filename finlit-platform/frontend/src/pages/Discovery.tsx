// Discover (task #241: its own page under Find stocks; task #260: one real path per view; task #715: the Discover page pack of 13 Dec 2026).
// Task #715 replaces the presentation: the page shell, Themes, What changed and Sectors live in components/discover/v715/ (styles/discover715.css);
// All companies and Earnings calls in components/discover/v715b/. The data stays in discovery/model.ts (useDiscover) and discovery/ctx.tsx; the theme,
// filing-group, sector, industry and call-topic pages (/discover/themes/<slug> …) keep their layout (discovery/Views.tsx, Sources.tsx).
// Describes what companies say and file; never a pick. Information only, not investment advice.
import { useMemo } from "react";
import { Navigate, useLocation } from "react-router";
import { useDocTitle } from "../lib/title";
import { DiscoverProvider } from "../discovery/ctx";
import { RotDate } from "../discovery/Info";
import { BASE, fmtDate, legacyPath, slug, useDiscover, type Board } from "../discovery/model";
import { alsoWords } from "../discovery/words";
import { DiscoverShell } from "../components/discover/v715/Shell";
import "../styles/sectors-pack.css";
import "../styles/screeners243.css";
import "../discovery/discover.css";

/** /discovery (task #241's address) and its hash routes open the same page on /discover. */
export function DiscoveryRedirect() {
  const { hash, search } = useLocation();
  return <Navigate to={legacyPath(hash) + search} replace />;
}

const ABOUT = "Companies grouped by what they are building: the themes their own investor presentations talk about (AI, defence, solar, batteries, data centres, EVs and more), with the stage, recent filings, NSE sectors and industries, Sector Rotation, Sector Pulse and FinLit's readings. Information only, not advice.";

/** A macro sector's, a sector's or an industry's page: its companies on the board, in the words the server sends (seo.render_sector_page). */
function levelHead(pathname: string, board: Board | undefined): [string, string] | null {
  const [view, a, b, ...more] = pathname.split("/").filter(Boolean).slice(1);
  if (!board || !a || more.length || (view !== "sectors" && (view !== "industries" || b))) return null;
  const is = (name: string | null | undefined, at: string) => !!name && slug(name) === at;
  const rows = board.rows.filter((r) => (view === "industries" ? is(r.ind, a) : is(r.mac, a) && (!b || is(r.sc, b)))), n = rows.length;
  if (!n) return null;
  const [name, kind, said] = view === "industries" ? [rows[0].ind, "industry", `${rows[0].ind} Industry`] : b ? [rows[0].sc, "sector", `${rows[0].sc} Sector`] : [rows[0].mac, "macro sector", `${rows[0].mac} (Macro Sector)`];
  return [`${said}: Listed Indian Companies`, `${n} listed Indian ${n === 1 ? "company" : "companies"} on FinLit Discover ${n === 1 ? "is" : "are"} in NSE's ${name} ${kind}. With the themes of their own investor presentations. Information only.`];
}

/** The title and description of the page at this address: a theme's page and a sector's have their own, as the server sends them (seo.render_theme). */
export function headOf(pathname: string, board: Board | undefined): [string, string] {
  const level = levelHead(pathname, board);
  if (level) return level;
  const at = pathname.match(/^\/discover\/themes\/([^/]+)\/*$/)?.[1], t = at ? board?.themes.find((x) => slug(x.name) === at) : undefined;
  if (!t) return ["Discover", ABOUT];
  const what = t.n ? `${t.n} listed Indian ${t.n === 1 ? "company has" : "companies have"} ${t.label} as ${t.n === 1 ? "its" : "their"} main theme${t.also ? `, and ${alsoWords(t.also)}` : ""}.`
    : `No company on FinLit Discover has ${t.label} as its main theme now${t.also ? `; ${t.also} ${t.also === 1 ? "mentions" : "mention"} it` : ""}.`;
  return [`${t.label}: Listed Indian Companies`, `${what} Placed by their own investor presentations. Information only.`];
}

export function DiscoveryPage() {
  const d = useDiscover(), { pathname } = useLocation();
  const [title, about] = useMemo(() => headOf(pathname, d.board), [pathname, d.board]);
  useDocTitle(title, about);
  return <DiscoverProvider d={d}><RotDate.Provider value={d.rotLabel ?? (fmtDate(d.rotDate) || "the latest week")}><DiscoverShell /></RotDate.Provider></DiscoverProvider>;
}
export { BASE };
