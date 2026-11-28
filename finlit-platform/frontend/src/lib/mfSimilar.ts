// Task #473: "Other plans and similar funds" on a fund's page (the five rows) and its full list (/funds/<code>/similar).
// Two kinds of rows, always labelled: the other plans and options of the same fund (Same AMC), and funds of other fund houses that are genuinely
// comparable (Different AMC). Nothing new on the server: both come from the existing scheme list, /api/mf (backend/finlit/mf.py list_funds), with
// the filters it already has (categories, amc, plan, option, status, family=1 for one row per fund, q, tags, extra=true for the name tags).
//
// What "comparable" means here, said the same way in the (i) on the page (basisText):
//   * the same sub-category the site's own lists use (mfCategories.classify: AMFI's two generations of names, e.g. "Equity Scheme - Flexi Cap Fund" and
//     "Equity Schemes - Flexi Cap Fund", are one sub-category);
//   * where one AMFI category mixes very different funds (Sectoral / Thematic, index funds, ETFs, fund of funds, the "Other" groups), the fund must
//     also follow the same index or theme, read from its registered name (nameKey) or the site's name tags (mf_tags, migration 081);
//   * the same plan (Direct with Direct, Regular with Regular; an ETF has one plan) and the same option type (Growth with Growth, IDCW with IDCW);
//   * still publishing a NAV.
// The order is the closest fund size first (AMFI's figure, all plans of a fund together), a neutral measure of "a fund like this one", never a ranking
// of quality, return or cost. No "best", no "recommended": the rows describe; they never advise.
import { useQuery } from "@tanstack/react-query";
import type { ApiError } from "./api";
import { mfGet, useFundFilters, type FilterCategory, type FundDetail, type FundList, type FundRow } from "./mf";
import { classify, cnorm } from "./mfCategories";

/** A list row with the screener's name tags (extra=true). */
export type SimRow = FundRow & { x?: { tags?: string[] | null } | null };
export type Relation = "same" | "different";
/** One row of the section or the list. `kind` "plan": a plan or option of this same fund; "similar": another fund. `dist`: how far its size is from this
 *  fund's (|ln(size / this size)|), null when either size is not on file. */
export type SimItem = {
  code: number; name: string; amc: string; plan: string; option: string; optionClass: string; category: string; nav: number | null; navDate: string | null;
  active: boolean; aum: number | null; aumAsOf: string | null; r1y: number | null; r3y: number | null; noReturns: FundRow["noReturns"] | null;
  rel: Relation; kind: "self" | "plan" | "similar"; dist: number | null;
};
/** How the funds of other houses were chosen, for the (i) and for an empty list's reason. */
export type Basis = {
  subKey: string; subLabel: string; rule: "category" | "name"; key: string; tags: string[]; plan: string; planText: string; optionClass: string;
  size: number | null; anyPlan: boolean;
};

export const TOP_N = 5;
export const MAX_SAME = 3;
/** Sub-categories whose AMFI category mixes funds that follow different indices, sectors or themes: there a fund of another house must also name the
 *  same index or theme. Elsewhere (Flexi Cap, Liquid, Aggressive Hybrid ...) the sub-category itself is the like-for-like group. */
export const NAME_RULE_SUBS = new Set(["sectoral-thematic", "index-funds", "index-debt", "etf", "etf-debt", "fof-domestic", "fof-overseas", "other",
  "equity-other", "debt-other", "hybrid-other", "solution-other"]);
/** ETFs have one plan (AMFI files some as Direct, some with no plan), so the plan is not matched for them. */
export const ONE_PLAN_SUBS = new Set(["etf", "etf-debt", "gold-etf", "silver-etf"]);
/** Words that say nothing about what a fund holds: wrappers, plan and option words, "and", "India" (a brand word: "Invesco India", "Franklin India"). */
const NOISE = new Set(["fund", "funds", "scheme", "plan", "the", "and", "of", "a", "an", "etf", "etfs", "index", "bees", "fof", "direct", "regular", "growth", "idcw",
  "option", "options", "mf", "india", "open", "ended", "exchange", "traded", "tri", "series"]);
const BRAND_DROP = /\b(mutual fund|asset management( company)?( ltd| limited)?|amc|ltd|limited)\b/g;

/** What a fund follows, from its registered name: the name without the fund house's own words and wrapper words, as sorted words.
 *  "SBI Nifty 50 ETF" and "Nippon India ETF Nifty 50 BeES" both read "50 nifty"; "UTI - Banking and Financial Services Fund" and
 *  "SBI BANKING & FINANCIAL SERVICES FUND" both read "banking financial services". "Nifty 50 Equal Weight" stays different from "Nifty 50". */
