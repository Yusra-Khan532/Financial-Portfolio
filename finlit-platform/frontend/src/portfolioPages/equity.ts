// Task #929: the Equity page's figures from GET /api/me/portfolio-pages/equity (first, rest, leaders) and Discover's board for the themes. Pure.
import type { Board } from "../discovery/model";
import type { DivAnswer } from "../lib/fdIncome";
import { isReady, type Overview, type Ready } from "../lib/portfolioOverview";
import { cname } from "../lib/screener659p7";
import type { Changes } from "../lib/whatChanged";
import { themeView } from "../portfolio/pack/EqThemes";
import type { PageResponse } from "../portfolio/types";
import type { ScoreAnswer } from "../portfolio/useScore";
import { newsOf, pressOf, NOT_PLACED, SIZE_OF, filings, dayOf, nr, stateOf, tidy, whole, worst, type Answer, type Names, type Press, type State } from "./shared";
import type { Has, Against, Co, Industry, NewsItem, PageData, RiskSide, SpreadSide, Theme } from "./types";

type Mark = { available: boolean; label?: string | null; rank?: number | null; ranked?: number | null; group?: string | null; sector?: string | null; sectorKind?: string | null; rel52?: number | null; direction?: string | null; pending?: string | null };
export type EqFirst = { kinds?: Has; overview: Overview; leadership: { available: boolean; asOf?: string; rows?: Record<string, Mark> }; facts: Record<string, { m1: number | null; y1: number | null; below: number | null; day: string | null }> };
type RiskShare = { symbol: string; size: string | null; beta: number | null; explained: number | null; swing: number | null; worstFall: number | null; years: number | null; oneYear: number | null; listShare: number | null; riskShare: number | null; why: string | null };
type RiskSize = { size: string; n: number; avgBeta: number | null; listShare: number | null; adds: number | null; oneYear: number | null; benchOneYear: number | null; downPer100: number | null; upPer100: number | null };
type Vs = { name: string; swing: number | null; worstFall: number | null; worst10?: { list: number | null; index: number | null } | null; beta: number | null };
export type EqRiskView = { to: string | null; counted: number; shares: RiskShare[]; sizes: RiskSize[]; betas: { weighted: number | null; nifty: number | null } | null;
  glance: { list: { swing: number | null; worstFall: number | null; years: number | null } | null; vs?: Record<string, Vs> } | null; unknown?: string[] };
export type EqRest = {
  page: PageResponse; risk: EqRiskView & { byValue?: EqRiskView | null }; changes: Changes; press?: Press; dividends: DivAnswer; whatsNew: { items: NewsItem[]; tell: string | null };
  trend: { locked?: boolean; why?: string; perShare?: Record<string, { st: string | null; lt: string | null }> }; score: ScoreAnswer & { readings?: { business?: { figure?: number } } };
  industries: { rows?: Industry[]; week?: string | null; groups?: number; why?: string; locked?: boolean; plan?: string };
};
export type EqLeaders = { leaders: { rows: PageData["leaders"] } };

/** The six parts Discover's tilt compares, in the page's words. */
const TILT: Record<string, [string, string]> = {
  "Growth & Profitability": ["Growth and profitability", ""], Valuation: ["Valuation", "higher is cheaper"], Quality: ["Quality", ""], Risk: ["Safety index", "higher is safer"],
  "Short-term technical view": ["Short-term trend", ""], "Long-term technical view": ["Long-term trend", ""],
};
export const LABEL: Record<string, string> = { leader: "Leader", in_line: "In line", laggard: "Laggard" };
const INDEX: Record<string, string> = { "NIFTY 50": "Nifty 50", "NIFTY 500": "Nifty 500", "NIFTY Midcap 150": "Midcap 150", "NIFTY Smallcap 250": "Smallcap 250" };
const VS: Record<string, [string, string]> = { NIF50: ["n50", "Nifty 50"], NIF500: ["n500", "Nifty 500"], NIFMID150: ["mid", "Midcap 150"], NIFSMA250: ["sml", "Smallcap 250"] };
const DIVK: Record<string, string> = { interim_dividend: "Interim dividend", final_dividend: "Final dividend", special_dividend: "Special dividend" };

