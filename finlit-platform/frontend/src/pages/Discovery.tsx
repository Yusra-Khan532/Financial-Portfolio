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
import { BASE, BRIEF_CARDS, EVENTS, bucketPath, fmtDate, legacyPath, slug, useDiscover, useSources, type Board, type SrcData } from "../discovery/model";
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

const INFO = "Information only.", nf = (n: number) => n.toLocaleString("en-IN");
const PLAIN: Record<string, [string, string]> = {
  companies: ["All companies on Discover", `Every company placed in Discover, in one table with ready-made views and filters. ${INFO}`],
  industries: ["Sectors on Discover", `The companies of Discover by NSE macro sector, sector and industry. ${INFO}`],
};

/** Discover's list views, a filing group and a call topic, in the words the server sends (seo.render_changes, render_group, render_calls, render_topic). */
function viewHead(pathname: string, board: Board | undefined, calls: SrcData | undefined): [string, string] | null {
  const [view, at, ...more] = pathname.split("/").filter(Boolean).slice(1);
  if (!view || more.length) return null;
  if (view === "changes" && at) {
    const e = EVENTS.find((x) => x.k === at), brief = BRIEF_CARDS.find((x) => x.k === at);
    if (brief) return [brief.t, `${brief.t} from full company briefs. ${INFO}`];
    if (!e || !board) return null;
    const n = board.rows.filter((r) => r.ev[at]).length;
    return [`${e.t}: Filings of the Last ${board.days} Days`, `${n ? `${nf(n)} listed Indian ${n === 1 ? "company" : "companies"}` : "No company"} on FinLit Discover made ${n ? "at least one" : "an"} exchange filing in the last ${board.days} days that FinLit sorts under ${e.t}. ${INFO}`];
  }
  if (view === "calls") {
    if (!calls) return null;
    if (!at) return ["Indian Earnings Calls by Topic", `The newest earnings calls of ${nf(calls.companies)} listed Indian companies, sorted into ${calls.buckets.length} topics. ${INFO}`];
    const t = calls.buckets.find((x) => bucketPath("calls", x.name) === `${BASE}/calls/${at}`);
    return t ? [`${t.label}: Indian Earnings Calls`, `${t.label}: ${nf(t.companies)} listed Indian ${t.companies === 1 ? "company names its keywords on its" : "companies name its keywords on their"} newest earnings call. ${INFO}`] : null;
  }
  if (at) return null;
  if (view === "changes" && board) return ["What Changed: Filings of Listed Indian Companies",
    `Order wins, new capacity, acquisitions, fund raising, credit ratings and more: what listed Indian companies filed in the last ${board.days} days. ${INFO}`];
  if (view === "sectors" && board) return ["NSE Sectors and Industries: Listed Indian Companies",
    `${nf(board.rows.filter((r) => r.mac).length)} listed Indian companies on FinLit Discover by NSE macro sector, sector and industry. ${INFO}`];
  return PLAIN[view] ?? null;
}

/** The title and description of the page at this address: a theme's page and a sector's have their own, as the server sends them (seo.render_theme). */
export function headOf(pathname: string, board: Board | undefined, calls?: SrcData): [string, string] {
  const own = levelHead(pathname, board) ?? viewHead(pathname, board, calls);
  if (own) return own;
  const at = pathname.match(/^\/discover\/themes\/([^/]+)\/*$/)?.[1], t = at ? board?.themes.find((x) => slug(x.name) === at) : undefined;
  if (!t) return ["Discover", ABOUT];
  const what = t.n ? `${t.n} listed Indian ${t.n === 1 ? "company has" : "companies have"} ${t.label} as ${t.n === 1 ? "its" : "their"} main theme${t.also ? `, and ${alsoWords(t.also)}` : ""}.`
    : `No company on FinLit Discover has ${t.label} as its main theme now${t.also ? `; ${t.also} ${t.also === 1 ? "mentions" : "mention"} it` : ""}.`;
  return [`${t.label}: Listed Indian Companies`, `${what} Placed by their own investor presentations. Information only.`];
}

export function DiscoveryPage() {
  const d = useDiscover(), { pathname } = useLocation();
  const calls = useSources(/^\/discover\/calls(\/|$)/.test(pathname) ? "calls" : null).data;      // the answer the view itself reads: one request for both
  const [title, about] = useMemo(() => headOf(pathname, d.board, calls), [pathname, d.board, calls]);
  useDocTitle(title, about);
  return <DiscoverProvider d={d}><RotDate.Provider value={d.rotLabel ?? (fmtDate(d.rotDate) || "the latest week")}><DiscoverShell /></RotDate.Provider></DiscoverProvider>;
}
export { BASE };