export function nameKey(name: string, amc: string): string {
  const brand = cnorm(cnorm(amc).replace(BRAND_DROP, " ")).split(" ").filter(Boolean);
  const joined = brand.join("");
  const words = cnorm(name).replace(/([a-z])(\d)/g, "$1 $2").replace(/(\d)([a-z])/g, "$1 $2").split(" ").filter(Boolean);
  const kept = words.filter((w) => !NOISE.has(w) && !brand.includes(w) && w !== joined);
  return [...new Set(kept)].sort().join(" ");
}
/** The name tags of a row as one comparable text ("" when it has none). */
const tagText = (r: SimRow) => [...new Set(r.x?.tags || [])].sort().join(",");

/** The AMFI category names of one sub-category, from the filters list (the fund's own category always among them). */
export function subNames(cats: FilterCategory[] | undefined, category: string): string[] {
  const key = classify(category).key;
  const out = new Set((cats || []).filter((c) => classify(c.name).key === key).map((c) => c.name));
  out.add(category);
  return [...out].sort();
}

export const sizeDistance = (a: number | null | undefined, b: number | null | undefined): number | null =>
  a != null && b != null && a > 0 && b > 0 ? Math.abs(Math.log(a / b)) : null;

/** The order of this fund's own other plans and options: the other plan with the same option (Direct <-> Regular) first, then the same plan's other
 *  option, then the other plan's other option, then further variants (payout / reinvestment); stopped ones last. */
export function familyRank(d: Pick<FundDetail, "plan" | "optionClass">, f: { plan: string; optionClass: string; active: boolean; code: number }): number[] {
  const samePlan = f.plan === d.plan, sameOpt = f.optionClass === d.optionClass;
  const step = !samePlan && sameOpt ? 0 : samePlan && !sameOpt ? 1 : !samePlan && !sameOpt ? 2 : 3;
  return [f.active ? 0 : 1, step, f.optionClass === "Growth" ? 0 : 1, f.code];
}
const cmp = (a: number[], b: number[]) => { for (let i = 0; i < Math.max(a.length, b.length); i++) { const d = (a[i] ?? 0) - (b[i] ?? 0); if (d) return d; } return 0; };
/** Closest size first; a fund without a size after those with one; then A to Z. With no size for this fund, the largest first (said in the (i)).
 *  `tie`: the order of the plans and options of one fund (on the full list, the plan and option like this fund's first). */
export function bySize(size: number | null, tie: (a: SimItem, b: SimItem) => number = () => 0) {
  return (a: SimItem, b: SimItem) => {
    const rest = a.name.localeCompare(b.name) || tie(a, b) || a.code - b.code;
    if (size == null) return (b.aum ?? -1) - (a.aum ?? -1) || rest;
    if (a.dist == null || b.dist == null) return a.dist == null && b.dist == null ? rest : a.dist == null ? 1 : -1;
    return a.dist - b.dist || rest;
  };
}

/** The five rows: up to three of this fund's own plans and options (Same AMC), the rest funds of other houses (Different AMC); when one side has
 *  fewer, the other fills the five. Same AMC rows first, as on the team's picture. */
export function pickTop(same: SimItem[], diff: SimItem[], n = TOP_N, maxSame = MAX_SAME): SimItem[] {
  let s = Math.min(maxSame, same.length);
  const k = Math.min(n - s, diff.length);
  s = Math.min(same.length, n - k);
  return [...same.slice(0, s), ...diff.slice(0, k)];
}

export function makeBasis(d: FundDetail, ownSize: number | null, tags: string[]): Basis {
  const c = classify(d.category);
  const rule = NAME_RULE_SUBS.has(c.key) ? "name" : "category";
  const anyPlan = ONE_PLAN_SUBS.has(c.key) || d.plan === "Unspecified";
  return { subKey: c.key, subLabel: c.label, rule, key: rule === "name" ? nameKey(d.name, d.amc) : "", tags: rule === "name" && c.key === "sectoral-thematic" ? tags : [],
    plan: d.plan, planText: anyPlan ? "" : d.plan, optionClass: d.optionClass, size: ownSize, anyPlan };
}

/** Does a fund of the same sub-category follow the same thing as this one (the name rule only; the category rule passes every fund)? */
export function sameTarget(b: Basis, r: SimRow): boolean {
  if (b.rule === "category") return true;
  if (b.key && nameKey(r.name, r.amc) === b.key) return true;
  return b.tags.length > 0 && tagText(r) === [...new Set(b.tags)].sort().join(",");
}

