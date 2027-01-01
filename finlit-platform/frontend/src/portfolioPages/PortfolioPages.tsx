// Task #929 (developer packs of 25 Dec 2026): All my investments (/my-investments), the Equity (/holdings), MF (/mf-portfolio) and ETF (/etf-portfolio)
// portfolios as the approved design draws them. The four share one frame, one stylesheet and one page code, so one component serves them all: it reads the
// member's list and the server's answers (usePageData.ts), runs the design's own page code (engine.js) inside the site's frame, and passes back what the
// member does: saving (save.ts), reading a file and searching (files.ts), links. Styles: portfolio-pages.css (the packs' stylesheet, scoped by
// scripts/port-portfolio-pack-css.mjs) and portfolio-pages-site.css (the site's frame). Describes the member's own list; never advice.
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { OPEN_AI } from "../components/assistantEvents";
import { apiSend, rowsWithBseIds } from "../lib/api";
import { prefs } from "../lib/prefs";
import { portfolio } from "../lib/portfolio";
import { isinMap } from "../lib/searchFilters";
import { reportError } from "../lib/resilience";
import { useDocTitle } from "../lib/title";
import { readHidden, setHidden, subscribe as onHidden } from "../p1/hide/mask";
import { BACK_WORDS, BrokerConsent, takeImport, useBrokerStatus } from "../portfolio/BrokerLink";
import { sendFeedback, type Goal } from "../swot/api";
import { BARS_MOVED, BAR_AWAY } from "../lib/stuckBars";
import { headerBottom } from "../portfolio/pack/PageTop";
import { useUI } from "../lib/ui";
import { createPortfolioPages, type Engine, type Host, type Query } from "./engine";
import { matchLines, readFile, search } from "./files";
import { createSaver } from "./save";
import { usePageData } from "./usePageData";
import type { PageKey } from "./types";
import "./portfolio-pages.css";
import "./portfolio-pages-site.css";

export const TITLE: Record<PageKey, string> = { all: "All my investments", equity: "Equity portfolio", mf: "MF portfolio", etf: "ETF portfolio" };
const DESC: Record<PageKey, string> = {
  all: "Your shares, mutual funds and ETFs in one place: how much you have, what it is made of, what you really own underneath, how healthy and how risky it is all together. Information only, not investment advice.",
  equity: "Your shares in one place: the money, how strong each one is, how spread out the list is, what moves together and where the risk comes from. Information only, not investment advice.",
  mf: "Your mutual funds in one place: the money, what the funds own, how much they overlap and where the risk comes from. Information only, not investment advice.",
  etf: "Your ETFs in one place: the money, the cost, what is inside them and where the risk comes from. Information only, not investment advice.",
};
export const PATH: Record<PageKey, string> = { all: "/my-investments", equity: "/holdings", mf: "/mf-portfolio", etf: "/etf-portfolio" };
const VIEW: Record<string, Record<string, string>> = { all: {}, equity: { p: "portfolio", d: "diversification", r: "risk" }, mf: { f: "funds", m: "mix", r: "risk" }, etf: { e: "etfs", i: "inside", r: "risk" } };
const LINKS: Host["links"] = { ai: "/ai", alerts: "/alerts", disclosures: "/legal/disclosures", discover: "/discover", learn: "/learn", plans: "/plans", sectors: "/sectors", terms: "/legal/terms", themes: "/discover", upstox: "", watchlist: "/watchlist" };
/** The page while its lists are on their way: the same boxes at their full height, so nothing jumps. */
const SKELETON = '<section class="card pad hd" aria-busy="true" role="status" aria-label="Loading your investments"><div class="pf-sk pf-w40"></div><div class="pf-sk pf-w70"></div><div class="pf-sk pf-w90"></div></section><section class="card pad pf-skt"><div class="pf-sk pf-w30"></div>' + '<div class="pf-sk"></div>'.repeat(9) + "</section>";
const LAYER = '<div id="pop"></div>';

