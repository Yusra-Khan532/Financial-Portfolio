// Task #183 part 2 (MF portfolio, pack 02 "Changes of 15 Nov (afternoon)"): the top of the page (the dark "Your MF list" box and one tile per tab, the whole
// tile opens its tab), each tab's Key figures (three cards) and the sections in the pack's order. Every figure is the server's (/api/me/mf-portfolio,
// /diversification, /risk); this file only counts and words them. Words describe; never advice.
import type { KeyCard } from "./equityTop";
import { typeOf, type Holding, type MfSpread } from "./mfPortfolio";
import { mixName, shortFund, type MfRisk } from "./mfPack";
import { dateFormat } from "./format";
import { afterDot, capFirst } from "./dots";


/** 27 Dec 2026 (the coordinator): "together" is known only with a pair of funds compared; "Not known" is never shown as a default word or figure. */
const known = <T extends { of: number; word: string }>(t?: T | null): t is T => !!t && t.of > 0 && t.word !== "Not known";

export type MfTab = "funds" | "mix" | "risk";
export type MfTile = { id: MfTab; k: string; v: string; sub: string; link: string; tone: "good" | "info" | "watch"; help: string; how: string };

const NUM = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
const num = (n: number) => (n < NUM.length ? NUM[n] : String(n));
const pct = (x: number) => `${Math.round(x)}%`;
const b2 = (x: number | null | undefined) => (x == null ? "–" : x.toFixed(2));
const ORDER = ["strong", "healthy", "average", "weak", "poor"];
const PARTS: [keyof NonNullable<Holding["score"]["parts"]>, string][] = [["performance", "Performance"], ["risk", "Risk"], ["cost", "Cost"], ["quality", "Quality"]];

/** The type the list box counts: "2 thematic · 1 small cap · 1 multi asset · 1 liquid". */
export const fundKind = (h: Holding) => {
  const c = (h.categoryLabel || "Other").toLowerCase();
  return /sectoral|thematic/.test(c) ? "thematic" : /multi asset/.test(c) ? "multi asset" : c;
};
export const isLiquid = (h: Holding) => /liquid|overnight|money market/i.test(h.categoryLabel || "");

/** Task #493 (C3): the funds the list's readings count. A fund with no units (only followed, or every line removed) is left out as soon as one fund has
 *  units; only when no fund has units does every fund count. `left` is how many are left out, for the words. */
export function countedFunds(hs: Holding[]): { hs: Holding[]; left: number } {
  const held = hs.filter((h) => (h.units ?? 0) > 0);
  return held.length ? { hs: held, left: hs.length - held.length } : { hs, left: 0 };
}
const leftWords = (left: number) => (left ? `${left === 1 ? "1 fund" : `${left} funds`} with no units ${left === 1 ? "is" : "are"} left out.` : "");

export function listBox(hs: Holding[], sp: MfSpread | undefined) {
  const kinds = new Map<string, number>(); hs.forEach((h) => kinds.set(fundKind(h), (kinds.get(fundKind(h)) ?? 0) + 1));
  const grp = (k: string) => { const h = hs.find((x) => fundKind(x) === k); const t = typeOf(h?.category ?? null); return ["Equity", "Hybrid", "Debt"].indexOf(t) < 0 ? 3 : ["Equity", "Hybrid", "Debt"].indexOf(t); };
  const parts = [...kinds].sort((a, b) => b[1] - a[1] || grp(a[0]) - grp(b[0]) || a[0].localeCompare(b[0])).map(([k, n]) => `${n} ${k}`).map(afterDot).join(" · ");
  const stocks = sp?.readings.underneath.stocks;
  const c = countedFunds(hs), valued = c.hs.length > 0 && c.hs.every((h) => h.current != null && h.current > 0);
  const weights = valued ? "Each fund counts by the value of your units." : c.hs.some((h) => (h.units ?? 0) > 0) ? "Each fund with units counts the same: one has no NAV yet." : "Every fund counts the same until you add units.";
  return { n: hs.length, line: `${parts}${stocks ? `, with ${stocks} stocks inside them` : ""}.`, weights: [weights, leftWords(c.left)].filter(Boolean).join(" "), valued, left: c.left };
}