/** "ETFs (Other)" reads "ETFs, Other" inside the sentence's own brackets. */
const catLabel = (l: string) => l.replace(/\s*\(([^)]*)\)/, ", $1");
const optionWord = (o: string) => (o === "IDCW" ? "IDCW" : o === "Growth" ? "Growth" : "the same option type");
/** The (i) beside the heading: how the rows are chosen, in plain words. */
export function basisText(b: Basis): string {
  const what = b.rule === "name"
    ? `in the same category (${catLabel(b.subLabel)}) that follow the same index or theme, read from the fund's registered name${b.tags.length ? " or its sector tags" : ""}`
    : `in the same category (${catLabel(b.subLabel)})`;
  const plan = b.planText ? `, the same plan (${b.planText})` : "";
  const order = b.size != null ? "The closest in fund size to this fund come first (AMFI's figure, all plans of a fund together)." : "This fund's size is not on file, so the largest funds come first.";
  return `Same AMC: the other plans and options of this fund (they hold the same investments; costs differ). Different AMC: funds from other fund houses ${what}${plan} and ${optionWord(b.optionClass)} option, still publishing a NAV. ${order} A list to look at, not a ranking or a recommendation.`;
}
/** Why no fund of another house is shown. */
export function noPeersText(b: Basis): string {
  if (b.rule === "name" && !b.key && !b.tags.length) return "No funds from other fund houses are shown: the fund's name does not say which index or theme it follows, so we cannot tell which funds are like it.";
  if (b.rule === "name") return `No fund from another fund house in ${b.subLabel} follows the same index or theme with this plan and option.`;
  return `No fund from another fund house in ${b.subLabel} has this plan and option and is still publishing a NAV.`;
}

// ------------------------------------------------------------------------------------------------ data

const PAGE = 100;
/** Every page of a list address, up to `maxPages`. `total` is what the server counted, so a cut list can say so. */
export async function fetchAll(params: URLSearchParams, maxPages: number): Promise<{ items: SimRow[]; total: number }> {
  const items: SimRow[] = [];
  let total = 0;
  for (let page = 1; page <= maxPages; page++) {
    const p = new URLSearchParams(params);
    p.set("page", String(page)); p.set("size", String(PAGE));
    const res = await mfGet<FundList>(`/api/mf?${p}`);
    total = res.total;
    items.push(...(res.items as SimRow[]));
    if (page >= res.pages || !res.items.length) break;
  }
  return { items, total };
}
const catParams = (names: string[]) => { const p = new URLSearchParams(); for (const n of names) p.append("categories", n); return p; };

/** The same house's rows of this sub-category, every plan and option, still publishing or not: this fund's own plans with their sizes and returns,
 *  and its name tags. */
export function ownParams(d: FundDetail, names: string[]): URLSearchParams {
  const p = catParams(names);
  p.set("amc", d.amc); p.set("option", "All"); p.set("status", "both"); p.set("extra", "true"); p.set("sort", "name"); p.set("dir", "asc");
  return p;
}
/** Funds of every house in the sub-category, still publishing. "top": one row per fund in this plan and option type (family=1); "all": every plan and
 *  option. Narrowed by the name rule's words (q) or tags when the category mixes indices or themes; null when that rule has nothing to go on. */
export function peerParams(b: Basis, names: string[], mode: "top" | "all"): URLSearchParams | null {
  const p = catParams(names);
  if (b.rule === "name") {
    if (b.tags.length) p.set("tags", [...new Set(b.tags)].sort().join(","));
    else if (b.key) p.set("q", b.key.slice(0, 80));
    else return null;
  }
  p.set("status", "active"); p.set("extra", "true"); p.set("sort", "aum"); p.set("dir", "desc");
  if (mode === "top") { if (!b.anyPlan) p.set("plan", b.plan); p.set("option", b.optionClass === "Other" ? "Other" : b.optionClass); p.set("family", "1"); }
  else p.set("option", "All");
  return p;
}

const item = (r: SimRow, rel: Relation, kind: SimItem["kind"], size: number | null): SimItem => ({
  code: r.code, name: r.name, amc: r.amc, plan: r.plan, option: r.option, optionClass: r.optionClass, category: r.category, nav: r.nav, navDate: r.navDate, active: r.active,
  aum: r.aum ?? null, aumAsOf: r.aumAsOf ?? null, r1y: r.r1y ?? null, r3y: r.r3y ?? null, noReturns: r.noReturns ?? null, rel, kind, dist: sizeDistance(r.aum, size),
});

