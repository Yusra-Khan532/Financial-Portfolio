// Draws one of the four pages in a test, from the made-up members of made.ts, the way usePageData.ts puts the answers together.
import { createPortfolioPages, type Engine, type Host, type Query } from "../engine";
import { equityData } from "../equity";
import { etfData, etfRows } from "../etfs";
import { allData } from "../everything";
import { fundRows, mfData } from "../funds";
import type { PState } from "../../lib/portfolio";
import { equityList, etfList, fundList } from "../lists";
import { namesOf } from "../shared";
import { emptyData, type PageData, type PageKey } from "../types";
import { throughRows } from "../usePageData";
import type { made } from "./made";

export function dataOf(page: PageKey, m: ReturnType<typeof made>): PageData {
  const names = namesOf(m.index), symbols = m.symbols, eqL = equityList(m.state.portfolio as PState, (s) => names(s)?.n ?? s), mfP = m.mf.first.parts.portfolio!, etfP = m.etf.first.parts.portfolio!;
  const mfL = fundList(mfP, "main", (id) => mfP.holdings.find((h) => h.id === id)?.name ?? id), etfL = etfList(etfP, m.etf.first.parts.book!, (s) => etfP.items.find((e) => e.symbol === s)?.name ?? s);
  let part: Partial<PageData>;
  if (page === "equity") part = equityData({ symbols, names, first: m.equity.first, rest: m.equity.rest, leaders: m.equity.leaders });
  else if (page === "mf") part = mfData({ first: m.mf.first, rest: m.mf.rest, list: mfL });
  else if (page === "etf") part = etfData({ first: m.etf.first, rest: m.etf.rest, list: etfL });
  else {
    part = allData({ symbols, names, first: m.all.first, rest: m.all.rest, inside: { spread: m.mf.rest.parts.spread, etfs: m.etf.rest.parts.inside } });
    Object.assign(part, throughRows(m.changes as never, m.all.first.parts.all, part.all));
    part.st = { ...part.st, changes: { s: "ok" }, mfList: { s: "ok" }, etfList: { s: "ok" } };
  }
  return { ...emptyData("2026-12-28"), ...part, rev: 1, has: m.has, loaded: { eq: true, mf: true, etf: true }, list: { eq: eqL.eq, mf: fundRows(mfP, mfL, m.mf.rest.parts.risk), etf: etfRows(etfP, etfL, m.etf.rest.parts.risk), sx: [...eqL.sx, ...mfL.sx, ...etfL.sx], acc: eqL.acc } };
}

export type Drawn = { root: HTMLElement; layer: HTMLElement; engine: Engine; errors: unknown[]; calls: [string, unknown[]][]; text: () => string };
export function draw(page: PageKey, data: PageData, query: Query = {}, over: Partial<Host> = {}): Drawn {
  document.body.innerHTML = '<div id="content" class="pf-pages"></div><div id="pf-layer"><div id="pop"></div></div>';
  const root = document.getElementById("content")!, layer = document.getElementById("pf-layer")!, errors: unknown[] = [], calls: [string, unknown[]][] = [];
  const say = (name: string, back?: unknown) => (...a: unknown[]) => { calls.push([name, a]); return back; };
  const host = {
    root, layer, data, page0: page, query, goal0: {}, links: { ai: "/ai", alerts: "/alerts", disclosures: "/legal/disclosures", discover: "/discover", learn: "/learn", plans: "/plans", sectors: "/sectors", terms: "/legal/terms", themes: "/discover", upstox: "", watchlist: "/watchlist" },
    top: () => 0, hidden: () => false, report: (e: unknown) => { errors.push(e); }, link: (_: unknown, r: { s?: string; id?: string }) => `/stocks/${r.s ?? r.id}`,
    match: async () => [], search: async () => [], read: async () => ({ t: "broken" }), save: say("save", Promise.resolve()), tell: say("tell", Promise.resolve()), vote: say("vote", Promise.resolve()),
    ...Object.fromEntries(["hide", "at", "page", "account", "seen", "ai", "goal", "download", "upstox", "alert", "answers", "retry", "go"].map((k) => [k, say(k)])), ...over,
  } as unknown as Host;
  const engine = createPortfolioPages(host);
  return { root, layer, engine, errors, calls, text: () => (root.textContent ?? "").replace(/\s+/g, " ") };
}