export function mfTiles(all: Holding[], sp: MfSpread | undefined, rk: MfRisk | undefined): MfTile[] {
  const { hs, left } = countedFunds(all), scored = hs.filter((h) => h.score.final != null);   // task #493 (C3)
  const avg = scored.length ? Math.round(scored.reduce((a, h) => a + (h.score.final as number), 0) / scored.length) : null;
  const words = new Map<string, number>(); scored.forEach((h) => { const w = (h.score.label || "").toLowerCase(); if (w) words.set(w, (words.get(w) ?? 0) + 1); });
  const t = sp?.readings.together, top = sp?.readings.overlap.top, own = rk?.own?.list;
  const word = !own?.betaOwn ? null : own.betaOwn < 0.9 ? "Lower" : own.betaOwn > 1.1 ? "Higher" : "In line";
  // task #389 (developer file 32, Two score averages and Words): "Average · 60 … each fund counted equally" (the plain mean; the Mutual Fund Score card weights
  // by value), "the closest pair shares 61%" (was "the most two share"), "Lower · moves 0.84×" (no β)
  return [
    { id: "funds", k: "Your funds", v: avg == null ? "Not scored yet" : `Average · ${capFirst(avg)}`, tone: "good", link: "Open Your funds",
      sub: avg == null ? "None of your funds has a Mutual Fund Score yet" : `${ORDER.filter((w) => words.get(w)).map((w) => `${words.get(w)} ${w}`).map(afterDot).join(" · ")}${hs.length - scored.length ? ` · ${capFirst(hs.length - scored.length)} not scored` : ""}${left ? ` · ${capFirst(left)} with no units left out` : ""} · Each fund counted equally`,
      help: "The plain average of your funds' Mutual Fund Scores, from 0 to 100 (each fund counted equally), and how many read Strong, Healthy, Average, Weak or Poor.", how: "Higher reads healthier. Each fund's own score and its four Score parts are in the Your funds view." },
    { id: "mix", k: "Mix & overlap", v: known(t) ? `Moves like ${t.independent.toFixed(1)} of ${t.of}` : "–", tone: "info", link: "Open Mix & overlap",
      // task #389 (file 32, Mix 10, W16, fault 11): "the most two share is 61%" → "Equity-type funds move almost as one; the closest pair shares 61%"
      sub: known(t) ? `Equity-type funds ${t.word === "Move as one" ? "move almost as one" : t.word === "Move partly together" ? "move partly together" : "move on their own"}${top ? `; the closest pair shares ${pct(top.pct)}` : ""}` : "Needs two or more equity-type funds with a year of NAVs",
      help: "How many truly separate funds your equity-type funds behave like, from their weekly NAV changes over the past year, and how much of their money the closest pair keeps in the same stocks.",
      how: "Moves like 1.3 of 4: the four rise and fall almost as one. Closer to the count of funds: they move more on their own." },
    { id: "risk", k: "Risk analytics", v: own?.betaOwn != null ? `${word} · Moves ${b2(own.betaOwn)}×` : "–", tone: "watch", link: "Open Risk analytics",
      sub: own?.betaOwn != null ? `Each fund against its own benchmark; swings ${rk?.list.swing != null ? `${rk.list.swing.toFixed(1)}% a year vs ${rk.bench.swing?.toFixed(1)}%` : "–"}` : rk?.list.why ?? "Working out the risk figures",
      help: "How much the list moves with its markets, each fund against its own category's benchmark (past year of weekly NAVs), and how much it swings in a typical year against the Nifty 500 (3 years).",
      how: "Below 1× it has moved less than its markets, above 1× more. The swing sits beside the Nifty 500's." },
  ];
}

/** Task #389 (developer file 32, Top 3): the four Score parts as the plain average of the funds that have them (the score card above weights by value). */
export function partsAverage(all: Holding[]): { k: (typeof PARTS)[number][0]; label: string; v: number | null }[] {
  const { hs } = countedFunds(all);   // task #493 (C3): funds with no units stay out once one fund has units
  return PARTS.map(([k, label]) => { const xs = hs.map((h) => h.score.parts?.[k]).filter((x): x is number => x != null);
    return { k, label, v: xs.length ? Math.round(xs.reduce((a, b) => a + b, 0) / xs.length) : null }; });
}