export type Similar = { same: SimItem[]; diff: SimItem[]; basis: Basis; truncated: boolean };
/** Put the two answers together (pure, tested): this fund's plans first, then the same house's like funds, then the other houses' funds by size. */
export function assemble(d: FundDetail, own: SimRow[], peers: SimRow[] | null, mode: "top" | "all", truncated = false): Similar {
  const famCodes = new Set([d.code, ...d.family.map((f) => f.code)]);
  const mine = own.find((r) => r.code === d.code) || own.find((r) => famCodes.has(r.code) && r.aum != null);
  const size = mine?.aum ?? null;
  const basis = makeBasis(d, size, mine?.x?.tags || []);
  const byCode = new Map(own.map((r) => [r.code, r]));
  // this fund's plans: the page's own list (it is always there), with the list's size and returns where the list has the row
  const fam: SimItem[] = d.family.map((f) => {
    const r = byCode.get(f.code);
    const base = { ...f, amc: d.amc, category: d.category, aum: r?.aum ?? size, aumAsOf: r?.aumAsOf ?? null, r1y: r?.r1y ?? null, r3y: r?.r3y ?? null, noReturns: r?.noReturns ?? null };
    return { ...base, rel: "same" as const, kind: "plan" as const, dist: sizeDistance(base.aum, size) };
  }).sort((a, b) => cmp(familyRank(d, a), familyRank(d, b)));
  const like = (r: SimRow) => r.active && !famCodes.has(r.code) && sameTarget(basis, r)
    && (mode === "all" || ((basis.anyPlan || r.plan === basis.plan) && r.optionClass === basis.optionClass));
  // the same house's other funds that are like this one (rare: two banking funds of one house), one row per fund on the page
  let sameLike = own.filter(like).map((r) => item(r, "same", "similar", size));
  if (mode === "top") { const seen = new Set<string>(); sameLike = sameLike.filter((r) => { const k = cnorm(r.name); if (seen.has(k)) return false; seen.add(k); return true; }); }
  const tie = (a: SimItem, b: SimItem) => cmp(familyRank(d, a).map((v, i) => (i === 1 ? (v === 3 ? 0 : v + 1) : v)), familyRank(d, b).map((v, i) => (i === 1 ? (v === 3 ? 0 : v + 1) : v)));   // this fund's plan and option first
  sameLike.sort(bySize(size, tie));
  const diff = (peers || []).filter((r) => r.amc !== d.amc && like(r)).map((r) => item(r, "different", "similar", size)).sort(bySize(size, tie));
  // the full list starts with this fund itself, so every plan and option of it is there
  const self: SimItem[] = mode === "all" ? [{ code: d.code, name: d.name, amc: d.amc, plan: d.plan, option: d.option, optionClass: d.optionClass, category: d.category, nav: d.nav, navDate: d.navDate,
    active: d.active, aum: size, aumAsOf: mine?.code === d.code ? mine.aumAsOf ?? null : null, r1y: byCode.get(d.code)?.r1y ?? null, r3y: byCode.get(d.code)?.r3y ?? null,
    noReturns: byCode.get(d.code)?.noReturns ?? null, rel: "same", kind: "self", dist: size == null ? null : 0 }] : [];
  return { same: [...self, ...fam, ...sameLike], diff, basis, truncated };
}

/** The data behind the section ("top") and the full list ("all"). */
export function useSimilar(d: FundDetail | undefined, mode: "top" | "all") {
  const filters = useFundFilters();
  const names = d && (filters.data || filters.isError) ? subNames(filters.data?.categories, d.category) : null;
  const ready = !!d && !!names;
  const ownKey = ready ? ownParams(d!, names!).toString() : "";
  const own = useQuery<{ items: SimRow[]; total: number }, ApiError>({ queryKey: ["mf", "similar-own", ownKey], queryFn: () => fetchAll(new URLSearchParams(ownKey), 5),
    enabled: ready, staleTime: 300_000, retry: 1 });
  const basis = d && own.data ? assemble(d, own.data.items, [], mode).basis : null;
  const pp = basis && names ? peerParams(basis, names, mode) : null;
  const peerKey = pp ? pp.toString() : "";
  const peers = useQuery<{ items: SimRow[]; total: number }, ApiError>({ queryKey: ["mf", "similar-peers", mode, peerKey], queryFn: () => fetchAll(new URLSearchParams(peerKey), mode === "top" ? 3 : 10),
    enabled: !!pp, staleTime: 300_000, retry: 1 });
  const peerRows = pp ? peers.data?.items ?? null : [];
  const data = d && own.data && peerRows ? assemble(d, own.data.items, peerRows, mode, !!peers.data && peers.data.items.length < peers.data.total) : null;
  // when the house's own rows fail, the page still has this fund's plans (from its own answer) and says the other houses could not be loaded
  const failed = own.isError || (!!pp && peers.isError);
  const fallback = d && failed ? assemble(d, own.data?.items || [], [], mode) : null;
  return {
    data: data || fallback, loading: !!d && !data && !failed, failed,
    retry: () => { if (own.isError) void own.refetch(); if (peers.isError) void peers.refetch(); },
  };
}