/** A company nothing is known about yet but its symbol. */
export const bareCo = (s: string, k: ReturnType<Names>): Co => ({
  s, n: k?.n || s, ind: k?.ind ?? "", sec: k?.sec ?? "", mac: k?.mac ?? NOT_PLACED, size: k?.size ?? "", th: "", p: null, d: null, pr: null, st: null, lt: null, lab: null, rk: null, of: null, co: null, pts: null, vs: "", lat: "",
  pend: "", prov: false, ra: null, fi: null, ri: null, pil: null,
});
const any = <T>(a: T[]) => (a.some((x) => x != null) ? a : null);
const fig = (f: { value: number | null } | undefined, d = 2) => nr(f?.value, d);

function reported(c: Co, h: Ready): void {
  c.p = nr(h.price); c.d = nr(h.changePct); c.bank = h.isBank;
  c.ra = any([whole(h.marketCapCr), fig(h.ratios.dividend_yield), fig(h.ratios.pe), fig(h.ratios.roe), fig(h.ratios.debt_to_equity), fig(h.ratios.pb)]);
  const y = h.financials.year;
  if (y.available) c.fi = [h.basis === "standalone" ? "S" : h.basis === "consolidated" ? "C" : null, fig(y.revenue), fig(y.other_income), fig(y.operating_profit), fig(y.finance_costs), fig(y.tax_ratio), fig(y.net_profit), fig(y.eps)];
  const x = h.prism;
  if (!x) return;
  c.pr = whole(x.final); c.st = whole(x.shortTerm?.score); c.lt = whole(x.longTerm?.score); c.prov = x.state === "provisional";
  if (x.parts) c.pil = any([whole(x.parts.fundamental), whole(x.parts.valuation), whole(x.parts.quality), whole(x.parts.risk)]);
  if (x.final == null && x.reason) c.prw = x.reason;
}
export function marked(c: Co, m: Mark | undefined): void {
  if (!m?.available || !m.label) return;
  c.lab = LABEL[m.label] ?? null; c.rk = m.rank ?? null; c.of = m.ranked ?? null; c.pts = nr(m.rel52, 1);
  c.vs = m.sectorKind === "peer_average" ? "peer average" : m.sector ?? ""; c.lat = m.direction === "gaining" ? "g" : m.direction === "weakening" ? "w" : ""; c.pend = m.pending ?? "";
}

/** Beta, swing and the rest of the list one way of counting: by what is held now, or every share the same. */
export function riskSide(x: EqRiskView | null | undefined): RiskSide | null {
  if (!x?.betas || !x.glance) return null;
  const sz: Record<string, (number | null)[]> = {}, vs: Record<string, Against> = {};
  for (const z of x.sizes) if (z.n > 0 && z.listShare != null && z.avgBeta != null) sz[z.size] = [nr(z.avgBeta), nr(z.listShare, 1), nr(z.adds), nr(z.oneYear, 1), nr(z.benchOneYear, 1), whole(z.downPer100), whole(z.upPer100), z.n];
  for (const [k, v] of Object.entries(x.glance.vs ?? {})) { const m = VS[k]; if (m) vs[m[0]] = [m[1], nr(v.swing, 1), nr(v.worstFall, 1), nr(v.worst10?.index, 1), nr(v.worst10?.list, 1), nr(v.beta)]; }
  return { beta: nr(x.betas.weighted), nifty: nr(x.betas.nifty), swing: nr(x.glance.list?.swing, 1), fall: nr(x.glance.list?.worstFall, 1), years: nr(x.glance.list?.years, 1), sz, vs,
    rs: Object.fromEntries(x.shares.map((s) => [s.symbol, [nr(s.listShare, 1), nr(s.riskShare, 1)]])) };
}

