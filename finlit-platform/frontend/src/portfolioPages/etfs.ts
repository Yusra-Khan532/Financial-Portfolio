// Task #929: the ETF page's figures from GET /api/me/portfolio-pages/etf (first, rest). Pure.
import type { Book } from "../lib/etfBook";
import type { EtfPortfolio, EtfRisk, EtfRow, Inside } from "../lib/etfPortfolio";
import { type Changes } from "../lib/whatChanged";
import { cname } from "../lib/screener659p7";
import type { EtfList } from "./lists";
import { biggest, indexName, insideFilings, macroRows, ownMacro, parts, sizeParts, yearsOf, type Look } from "./inside";
import { newsOf, asOfLine, dayOf, nr, onDay, stateOf, whole, type Answer } from "./shared";
import type { Has, EtfInside, FundRisk, MixRow, NewsItem, Num, PageData } from "./types";

export type EtfBook = Book;
export type EtfFirst = { kinds?: Has; portfolio: EtfPortfolio; book: Book };
export type EtfRest = { inside: Inside; risk: EtfRisk; changes: Changes & { part?: Record<string, number> }; whatsNew: { items: NewsItem[]; tell: string | null } };
type RiskRow = EtfRisk["etfs"][number];

const TYPE: Record<string, string> = { indian: "Indian shares", abroad: "Shares abroad", gold: "Gold", silver: "Silver", debt: "Debt", liquid: "Liquid" };
const etfName = (e: Pick<EtfRow, "name" | "symbol">) => cname(e.name) || e.symbol;
const word = (dn: Num, up: Num) => (dn == null || up == null ? "" : dn < 100 && up < 100 ? "Moves less both ways" : dn >= 100 && up >= 100 ? "Moves more both ways" : up >= 100 ? "Rises more, falls less" : "Rises less, falls more");

/** One ETF as a row of the page, without what the member holds of it. An ETF of shares abroad has no value to compare its price with. */
export function etfRow(e: EtfRow, r: RiskRow | undefined) {
  const type = TYPE[e.type?.key ?? r?.type?.key ?? "indian"], ex = whole(r?.explained), dn = whole(r?.downPer100), up = whole(r?.upPer100), own = ex != null && ex < 15;
  return {
    s: e.symbol, id: e.symbol, n: etfName(e), isin: e.isin ?? "", house: String(e.fundHouse ?? "").replace(/\s+Mutual Fund$/i, ""), tr: indexName(e.tracks?.label) || type, type,
    p: nr(e.price), d: nr(e.changePct), y1: nr(e.ret1y), y3: nr(e.ret3y), y5: nr(e.ret5y), ter: nr(e.ter?.value), td: nr(e.tracking?.value), pv: type === "Shares abroad" ? null : nr(e.premium), tv: e.avgTurnover == null ? null : nr(e.avgTurnover / 1e7, 1),
    be: nr(r?.betaPast), ex, dw: own ? null : dn, uw: own ? null : up, ov: own ? "Moves on its own market" : word(dn, up), rs: nr(r?.riskShare, 1), sw: nr(r?.swing, 1), wf: nr(r?.worstFall, 1),
    f10: own || r?.betaPast == null ? null : nr(-10 * r.betaPast, 1), w1: nr(r?.oneYear, 1), gone: !!e.gone, gw: e.gone ? e.why ?? "This ETF is no longer listed." : "",
  };
}
export function etfRows(p: EtfPortfolio | undefined, list: EtfList | null, risk: EtfRisk | undefined) {
  const by = new Map((p?.items ?? []).map((e) => [e.symbol, e])), rk = new Map((risk?.etfs ?? []).map((e) => [e.symbol, e]));
  const keys = [...new Set([...(p?.items ?? []).map((e) => e.symbol), ...(list?.held.keys() ?? [])])].filter((s) => !list || list.held.has(s));
  return keys.map((s) => ({ ...etfRow(by.get(s) ?? ({ symbol: s, name: null, gone: false, tracks: { key: null, label: null, basis: null }, twice: false, qty: null } as EtfRow), rk.get(s)), ...(list?.held.get(s) ?? { q: null, b: null, dt: "", ac: "main" }) }));
}