/** Task #389 (Top 6, Data as of): the NAV dates of the funds, newest first ("23 Nov", "20 Nov"), from each row's own NAV date. */
export function navDates(hs: Holding[]): string[] {
  const ds = [...new Set(hs.map((h) => h.navDate).filter((d): d is string => !!d))].sort().reverse();
  return ds.map((d) => dateFormat({ day: "numeric", month: "short" }).format(new Date(d + "T00:00:00")));
}

// ------------------------------------------------------------------------------------------------ Key figures, one row per tab
export function fundsCards(hs: Holding[], sp: MfSpread | undefined): KeyCard[] {
  const out: KeyCard[] = [];
  const th = sp?.readings.theme;
  if (th && th.theme && th.funds.length > 1) {
    const nm = new Map((sp?.funds ?? []).map((f) => [f.code, mixName(f)]));
    out.push({ tone: "watch", k: "One theme twice", v: `${th.theme} × ${th.funds.length}`, text: `${th.funds.map((c) => nm.get(c)).filter(Boolean).join(" and ")} follow the same theme from ${new Set((sp?.funds ?? []).filter((f) => th.funds.includes(f.code)).map((f) => f.amc)).size === 1 ? "one fund house" : "two fund houses"}.`, go: "See how they move", to: "mfp-move" });
  }
  let low: { h: Holding; part: string; v: number } | null = null;
  for (const h of hs) for (const [k, w] of PARTS) { const v = h.score.parts?.[k]; if (v != null && (!low || v < low.v)) low = { h, part: w, v }; }
  if (low) out.push({ tone: "warn", k: "Weakest Score part", v: `${low.part} ${Math.round(low.v)}`, text: `${shortFund(low.h.name)}'s ${low.part.toLowerCase()} part is the lowest in the list.`, go: `Show ${(low.h.score.label || "its").toString()} funds`, to: "mfp-funds" });
  const c = countedFunds(hs).hs, liq = c.filter(isLiquid), valued = c.every((h) => h.current != null && h.current > 0);
  if (liq.length && !valued) out.push({ tone: "info", k: "Liquid counts as a fund", v: pct((liq.length / c.length) * 100), text: `Until units are added, the liquid ${liq.length === 1 ? "fund weighs" : "funds weigh"} as much as each equity fund.`, go: "Add units", to: "mfp-units" });
  return out;
}

export function mixCards(sp: MfSpread | undefined): KeyCard[] {
  if (!sp || !sp.count) return [];
  const r = sp.readings, out: KeyCard[] = [];
  if (known(r.together)) out.push({ tone: r.together.word === "Move as one" ? "warn" : "info", k: r.together.word === "Move as one" ? "Move almost as one" : r.together.word === "Move partly together" ? "Move partly together" : "Move on their own",
    v: `${r.together.independent.toFixed(1)} of ${r.together.of}`, text: `${num(r.together.of).replace(/^./, (c) => c.toUpperCase())} equity-type funds with different labels behave like ${r.together.independent.toFixed(1)} independent funds.`, go: "See how they move", to: "mfp-move" });
  if (r.overlap.top) out.push({ tone: r.overlap.word === "Low" ? "good" : "watch", k: r.overlap.word === "Low" ? "Little overlap in stocks" : r.overlap.word === "Moderate" ? "Some overlap in stocks" : "Much overlap in stocks",
    v: `${pct(r.overlap.top.pct)} at most`, text: `The closest pair shares ${pct(r.overlap.top.pct)} of their money.`, go: "See shared stocks", to: "mfp-shared" });
  // task #262: "below ₹10,000 Cr" was the old Small; it is the Micro size now, so the figure reads Micro and keeps its meaning
  const small = (sp.size.Micro ?? 0) * 100;
  out.push(r.underneath.stocks ? { tone: "info", k: "Stocks underneath", v: String(r.underneath.stocks), text: `${r.underneath.inTwoOrMore} are held through two or more funds; ${pct(small)} of the shares sit in companies below ₹10,000 Cr.`, go: "See the biggest", to: "mfp-biggest" }
    : { tone: "info", k: "Stocks underneath", v: "–", text: "Not known: no fund's holdings are loaded yet.", go: "See the biggest", to: "mfp-biggest" });   // 27 Dec 2026: never a 0 for "not loaded"
  return out;
}