/** Where an address of today, or one saved from the pages before (?tab=, ?view=, ?step=, #dividends), opens. */
export function queryOf(page: PageKey, search: string, hash: string): Query {
  const p = new URLSearchParams(search), tab = p.get("tab");
  return { pf: p.get("pf"), view: p.get("view") ?? (page === "all" ? null : tab), step: p.get("step"), open: page === "equity" && hash === "#dividends" ? "divd" : null };
}
/** /my-investments?tab=equity (mf, etf) was a view of that page; each is a page of its own now. */
export function movedTo(page: PageKey, search: string): string | null {
  const t = new URLSearchParams(search).get("tab"), to = page === "all" && t ? ({ equity: "equity", eq: "equity", mf: "mf", etf: "etf" } as Record<string, PageKey>)[t] : null;
  if (!to) return null;
  const p = new URLSearchParams(search); p.delete("tab"); p.delete("acc");
  return PATH[to] + (p.size ? `?${p}` : "");
}
export const addressOf = (page: PageKey, view?: string, step?: string, pf?: string) => {
  const p = new URLSearchParams(), v = view ? VIEW[page][view] : "";
  if (v) p.set("view", v);
  if (step) p.set("step", step);
  if (pf && pf !== "all") p.set("pf", pf);
  return PATH[page] + (p.size ? `?${p}` : "");
};
const YEARS: [string, number][] = [["Under 3 years", 2], ["3 to 5 years", 4], ["5 to 7 years", 6], ["Over 7 years", 10]];
export const goalOf = (goal?: string, comfort?: string): Goal => ({ years: YEARS.find((y) => y[0] === goal)?.[1] ?? null, risk: (["low", "medium", "high"] as const).find((r) => r === comfort?.toLowerCase()) ?? null });
export const goalWords = (g: Goal) => ({ goal: YEARS.find((y) => y[1] === g.years)?.[0], comf: g.risk ? g.risk[0].toUpperCase() + g.risk.slice(1) : undefined });

function useSiteHeader() {
  const h = useRef(0);
  useLayoutEffect(() => {
    const hd = document.querySelector<HTMLElement>("header.top");
    // on a phone the header scrolls away or stays, and the site's row of section chips (.ma-hub) sticks under it: what counts is how much stays on top
    const hub = document.querySelector<HTMLElement>(".ma-hub");
    const set = () => { const fixed = hd && /sticky|fixed/.test(getComputedStyle(hd).position); h.current = hd && fixed ? Math.max(0, Math.round(headerBottom(hd, hub?.hasAttribute(BAR_AWAY) ? null : hub))) : 0; document.documentElement.style.setProperty("--pf-hb", `${h.current}px`); };
    set(); addEventListener("resize", set); addEventListener(BARS_MOVED, set);   // the row slides away on the way down (lib/stuckBars.ts)
    const ro = typeof ResizeObserver !== "undefined" && hd ? new ResizeObserver(set) : null; if (hd) ro?.observe(hd); if (hub) ro?.observe(hub);
    return () => { removeEventListener("resize", set); removeEventListener(BARS_MOVED, set); ro?.disconnect(); document.documentElement.style.removeProperty("--pf-hb"); };
  }, []);
  return h;
}