const LOW = "Overnight lending and debt";
export function insideEtfs(x: Inside | undefined, nameOf: (s: string) => string, weightOf: (s: string) => number, fullOf = nameOf): EtfInside | null {
  if (!x || !x.files) return null;
  const look = x.lookThrough?.macro as Look | undefined, m = macroRows(look), filed = new Map(x.files.map((f) => [f.symbol, !!f.asOf])), kind = new Map((x.etfs ?? []).map((e) => [e.symbol, e.type.key]));
  const holdsShares = (s: string) => kind.get(s) === "indian" || kind.get(s) === "abroad", missing = x.files.filter((f) => !f.asOf && holdsShares(f.symbol)).map((f) => f.symbol);
  const noFile = (k: string) => missing.filter((s) => kind.get(s) === k && x.mixFromType.includes(s)).reduce((a, s) => a + weightOf(s), 0);
  const gi = noFile("indian"), ga = noFile("abroad"), raw: [string, number][] = [["Indian shares", x.mix.indian - gi], ["Shares abroad", x.mix.abroad - ga], ["Gold", x.mix.gold], ["Silver", x.mix.silver], [LOW, x.mix.debt], ["Indian shares, file not loaded", gi], ["Shares abroad, file not loaded", ga]];
  const pct = parts(raw.map((r) => Math.max(0, r[1])), 100, 1), place = new Map<string, [string, string]>();
  for (const [k, c] of Object.entries(look ?? {})) { const [a, z] = k.split("|"); c.stocks.forEach((s) => { place.set(s.symbol ?? s.name, [a, z === "Unsized" ? "" : z]); }); }
  const row = (e: NonNullable<Inside["etfs"]>[number]): MixRow => {
    const k = e.type.key, t = TYPE[k], sp = e.split, eq = (sp?.equity ?? 0) + (sp?.other ?? 0), low = (sp?.debt ?? 0) + (sp?.cash ?? 0), per = x.perEtf?.[e.symbol], mac = ownMacro(per?.macro), shares = Object.values(per?.size ?? {}).reduce((a, b) => a + b, 0), rest = Math.max(0, 1 - shares);
    const main = k === "debt" || k === "liquid" ? LOW : t, loaded = !!filed.get(e.symbol) || !holdsShares(e.symbol), metal = k === "gold" || k === "silver", p = main !== LOW && eq + low > 0 && !(metal && low > eq) ? parts([eq, low], 100, 0) : [100, 0]; // a metal ETF whose file shows mostly cash was misread: it counts wholly as its metal, as on the server (calc.asset_mix)
    const mix = loaded ? ([[main, p[0]], [LOW, p[1]]] as [string, number][]).filter((r, i) => r[1] > 0 && (i === 0 || main !== LOW)) : null;
    return { n: nameOf(e.symbol), w: nr(weightOf(e.symbol), 1) ?? 0, ty: t, mac, mix, sz: !loaded ? null : k === "abroad" ? "Listed abroad" : per && shares > 0 ? sizeParts(per.size, rest > 0.004 ? [["Cash", rest]] : []) : k === "indian" ? "Not read yet" : "No companies", big: biggest(mac) };
  };
  const rows = (x.etfs ?? []).map(row).sort((a, b) => b.w - a.w);
  return {
    eq: x.basis === "equal", asOf: x.asOf, gone: missing.map((s) => ({ n: fullOf(s), w: nr(weightOf(s), 1) })), macro: m.rows, cos: m.companies, files: [x.files.filter((f) => f.asOf).length, x.files.length], rows,
    top: x.top.filter((t) => !t.abroad).map((t) => { const p = place.get(t.symbol ?? t.name); return { n: cname(t.name), s: t.symbol ?? "", m: p?.[0] ?? t.industry ?? "", z: t.size ?? p?.[1] ?? "", w: nr(t.w) ?? 0, p: whole(t.score?.score), by: t.etfs.map(nameOf) }; }),
    abroad: Object.entries(x.abroadTop ?? {}).map(([s, L]) => [s, nameOf(s), L.map((h): [string, number] => [cname(h.name), h.pct])]), mix: raw.map((r, i): [string, number] => [r[0], pct[i]]).filter((r) => r[1] > 0),
    ov: [...x.overlap.pairs].filter((o) => o.pct > 0).sort((a, b) => b.pct - a.pct).map((o) => ({ a: nameOf(o.a), b: nameOf(o.b), pct: o.pct, n: o.n })),
  };
}
export function etfRisk(r: EtfRisk | undefined): FundRisk | null {
  if (!r?.bench) return null;
  const o = r.own?.list;
  return { bk: indexName(r.bench.name) || "Nifty 500", sw: nr(r.list.swing, 1), wf: nr(r.list.worstFall, 1), yrs: whole(r.bench.years ?? yearsOf(r.bench.from, r.bench.to)), bsw: nr(r.bench.swing, 1), bwf: nr(r.bench.worstFall, 1), w10: nr(o?.worst10.list, 1), bw10: nr(o?.worst10.nifty500, 1),
    beta: nr(o?.betaOwn), b500: nr(o?.betaOwn ?? o?.beta500), ind: nr(o?.betaIndian), to: r.own?.to ?? r.bench.to ?? null };
}
/** How each ETF moves with each other one: 1 with itself, null while the two share too few weeks. */
export function linkGrid(r: EtfRisk | undefined, nameOf: (s: string) => string): PageData["eto"] {
  if (!r?.together) return null;
  const syms = r.together.symbols, at = new Map(syms.map((s, i) => [s, i])), C: Num[][] = syms.map((_, i) => syms.map((__, j) => (i === j ? 1 : null)));
  for (const p of r.together.pairs) { const i = at.get(p.a), j = at.get(p.b); if (i != null && j != null) C[i][j] = C[j][i] = nr(p.r); }
  return { names: syms.map(nameOf), C, out: r.together.leftOut.map(nameOf) };
}