export function themesOf(board: Board | undefined, universe: Parameters<typeof themeView>[1], symbols: string[]): { themes: Theme[]; of: Record<string, string> } {
  if (!board) return { themes: [], of: {} };
  const v = themeView(board, universe, symbols), of: Record<string, string> = {};
  v.themes.forEach((t) => t.mine.forEach((m) => { of[m.s] = t.short; }));
  const url = (slug: string) => `/discover/themes/${slug}`;
  return { of, themes: [
    ...v.themes.map((t) => ({ n: t.short, c: t.n, m: nr(t.m3, 1), u: t.rated ? Math.round((t.up / t.rated) * 100) : null, un: t.up, ur: t.rated, url: url(t.slug), sh: t.mine.map((m) => ({ s: m.s, mv: nr(m.r3m, 1), g: m.st === "MoU / pilot" ? "MoU or pilot" : m.st })), also: t.mention })),
    ...v.mentionOnly.map((t) => ({ n: t.short, c: 0, m: null, u: null, un: 0, ur: 0, url: url(t.slug), sh: [], also: t.mine })) ] };
}

/** A part that answered, but is kept for a higher plan. */
const kept = (x: { locked?: boolean; plan?: string; why?: string } | undefined): State | null => (x?.locked ? { s: "lock", why: x.why, title: `This part comes with ${x.plan === "silver" ? "Silver" : "Gold"}` } : null);