export function PortfolioPages({ page }: { page: PageKey }) {
  useDocTitle(TITLE[page], DESC[page]);
  const nav = useNavigate(), loc = useLocation(), { toast } = useUI(), root = useRef<HTMLDivElement>(null), top = useSiteHeader(), eng = useRef<Engine | null>(null), at = useRef("");
  const x = usePageData(page), cur = useRef(x); cur.current = x;
  const [broken, setBroken] = useState(false), [linking, setLinking] = useState(false), broker = useBrokerStatus(page === "equity" || page === "all"), taken = useRef("");
  const moved = movedTo(page, loc.search);
  useEffect(() => { if (moved) nav(moved, { replace: true }); }, [moved, nav]);

  const isins = useMemo(() => isinMap(x.idx), [x.idx]), isinRef = useRef(isins); isinRef.current = isins;
  const reads = useRef(0), saver = useMemo(() => createSaver(cur.current.stored, {
    isinOf: (s) => isinRef.current?.get(s) ?? null,
    // the page keeps the list the member just saved until the site's own answer carries it: handing it the list from before the save would undo it on screen
    after: (kinds) => {
      const turn = ++reads.current, read = (): void => { void cur.current.again(kinds).then(() => { if (turn === reads.current && !saver.busy()) cur.current.setSaving(false); }, () => { if (turn === reads.current) setTimeout(read, 10_000); }); };
      read();
    },
  }), [page]);   // eslint-disable-line react-hooks/exhaustive-deps -- one saver for the page's life; each new list is handed to it below
  useEffect(() => { saver.reset(x.stored); }, [saver, x.stored]);

  // every saved share carries its ISIN, and a share whose symbol changed follows its ISIN to the new one (task #183)
  const holdings = x.state.holdings;
  useEffect(() => {
    if (!isins?.size || !x.idx || (page !== "equity" && page !== "all")) return;
    const listed = new Set(rowsWithBseIds(x.idx).map((r) => r[0])), symbolOf = new Map([...isins].map(([sym, i]) => [i, sym]));
    for (const h of holdings) {
      if (!h.isin && isins.get(h.symbol)) portfolio.update(h.id, { isin: isins.get(h.symbol) });
      else if (h.isin && !listed.has(h.symbol) && symbolOf.get(h.isin)) portfolio.update(h.id, { symbol: symbolOf.get(h.isin)! });
    }
  }, [isins, x.idx, holdings, page]);

  const offered = !!broker.data?.offered, links = useRef<Host["links"]>({ ...LINKS }).current;
  useEffect(() => { const to = offered ? "/holdings" : ""; if (links.upstox !== to) { links.upstox = to; eng.current?.redraw(); } }, [links, offered]);
  const host = useMemo((): Omit<Host, "root" | "layer" | "data" | "query"> => {
    const now = () => cur.current, kindName = { combined: "combined", eq: "eq", mf: "mf", etf: "etf" } as const, shownKey = { combined: "all", eq: "equity", mf: "mf", etf: "etf" } as const;
    const put = (href: string) => { at.current = href; nav(href, { replace: true, preventScrollReset: true }); };
    return {
      page0: page, goal0: goalWords(now().goal), links, top: () => top.current, hidden: readHidden, hide: setHidden,
      at: (p, v, s) => { const pf = new URLSearchParams(window.location.search).get("pf") ?? undefined, href = addressOf(p, v, s, pf); if (href !== window.location.pathname + window.location.search) put(href); },
      page: (p, v, s) => { void nav(addressOf(p, v, s)); },
      account: (id) => { const q = new URLSearchParams(window.location.search); if (id === "all") q.delete("pf"); else q.set("pf", id); put(PATH[page] + (q.size ? `?${q}` : "")); },
      seen: (ids) => { void apiSend("POST", "/api/me/whats-new", { page, ids }).catch(() => undefined); },
      tell: (v) => { prefs.set({ portfolioNotes: v as "c" | "d" | "w" | "n" }); return Promise.resolve(); },
      ai: (k) => { const d = now().data.ai[shownKey[k]]; queueMicrotask(() => now().askAi(kindName[k], !!d)); },
      goal: (g, c) => now().setGoal(goalOf(g, c)),
      vote: (k, id, point, v) => (id ? sendFeedback(k, id, point, v, now().goal) : Promise.reject(new Error("no summary"))),
      save: (a, b) => { now().setSaving(true); return saver.save(a, b); },
      match: (lines, k) => matchLines(lines, k, now().known), read: (f, k, pw) => readFile(f, k, now().idx, pw), search: (q, k) => search(q, k, now().known), lists: (k) => now().lists(k),
      download: (name, text, mime) => { const u = URL.createObjectURL(new Blob([text], { type: mime })), a = document.createElement("a"); a.href = u; a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000); },
      upstox: () => setLinking(true), alert: (id) => { const s = id && now().data.db[id] ? id : null; void nav(s ? `/alerts?symbol=${encodeURIComponent(s)}` : "/alerts"); },
      answers: (a) => now().answers(a), retry: (k) => now().retry(k), report: reportError, // "Ask FinLit AI" opens the site's own panel over this page, as the header's button does
      go: (href) => { if (href === LINKS.ai) dispatchEvent(new Event(OPEN_AI)); else void nav(href); },
      link: (k, r) => (k === "eq" ? `/stocks/${encodeURIComponent(r.s ?? "")}` : k === "etf" ? `/etfs/${encodeURIComponent(r.s ?? r.id ?? "")}` : `/funds/${r.code ?? r.id}`),
    };
  }, [page, nav, saver, top, links]);

  // the page is drawn once its lists are here, and lives until the member leaves it; new figures are handed to it below
  const live = x.ready && !moved;
  useLayoutEffect(() => {
    const el = root.current; if (!el) return;
    if (!live) { el.innerHTML = SKELETON; return; }
    const layer = document.createElement("div");
    layer.id = "pf-layer"; layer.dataset.textAsis = ""; layer.innerHTML = LAYER;
    document.body.appendChild(layer); el.innerHTML = "";
    const here = window.location.pathname + window.location.search; at.current = here;
    try {
      eng.current = createPortfolioPages({ ...host, root: el, layer, data: cur.current.data, query: queryOf(page, window.location.search, window.location.hash) });
      setBroken(false);
    } catch (e) {
      reportError(e); setBroken(true); el.innerHTML = "";
    }
    const off = onHidden(() => eng.current?.redraw());
    return () => { off(); try { eng.current?.destroy(); } finally { eng.current = null; layer.remove(); } };
  }, [live, host, page]);
  useLayoutEffect(() => { try { eng.current?.update(x.data); } catch (e) { reportError(e); } }, [x.data]);

  // an address opened while the page is on screen (a link to another section, Back)
  useEffect(() => {
    const here = loc.pathname + loc.search;
    if (loc.pathname !== PATH[page] || here === at.current) return;
    at.current = here;
    eng.current?.go(queryOf(page, loc.search, loc.hash));
  }, [loc, page]);

  // a linked broker's holdings come back as ?broker=, and go through the same check as an uploaded file (task #816)
  const params = useMemo(() => new URLSearchParams(loc.search), [loc.search]), nonce = params.get("broker"), back = params.get("broker_error"), haveNames = !!x.idx;
  useEffect(() => {
    if (!nonce && !back) return;
    const clean = () => { const p = new URLSearchParams(window.location.search); p.delete("broker"); p.delete("broker_error"); const href = PATH[page] + (p.size ? `?${p}` : ""); at.current = href; nav(href, { replace: true }); };
    if (back) { toast(BACK_WORDS[back] ?? BACK_WORDS.broker); clean(); return; }
    if (!nonce || !haveNames || !live || taken.current === nonce) return;
    taken.current = nonce; clean();
    takeImport(nonce).then(({ file }) => eng.current?.open("takefile", file), () => toast(BACK_WORDS.expired));
  }, [nonce, back, haveNames, live, page, nav, toast]);

  // fonts that arrive later change widths: what sticks and what is fitted is measured again
  useEffect(() => { void document.fonts?.ready?.then(() => dispatchEvent(new Event("resize"))); }, []);

  return <>
    {broken && <div className="card" role="alert" style={{ margin: 16, padding: 20 }}><h1 className="ui-title">{TITLE[page]}</h1><p>This page could not be drawn just now. Your list is safe. Please reload the page.</p></div>}
    <div className="pf-pages" id="content" data-text-asis="" ref={root} tabIndex={-1} />
    {linking && broker.data && <BrokerConsent status={broker.data} onClose={() => setLinking(false)} />}
  </>;
}