/** An ETF by what it follows ("Nifty Midcap 150"); by its own name when another ETF of the list follows the same. */
export function shortNames(items: EtfRow[], fullOf: (s: string) => string): (s: string) => string {
  const tr = new Map(items.map((e) => [e.symbol, e.gone ? "" : indexName(e.tracks?.label)])), n = new Map<string, number>();
  tr.forEach((t) => n.set(t, (n.get(t) ?? 0) + 1));
  return (s) => { const t = tr.get(s); return t && n.get(t) === 1 ? t : fullOf(s); };
}
export type EtfInput = { first?: Answer<EtfFirst>; rest?: Answer<EtfRest>; list: EtfList | null; err?: { first?: string | null; rest?: string | null } };
export function etfData(x: EtfInput): Partial<PageData> {
  const p = x.first?.parts.portfolio, r = x.rest?.parts, names = new Map((p?.items ?? []).map((e) => [e.symbol, etfName(e).replace(/ ETF$/, "")])), fullOf = (s: string) => names.get(s) ?? s, nameOf = shortNames(p?.items ?? [], fullOf);
  const n = p?.items.length || 1, w = new Map((r?.risk?.etfs ?? []).map((e) => [e.symbol, e.weight])), own = new Map((p?.items ?? []).map((e) => [e.symbol, e.weight ?? null])), weightOf = (s: string) => own.get(s) ?? w.get(s) ?? 100 / n;
  const look = r?.inside?.lookThrough?.macro as Look | undefined, holders = new Map<string, string[]>(); Object.values(look ?? {}).forEach((c) => c.stocks.forEach((s) => { if (s.symbol) holders.set(s.symbol, (s.etfs ?? []).map(nameOf)); }));
  const st = (k: string) => stateOf(x.rest, k, x.err?.rest), inside = insideEtfs(r?.inside, nameOf, weightOf, fullOf), risk = etfRisk(r?.risk), prism = r?.inside?.scoreModel !== "none", day = p?.asOf ?? null;
  return {
    eti: inside, etr: risk, eto: linkGrid(r?.risk, nameOf), prism, prismWhy: prism ? "" : "FinLit Prism scores come with Gold.", priceDate: day && dayOf(day), to: risk?.to ?? null, wcDays: r?.changes?.days || 90,
    inw: insideFilings(r?.changes, look, "ETFs", (s) => holders.get(s) ?? []), news: newsOf(r?.whatsNew), tell: r?.whatsNew?.tell ?? null,
    st: { all: stateOf(x.first, "portfolio", x.err?.first), facts: stateOf(x.first, "portfolio", x.err?.first), inside: st("inside"), spread: st("inside"), risk: st("risk"), changes: st("changes") },
    asOf: asOfLine([day && `Prices: close of ${onDay(day)}`, inside?.asOf && `ETF files of ${onDay(inside.asOf)}`, risk?.to && `Risk figures to ${onDay(risk.to)}`]),
  };
}
