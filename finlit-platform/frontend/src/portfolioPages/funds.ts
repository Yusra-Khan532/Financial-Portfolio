// Task #929: the Mutual funds page's figures from GET /api/me/portfolio-pages/mf (first, rest). Pure.
import { shortFund, type MfRisk } from "../lib/mfPack";
import type { Holding, MfPortfolio, MfSpread, TrendRead } from "../lib/mfPortfolio";
import { dayMonth, type Changes } from "../lib/whatChanged";
import { cname } from "../lib/screener659p7";
import type { Portfolio } from "../lib/portfolio";
import { fundType, type MfList } from "./lists";
import { indexName, insideFilings, macroRows, ownMacro, parts, sizeParts, yearsOf, type Look } from "./inside";
import { asOfLine, nr, stateOf, whole, type Answer, type State } from "./shared";
import type { FundInside, FundRisk, MixRow, NewsItem, PageData, TrendCells } from "./types";

export type MfFirst = { portfolio: MfPortfolio; book: { portfolios: Portfolio[] } };
export type MfRest = { spread: MfSpread; risk: MfRisk; changes: Changes & { part?: Record<string, number> }; whatsNew: { items: NewsItem[]; tell: string | null } };

const fundName = (h: { name: string | null; code: number }) => cname((h.name ?? "").split(" - ")[0]) || `Fund ${h.code}`;
/** "HDFC Mutual Fund" -> "HDFC". */
export const houseOf = (amc: string | null | undefined) => String(amc ?? "").replace(/\s+(Mutual Fund|MF)$/i, "").trim();

/** One fund as a row of the page, without what the member holds of it. */
export function fundRow(h: Holding, r: MfRisk["funds"][number] | undefined, tag: string) {
  const s = h.score, old = (h.xirrDays ?? 0) >= 365, p = s?.parts;
  return {
    id: h.id, code: h.code, folio: h.folio ?? "", n: fundName(h) + tag, house: houseOf(h.amc), plan: h.plan ?? "", cat: h.categoryLabel ?? "Other", type: fundType(h.category, h.name), isin: h.isin ?? "",
    p: nr(h.nav, 4), d: nr(h.change?.pct), y1: nr(h.returns.r1y), y3: nr(h.returns.r3y), y5: nr(h.returns.r5y), ter: nr(h.ter), aum: whole(h.aum),
    sc: s?.locked ? null : whole(s?.final), scw: s?.locked ? "Fund scores come with a higher plan." : s?.reason ?? "", stt: /provisional/i.test(s?.status ?? "") ? "Provisional" : s?.final != null ? "Rated" : "Not rated",
    rk: s?.rank?.rank ?? null, of: s?.rank?.of ?? null, pt: [whole(p?.performance), whole(p?.risk), whole(p?.cost), whole(p?.quality)],
    yr: old ? nr(h.xirr, 1) : null, yw: h.xirrWhy ?? "", yo: old,
    sw: nr(r?.swing, 1), wf: nr(r?.worstFall, 1), ft: whole(r?.fallsTaken), bb: r?.compared === false ? null : nr(r?.betaOwn), bn: r?.benchmark ? indexName(r.benchmark) : "", rs: nr(r?.riskShare, 1), ex: whole(r?.explained), dn: whole(r?.downPer100), up: whole(r?.upPer100), ix: nr(r?.benchOneYear, 1),
  };
}
export function fundRows(p: MfPortfolio | undefined, list: MfList | null, risk: MfRisk | undefined) {
  const by = new Map((risk?.funds ?? []).map((f) => [f.code, f])), all = p?.holdings ?? [], kin = (h: Holding, k: (x: Holding) => string) => all.filter((o) => fundName(o) === fundName(h) && k(o) === k(h)).length;
  const kind = (h: Holding) => [h.plan, h.option].filter((v) => v && v !== "Growth").join(" · ");
  // two plans, options or folios of one fund: each row says which it is
  const tag = (h: Holding) => (kin(h, () => "") < 2 ? "" : kin(h, kind) < 2 ? ` · ${kind(h)}` : ` · ${h.folio ? `folio ${h.folio}` : kind(h)}`);
  return all.map((h) => ({ ...fundRow(h, by.get(h.code), tag(h)), ...(list?.held.get(h.id) ?? { q: null, b: null, dt: "", ac: "main" }) }));
}

/** The look-through trend: how many stocks, and their part of the money, in each of the nine boxes and the four business boxes. Shares are fractions. */
export function trendCells(t: TrendRead | null | undefined, nameOf: (s: string) => string): TrendCells | null {
  if (!t) return null;
  const keys = Object.keys(t.grid), g = parts(keys.map((k) => t.grid[k].share), 100, 0), named = (a: string[]) => a.map((s): [string, string] => [s, nameOf(s)]), b = t.business;
  return { n: t.n, rated: t.rated, grid: Object.fromEntries(keys.map((k, i) => [k, [t.grid[k].n, g[i], named(t.grid[k].symbols)]])), mid: t.between ?? 0,
    biz: [b.strong_up, b.strong_down, b.weak_up, b.weak_down].map((x) => [x.n, whole(x.share * 100) ?? 0, named(x.symbols)]), lt: t.words.longTerm, st: t.words.shortAgainstLong };
}