export type EqInput = {
  symbols: string[]; names: Names; first?: Answer<EqFirst>; rest?: Answer<EqRest>; leaders?: Answer<EqLeaders>; err?: Partial<Record<"first" | "rest" | "leaders" | "themes", string | null>>;
  board?: Board; universe?: Parameters<typeof themeView>[1];
};
/** Everything on the Equity page that comes from the server; the member's own list, accounts and choices are added by the page. */
export function equityData(x: EqInput): Partial<PageData> {
  const f = x.first?.parts, r = x.rest?.parts, err = x.err ?? {}, db: Record<string, Co> = {}, page = r?.page?.page ?? null, meta = r?.page?.meta ?? {};
  const over = new Map((f?.overview?.holdings ?? []).map((h) => [h.symbol, h])), risk = new Map((r?.risk?.byValue ?? r?.risk)?.shares.map((s) => [s.symbol, s]) ?? []), th = themesOf(x.board, x.universe, x.symbols);
  for (const s of x.symbols) {
    const c = bareCo(s, x.names(s)), h = over.get(s), m = meta[s], q = f?.facts?.[s], k = risk.get(s);
    if (m) {
      c.n = cname(m.name) || c.n; c.ind = tidy(m.nse?.industry) || c.ind; c.sec = tidy(m.nse?.sector) || c.sec || tidy(m.sector); c.size = SIZE_OF[m.size] ?? c.size;
      if (m.nse?.macro_sector) c.mac = m.nse.macro_sector;
    }
    if (isReady(h)) { if (!m && h.name) c.n = cname(h.name); reported(c, h); if (!c.ind) c.ind = tidy(h.industry); }
    else if (h) { c.prw = h.reason; c.p = nr(h.price); c.d = nr(h.changePct); }   // no report to show, but the listed price is known
    marked(c, f?.leadership?.rows?.[s]);
    c.th = th.of[s] ?? ""; c.co = nr(page?.avg_with_rest?.[s]);
    c.ri = any([nr(k?.beta), nr(k?.explained, 0), nr(k?.swing, 1), k?.years != null && k.years < 2.95 ? nr(k.years, 1) : null, nr(k?.worstFall, 1), nr(q?.y1 ?? k?.oneYear, 1), nr(q?.below, 1), nr(q?.m1, 1), nr(k?.riskShare, 1), c.pil?.[3] ?? null]);
    db[s] = c;
  }
  const o = f?.overview, prism = !o || o.model === "prism", R = r?.risk, S = r?.score, P = page?.score, T = r?.page?.styleTilt;
  const side = (b: { score: number; comovement: number; sector_spread: number; effective_stocks: number; effective_sectors: number } | null | undefined, of: number): SpreadSide | null =>
    (b ? { score: whole(b.score), sec: whole(b.sector_spread), ind: whole(b.comovement), n: nr(b.effective_stocks, 1), of, secN: nr(b.effective_sectors, 1) } : null);
  const e = riskSide(R), v = riskSide(R?.byValue), counted = R?.counted ?? 0, uncounted = new Set([...(R?.unknown ?? []), ...(R?.shares ?? []).filter((s) => s.beta == null).map((s) => s.symbol)]);
  const market = S?.byValue?.market, rr = S?.readings?.risk as { beta?: number; swing?: number; swingIndex?: number; worstFall?: number; worstFallIndex?: number } | undefined;
  const n500 = (R?.byValue ?? R)?.glance?.vs?.NIF500, ix = S?.benchmark ? INDEX[S.benchmark] ?? S.benchmark : "Nifty 50", years = (o?.holdings ?? []).filter(isReady).map((h) => h.financials.year.period).filter((p): p is string => !!p);
  const st = (n: string) => stateOf(x.rest, n, err.rest), day = (o?.holdings ?? []).filter(isReady).map((h) => h.priceAsOf ?? "").sort().at(-1) || null;
  const trendSt = kept(r?.trend) ?? (prism ? stateOf(x.first, "overview", err.first) : { s: "lock" as const, title: "This part comes with Gold", why: "The two trends come with FinLit Prism, on Gold." });
  return {
    db, prism, prismWhy: prism ? "" : "FinLit Prism scores come with Gold.", priceDate: day && dayOf(day), to: R?.to ?? null, finYear: years.length && years.every((y) => y === years[0]) ? years[0] : null,
    st: {
      all: stateOf(x.first, "overview", err.first), facts: stateOf(x.first, "overview", err.first), changes: st("changes"), risk: st("risk"), spread: st("page"), score: kept(S) ?? st("score"), dividends: st("dividends"),
      trends: trendSt, industries: kept(r?.industries) ?? (r?.industries && !r.industries.rows?.length && r.industries.why ? { s: "fail", why: r.industries.why } : st("industries")),
      leaders: worst(stateOf(x.first, "leadership", err.first), stateOf(x.leaders, "leaders", err.leaders)), peers: stateOf(x.first, "leadership", err.first),
      themes: x.board ? { s: "ok" } : err.themes ? { s: "fail", why: err.themes } : { s: "wait" }, tilt: T && "locked" in T ? { s: "lock", title: "This part comes with Gold", why: T.reason } : st("page"),
    },
    div: Object.fromEntries(Object.entries(r?.dividends?.companies ?? {}).map(([s, c]) => [s, c.dividends.filter((d) => d.amount > 0).map((d) => ({ d: d.date, a: d.amount, k: DIVK[d.type] ?? "Dividend" }))])),
    corr: page ? { syms: page.order, m: page.corr } : { syms: [], m: [] }, n500: n500?.swing != null && n500.worstFall != null ? { sw: n500.swing, wf: n500.worstFall } : null,
    news: newsOf(r?.whatsNew), press: pressOf(r?.press, x.symbols), tell: r?.whatsNew?.tell ?? null, ind: r?.industries?.rows ?? [], groups: r?.industries?.groups ?? 0, indWeek: r?.industries?.week ?? null,
    wc: filings(r?.changes), wcn: x.symbols.length - (r?.changes?.notPlaced.length ?? 0), wcDays: r?.changes?.days ?? 90, nid: (r?.changes?.notPlaced ?? []).map((c) => c.s),
    eqr: R && e ? { to: R.to, counted, left: x.symbols.filter((s) => uncounted.has(s)), v, e } : null, sprd: page ? { v: side(S?.byValue?.spread, S?.valued ?? page.order.length), e: side(P, page.order.length) } : null,
    scr: S && !S.locked ? { total: whole(S.total), why: S.totalWhy ?? null, of: S.valued ?? S.of ?? x.symbols.length, biz: whole((S.readings as EqRest["score"]["readings"])?.business?.figure),
      r: rr?.beta != null ? { v: nr(rr.beta), I: [ix, nr(rr.swingIndex, 1), nr(rr.worstFallIndex, 1)], sw: nr(rr.swing, 1), wf: nr(rr.worstFall, 1) }
        : market ? { v: nr(market.beta), I: ["Nifty 50", nr(market.vol_nifty, 1), nr(market.max_fall_nifty, 1)], sw: nr(market.vol, 1), wf: nr(market.max_fall, 1) } : null } : null,
    tilt: T && "parts" in T ? T.parts.map((p) => [TILT[p.part]?.[0] ?? p.part, whole(p.avgPercentile), TILT[p.part]?.[1] ?? "", p.wording ?? ""]) : [],
    leaders: x.leaders?.parts.leaders?.rows ?? [], themes: th.themes,
  };
}
