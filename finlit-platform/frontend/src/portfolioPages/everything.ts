// Task #929: All my investments from GET /api/me/portfolio-pages/all (first, rest), with the funds' and ETFs' own answers for their rows. Pure.
import type { Book } from "../lib/etfBook";
import type { AllInvestments, Company } from "../lib/myInvest";
import type { MfSpread } from "../lib/mfPortfolio";
import type { Inside } from "../lib/etfPortfolio";
import type { Portfolio } from "../lib/portfolio";
import { cname } from "../lib/screener659p7";
import { insideFunds, mixOf } from "./funds";
import { insideEtfs } from "./etfs";
import { macroName } from "./inside";
import { newsOf, pressOf, asOfLine, dayOf, nr, onDay, stateOf, whole, type Answer, type Names, type Press } from "./shared";
import { bareCo } from "./equity";
import type { Has, Co, Everything, Industry, NewsItem, PageData } from "./types";

export type AllFirst = { kinds?: Has; all: AllInvestments; mfBook: { portfolios: Portfolio[] }; etfBook: Book };
export type AllRest = { press?: Press; industries: { rows?: Industry[]; groups?: number; week?: string | null; why?: string; locked?: boolean }; whatsNew: { items: NewsItem[]; tell: string | null } };

const MADE: Record<string, string> = { indian: "Indian shares", abroad: "Shares abroad", gold: "Gold and silver", debt: "Debt and cash", other: "Other", notLoaded: "File not loaded yet" };
const KIND = { shares: "Shares", funds: "Mutual funds", etfs: "ETFs" } as const, LAST: Record<string, number> = { "Listed abroad": 1, "Not classified": 2, Unsized: 2 };
const bySize = (a: string) => ({ Large: 0, Mid: 1, Small: 2, Micro: 3 })[a] ?? 4 + (LAST[a] ?? 0);

/** Where a company comes from, in words: "Directly and in 2 funds". */
export function viaWords(c: Pick<Company, "held" | "via">, etfs: Set<string>): string {
  const e = c.via.filter((v) => etfs.has(v)), f = c.via.filter((v) => !etfs.has(v)), list = (a: string[], many: string) => (a.length > 2 ? `${a.length} ${many}` : a.join(" and ")), through = [list(f, "funds"), list(e, "ETFs")].filter(Boolean).join(" and ");
  return c.held.includes("D") ? (through ? `Held directly, and through ${through}` : "Held directly") : through ? `Through ${through}` : "";
}