const n2 = (v: number) => v.toFixed(2), pl = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
/** The six readings of "Do your funds overlap?": the word is the server's, the line under it the figure behind it. */
function boxesOf(x: MfSpread, nameOf: (c: number) => string, companies: number, unread: number): FundInside["boxes"] {
  const r = x.readings, t = r.together, o = r.overlap, rg = t.range, loaded = x.funds.length - unread, h = x.funds.filter((f) => f.amc === r.houses.top), money = h.reduce((a, f) => a + f.weight, 0);
  return [
    ["Move together", rg ? `Like ${t.independent.toFixed(1)} of ${pl(t.of, "fund")}` : "Not known yet", rg ? (t.of === 2 ? `Their weekly NAVs, against each other: ${n2(rg[0])}` : `Their pairs read ${n2(rg[0])} to ${n2(rg[1])}`) : "Needs two funds with a year of NAVs"],
    ["Stocks in both", o.top ? (o.top.pct > 0 ? `${o.top.pct.toFixed(1)}% at most` : "None") : "Not known yet", o.top ? (o.top.pct > 0 ? `${nameOf(o.top.a)} and ${nameOf(o.top.b)}, in ${pl(o.top.n, "stock")}` : "The files that can be read share no stock") : "Needs the holdings of two funds"],
    ["Same theme", r.theme.theme ? String(r.theme.theme) : "None", r.theme.theme ? r.theme.funds.map(nameOf).join(" and ") : "No two thematic funds share a theme"],
    ["Fund houses", r.houses.word, `${houseOf(r.houses.top)} runs ${r.houses.count} of ${pl(x.funds.length, "fund")}${x.basis === "value" ? `, ${money.toFixed(1)}% of the money` : ""}`],
    ["Asset mix", r.assets.equityShare == null ? "Not known yet" : r.assets.word, r.assets.equityShare == null ? "Needs the monthly file of a fund" : `${Math.round(r.assets.equityShare * 100)}% in shares${unread ? ", in the funds that can be read" : ""}`],
    ["Stocks underneath", companies ? pl(companies, "company", "companies") : "Not known yet", !companies ? "Needs the monthly file of a fund" : unread ? `In the ${loaded === 1 ? "one fund" : `${loaded} funds`} that can be read` : "Inside your funds"],
  ];
}

export function mixOf(split: { equity?: number; debt?: number; cash?: number; other?: number } | null | undefined): [string, number][] | null {
  if (!split) return null;
  const eq = split.equity ?? 0, ot = (split.debt ?? 0) + (split.cash ?? 0) + (split.other ?? 0);
  if (!(eq + ot > 0)) return null;
  const p = parts([eq, ot], 100, 0);
  return ([["Shares", p[0]], ["Cash, debt, gold", p[1]]] as [string, number][]).filter((x) => x[1] > 0);
}