export function riskCards(rk: MfRisk | undefined): KeyCard[] {
  const own = rk?.own?.list;
  if (!rk || !own) return [];
  const out: KeyCard[] = [];
  if (own.betaOwn != null) out.push({ tone: own.betaOwn <= 1 ? "good" : "watch", k: own.betaOwn < 0.9 ? "Moves less than its markets" : own.betaOwn > 1.1 ? "Moves more than its markets" : "Moves with its markets", v: `β ${b2(own.betaOwn)}`,
    text: `Each fund against its own benchmark, the list has moved ${b2(own.betaOwn)}% for each 1%.`, go: "See how it is built", to: "mfp-build" });
  const most = [...rk.funds].filter((f) => f.riskShare != null && f.listShare != null).sort((a, b) => (b.riskShare as number) - (b.listShare as number) - ((a.riskShare as number) - (a.listShare as number)))[0];
  if (most) out.push({ tone: "warn", k: "Most risk for its size", v: `${most.short} ${pct(most.riskShare as number)}`, text: `${pct(most.listShare as number)} of the list, ${pct(most.riskShare as number)} of its ups and downs.`, go: "See the risk split", to: "mfp-share" });
  const hi = [...rk.funds].filter((f) => f.betaOwn != null && f.compared).sort((a, b) => (b.betaOwn as number) - (a.betaOwn as number))[0];
  if (hi) out.push({ tone: "info", k: "Highest beta", v: b2(hi.betaOwn), text: `${hi.short} against ${hi.benchKind === "blend" ? `its ${hi.benchmark} blend` : `the ${hi.benchmark}`}.`, go: "See each fund", to: "mfp-each" });
  return out;
}

/** Task #389 (developer file 32, Section bar, and Update 25 Nov row 1): one section per step. Key figures is no longer a step of its own: its cards sit in
 *  step 1 of every view (so does Sold on Your funds; task #389 file 40 v4 A1: "Where your gain or loss came from" left the page, and with it mfp-gl and
 *  eq-gl), and a remembered "Key figures" opens step 1. `secs`: the DOM ids
 *  a step holds (a jump to one of them opens the step). The address carries the step without its "mfp-" (`&step=move`). */
export type MfStep = { id: string; label: string; badge?: string; secs: string[] };
export function mfSteps(view: MfTab, o: { wcNew?: number; biggest?: boolean } = {}): MfStep[] {
  const S = (id: string, label: string, more: string[] = []): MfStep => ({ id, label, secs: [id, ...more] });
  const short = S("mfp-short", "In short", ["mfs-short-h"]);
  if (view === "funds") return [S("mfp-funds", "Your funds", ["mfp-kf-funds", "mfp-sold"]), { ...S("mfp-wc", "What changed", ["wc-h-mf", "what-changed"]), ...(o.wcNew ? { badge: `${o.wcNew} new` } : {}) }, short];
  if (view === "mix") return [S("mfp-own", "What they own", ["mfp-kf-mix"]), S("mfp-spread", "Spread"), S("mfp-money", "Money in"), S("mfp-secin", "Sectors inside"), S("mfp-move", "Move together"),
    S("mfp-shared", "Shared stocks"), S("mfp-sizes", "Company sizes"), ...(o.biggest === false ? [] : [S("mfp-biggest", "Biggest stocks")]), S("mfp-trend", "Trend"), short];
  return [S("mfp-glance", "At a glance", ["mfp-kf-risk"]), S("mfp-build", "Beta build", ["mfp-read"]), S("mfp-ownb", "Own benchmark"), S("mfp-share", "Risk share"), S("mfp-fall", "If the Nifty 500 fell"), S("mfp-each", "Each fund"), short];
}
export const MF_LABEL: Record<MfTab, string> = { funds: "Your funds", mix: "Mix & overlap", risk: "Risk analytics" };
/** The step that holds a section id ("mfp-kf-mix" → "mfp-own"), or null. */
export const mfStepOf = (steps: MfStep[], id: string) => steps.find((s) => s.id === id || s.secs.includes(id))?.id ?? null;
/** The step in the address: "all", a step, or the first step (none given, or one this view does not have). A remembered "Key figures" opens step 1. */
export function stepFromParam(steps: MfStep[], p: string | null | undefined): string {
  if (p === "all") return "all";
  const id = p ? (p.startsWith("mfp-") ? p : `mfp-${p}`) : "";
  return (id && mfStepOf(steps, id)) || steps[0]?.id || "all";
}
export const stepParam = (id: string) => (id === "all" ? "all" : id.replace(/^mfp-/, ""));