export function everything(a: AllInvestments | undefined, inside?: { spread?: MfSpread; etfs?: Inside }): Everything | null {
  if (!a) return null;
  const etfN = new Set(a.etfs.map((e) => cname(e.name) || e.symbol)), etfNames = new Set(a.etfs.flatMap((e) => [e.symbol, e.name ?? "", cname(e.name)])), of = new Map(a.etfs.map((e) => [e.symbol, nr(e.of, 1) ?? 0])), nm = new Map(a.etfs.map((e) => [e.symbol, cname(e.name) || e.symbol]));
  const f = insideFunds(inside?.spread), t = insideEtfs(inside?.etfs, (s) => nm.get(s) ?? s, (s) => of.get(s) ?? 0), fw = new Map(a.funds.map((x) => [x.code, nr(x.of, 1) ?? 0]));
  const top = (m: Record<string, number> | null) => { const x = Object.entries(m ?? {}).sort((p, q) => q[1] - p[1])[0]; return x ? `${x[0]} ${Math.round(x[1])}%` : ""; };
  const kinds: Everything["kinds"] = {};
  for (const p of a.risk.parts) { const k = a.risk.kinds[p.kind]; kinds[KIND[p.kind]] = { w: nr(p.money, 1), beta: nr(p.beta), risk: nr(p.riskShare, 1), swing: nr(k?.swing, 1), fall: nr(k?.worstFall, 1), yrs: nr(k?.years, 1) }; }
  const cut = (L: { name: string; all: number; direct: number }[], order: (n: string) => number) => L.filter((x) => x.all > 0).sort((x, y) => order(x.name) - order(y.name) || y.all - x.all).map((x): [string, number, number] => [x.name === "Unsized" ? "Not sized" : macroName(x.name), nr(x.all) ?? 0, nr(x.direct) ?? 0]);
  const shares = a.sectors.reduce((s, x) => ({ d: s.d + x.direct, f: s.f + x.funds, e: s.e + x.etfs }), { d: 0, f: 0, e: 0 }), gap = a.etfs.filter((e) => e.premium != null && !/international|abroad/i.test(e.categoryLabel ?? "")).sort((x, y) => Math.abs(y.premium!) - Math.abs(x.premium!))[0];
  const fundEach = f && inside?.spread ? inside.spread.funds.map((x, i) => ({ n: f.funds[i].n, w: fw.get(x.code) ?? 0, mix: mixOf(x.assetSplit), sz: f.funds[i].sz, top: top(f.funds[i].mac) })) : [];
  return {
    beta: nr(a.risk.beta), why: a.risk.why, byValue: a.byValue, files: a.sources.filesTo, kinds, made: a.madeOf.rows.filter((r) => r.all > 0).map((r) => [MADE[r.key] ?? r.label, nr(r.shares) ?? 0, nr(r.funds) ?? 0, nr(r.etfs) ?? 0, nr(r.all) ?? 0]),
    each: [...(t?.rows ?? []).map((r) => ({ n: r.n, w: r.w, mix: r.mix, sz: r.sz, top: r.big ?? "" })), ...fundEach].sort((x, y) => Number(etfN.has(y.n)) - Number(etfN.has(x.n)) || y.w - x.w), none: a.madeOf.notLoaded.map((x) => cname(x.name)),
    sect: cut(a.sectors.map((s) => ({ name: s.sector, all: s.all, direct: s.direct })), (n) => LAST[n] ?? 0), sizes: cut(a.sizes.map((s) => ({ name: s.size, all: s.all, direct: s.direct })), bySize),
    from: ([["Held directly", shares.d], ["Through mutual funds", shares.f], ["Through ETFs", shares.e]] as [string, number][]).filter((x) => x[1] > 0).map(([n, v]) => [n, nr(v) ?? 0]),
    comp: a.companies.map((c) => ({ n: cname(c.name), s: c.abroad ? "" : c.symbol ?? "", mac: macroName(c.macro), size: c.size ?? "", pr: whole(c.score), lab: null, d: nr(c.direct, 4) ?? 0, m: nr(c.funds, 4) ?? 0, e: nr(c.etfs, 4) ?? 0, via: viaWords(c, etfNames) })),
    gap: gap ? { n: cname(gap.name) || gap.symbol, v: nr(gap.premium) ?? 0 } : null, worst: nr(a.risk.bench?.worstFall, 1),
  };
}

export type AllInput = { symbols: string[]; names: Names; first?: Answer<AllFirst>; rest?: Answer<AllRest>; inside?: { spread?: MfSpread; etfs?: Inside }; err?: { first?: string | null; rest?: string | null } };
export function allData(x: AllInput): Partial<PageData> {
  const a = x.first?.parts.all, db: Record<string, Co> = {}, rows = new Map((a?.shares ?? []).map((s) => [s.symbol, s])), src = a?.sources, r = x.rest?.parts, first = stateOf(x.first, "all", x.err?.first);
  for (const s of x.symbols) {
    const c = bareCo(s, x.names(s)), q = rows.get(s);
    if (q) { c.n = cname(q.name) || c.n; c.p = nr(q.price); c.d = nr(q.chg1d); c.pr = whole(q.score); if (q.size) c.size = q.size; if (q.macro && q.macro !== "Not classified") c.mac = q.macro; c.ri = [nr(q.beta), null, null, null, null, nr(q.chg1y, 1), null, null, null, null]; }
    db[s] = c;
  }
  const prism = a?.plan !== "silver" || (a?.shares ?? []).some((s) => s.score != null);
  return { db, all: everything(a, x.inside), prism, prismWhy: prism ? "" : "FinLit Prism scores come with Gold.", priceDate: src?.pricesTo ? dayOf(src.pricesTo) : null, navDate: src?.navsTo ? dayOf(src.navsTo) : null, ind: r?.industries?.rows ?? [], groups: r?.industries?.groups ?? 0, indWeek: r?.industries?.week ?? null,
    news: newsOf(r?.whatsNew), press: pressOf(r?.press, x.symbols), tell: r?.whatsNew?.tell ?? null, st: { all: first, facts: first },
    asOf: asOfLine([src?.pricesTo && `Prices: close of ${onDay(src.pricesTo)}`, src?.navsTo && `NAVs of ${onDay(src.navsTo)}`, src?.filesTo && `Fund and ETF files up to ${onDay(src.filesTo)}`]) };
}