export function insideFunds(x: MfSpread | undefined): FundInside | null {
  if (!x || !x.funds?.length || !x.readings) return null;
  const label = new Map(x.funds.flatMap((f) => [f.code, ...(f.codes ?? [])].map((c) => [c, f.label?.replace(/ \(\d+ holdings\)$/, "") || shortFund(f.name)] as const))), nameOf = (c: number) => label.get(c) ?? `Fund ${c}`;
  const look = x.lookThrough?.macro as Look | undefined, m = macroRows(look), missing = new Set(x.coverage.missing), un = x.mix.sharesUnknown, [sh, ot, no] = parts([x.mix.shares, x.mix.debt + x.mix.other, un]);
  const co = new Map<string, string>(); Object.values(look ?? {}).forEach((c) => c.stocks.forEach((s) => { if (s.symbol) co.set(s.symbol, cname(s.name)); }));
  const place = new Map<string, [string, string]>();
  for (const [k, c] of Object.entries(look ?? {})) { const [a, z] = k.split("|"); c.stocks.forEach((s) => { place.set(s.symbol ?? s.name, [a, z === "Unsized" ? "" : z]); }); }
  const funds = x.funds.map((f): MixRow => {
    const per = x.perFund?.[String(f.code)], mix = mixOf(f.assetSplit), inShares = Object.values(per?.size ?? {}).reduce((a, b) => a + b, 0), rest = Math.max(0, 1 - inShares);
    return { n: nameOf(f.code), w: nr(f.weight, 1) ?? 0, mac: ownMacro(per?.macro), mix, sz: per && inShares > 0 ? sizeParts(per.size, rest > 0.004 ? [["Cash", rest]] : []) : mix ? "No shares inside" : null };
  });
  const t = x.readings.together;
  return {
    eq: x.basis === "equal", read: nr(x.knownShares * 100, 1) ?? 0, n: m.companies, asOf: x.funds.map((f) => f.holdingsAsOf ?? "").sort().at(-1) || null,
    gone: x.funds.filter((f) => missing.has(f.code)).map((f) => ({ n: nameOf(f.code), w: nr(f.weight, 1), c: f.code })), unmatched: x.coverage.noIsin ?? x.readings.overlap.noIsin ?? [],
    macro: m.rows, funds, all: { sh, ot, no }, size: sizeParts(x.size), boxes: boxesOf(x, nameOf, m.companies, missing.size), names: x.together.codes.map(nameOf), codes: x.together.codes, C: x.together.C.map((r) => r.map((v) => nr(v))), weeks: x.together.weeks,
    top: x.topStocks.map((s) => { const p = place.get(s.symbol ?? s.name); return { n: cname(s.name), s: s.symbol ?? "", m: p?.[0] ?? s.industry ?? "", z: p?.[1] ?? "", w: nr(s.w * 100) ?? 0, p: whole(s.prism?.score), by: s.funds.map(nameOf) }; }),
    ov: [...x.overlap].filter((o) => o.pct > 0).sort((a, b) => b.pct - a.pct), like: t.range ? { n: nr(t.independent, 1) ?? 0, of: t.of } : null, trend: trendCells(x.trend?.all, (s) => co.get(s) ?? s),
  };
}

export function fundRisk(r: MfRisk | undefined): FundRisk | null {
  if (!r?.bench) return null;
  const o = r.own?.list;
  return { bk: indexName(r.bench.name) || "Nifty 500", sw: nr(r.list.swing, 1), wf: nr(r.list.worstFall, 1), yrs: whole(yearsOf(r.bench.from, r.bench.to)), bsw: nr(r.bench.swing, 1), bwf: nr(r.bench.worstFall, 1), w10: nr(o?.worst10.list, 1), bw10: nr(o?.worst10.nifty500, 1),
    beta: nr(o?.betaOwn), b500: nr(o?.beta500), to: r.own?.to ?? r.bench.to ?? null };
}

export type MfInput = { first?: Answer<MfFirst>; rest?: Answer<MfRest>; list: MfList | null; err?: { first?: string | null; rest?: string | null } };
export function mfData(x: MfInput): Partial<PageData> {
  const p = x.first?.parts.portfolio, r = x.rest?.parts, look = r?.spread?.lookThrough?.macro as Look | undefined, inside = insideFunds(r?.spread), risk = fundRisk(r?.risk), top = new Map((r?.spread?.topStocks ?? []).map((s) => [s.symbol, s.funds]));
  const label = new Map((r?.spread?.funds ?? []).map((f) => [f.code, shortFund(f.name)])), st = (n: string) => stateOf(x.rest, n, x.err?.rest), sum = p?.summary, prism = !(r?.spread && r.spread.trendLocked);
  const locked: State = { s: "lock", title: "This part comes with Gold", why: "The trends inside your funds use FinLit Prism, on Gold." };
  return {
    mfi: inside, mfr: risk, mfs: whole(sum?.score.value), mfy: sum && (sum.xirrDays ?? 0) >= 365 && sum.xirr != null ? { v: nr(sum.xirr, 1) } : sum ? { v: null, why: sum.xirrWhy ?? undefined } : null,
    prism, prismWhy: prism ? "" : "FinLit Prism scores come with Gold.", navDate: sum?.navTo ?? null, to: risk?.to ?? null, wcDays: r?.changes?.days || 90, inw: insideFilings(r?.changes, look, "funds", (s) => (top.get(s) ?? []).map((c) => label.get(c) ?? "").filter(Boolean)),
    news: r?.whatsNew ? { items: r.whatsNew.items } : null, tell: r?.whatsNew?.tell ?? null, note: "",
    st: { all: stateOf(x.first, "portfolio", x.err?.first), facts: stateOf(x.first, "portfolio", x.err?.first), spread: st("spread"), inside: st("spread"), risk: st("risk"), changes: st("changes"), score: p?.scoreLocked ? { s: "lock", why: "Fund scores come with a higher plan." } : stateOf(x.first, "portfolio", x.err?.first),
      mfTrend: r?.spread?.trendLocked ? locked : st("spread") },
    asOf: asOfLine([sum?.navTo && `NAVs of ${dayMonth(sum.navTo)}`, inside?.asOf && `Fund files of ${dayMonth(inside.asOf)}`, risk?.to && `Risk figures to ${dayMonth(risk.to)}`]),
  } as Partial<PageData>;
}
