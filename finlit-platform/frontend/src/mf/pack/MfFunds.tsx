// Task #183 part 2 (MF portfolio, pack 02 §2 "Your funds"): the fund type strip, three things to know, the band filter (the API's label), and one table with
// four views: Overview (Mutual Fund Score, a divider, the four Score parts in the server's words with the number under each, status with the category rank),
// Returns & costs, Risk (each fund against its own benchmark) and By fund type (groups that fold). Every heading sorts both ways. Describes; never advice.
// Task #389 (developer file 32, Your funds 2–6): two-decimal NAVs, a line under each Score part (task #403 rework, 29 Nov 2026: the same
// "Higher is better: …" line as the fund page's Score card, from lib/mfScore partLine; was "Strong = lower risk" / "Strong = cheaper"), words sort by rank
// (Poor < Weak < Average/Fair < Healthy/Strong; the beta ranges in their order), a dash last both ways, the heading row pinned under the section bar, and
// above 27 funds 25 rows then "Show all N funds ▾". The score is the Mutual Fund Score; its four parts the Score parts.
import { FundScoreBadge } from "../../components/ScoreBadge";
import { FilterRow, applyFilters, type Facet, type Picks } from "../../portfolio/kit/FilterRow";
import { useMemo, useState, type ReactElement, type ReactNode, useEffect } from "react";
import { PHONE_Q, useMedia } from "../../components/header/shared";
import { Link } from "react-router";
import { Section, Tip } from "../../components/sectors/pack/Common";
import { FrozenTable, ShowAll, capRows, rankOf, type CapRule } from "../../portfolio/shared";
import { Insights } from "../../portfolio/pack/EquityPack";
import type { Card } from "../../lib/pulsePack";
import { crores, pct1, rupees, typeOf, type Holding, type MfSpread } from "../../lib/mfPortfolio";
import { dateIN, dateFormat } from "../../lib/format";
import { fundName, type FundRisk, type MfRisk } from "../../lib/mfPack";
import { GroupBand, HoldingHeads, HoldingRowCells, LotRows, LotToggle, TotalRow, holdingFigs, type LotsProps } from "../../portfolio/HoldingCells";
import { keyOf } from "../../lib/mfBook";
import { betaRangeWord } from "../../portfolio/shared/words";   // task #389: the range names by their key (file 32, Risk 1)
import { PART_HIGH, PART_LEAD } from "../../lib/mfScore";   // task #403: one wording for the Score parts everywhere
import "./task403.css";
import { XirrCell } from "./MfXirr";   // task #629: each fund's XIRR, worked out by the server
import { afterDot } from "../../lib/dots";

export type FundsView = "overview" | "returns" | "risk" | "type";
type Col = { k: string; label: string; help?: [string, string]; num?: boolean; get: (h: Holding, f?: FundRisk) => number | string | null; /** a line under the heading */ hint?: string; /** task #403: the line wraps inside the column (the Score parts' "Higher is better: …") */ wrapHint?: boolean };
/** Task #389 (Your funds 6): above 27 funds, 25 rows show (a list is capped at K only above K + 2, so the button never hides one or two rows). */
export const CAP_FUNDS: CapRule = { over: 27, keep: 25 };
/** Words that rank (Your funds 4): a score's band, then its figure, so Poor < Weak < Average/Fair < Healthy/Strong and ties keep their figure order. */
export const rankKey = (word: string | null | undefined, v: number | null | undefined) => (v == null ? null : (rankOf("prism", word ? word.charAt(0) + word.slice(1).toLowerCase() : null) ?? 0) * 1000 + v);
/** The six beta ranges in their order, lowest first (Much less sensitive < Less sensitive < Similar < More sensitive < High < Very high). */
export const BETA_ORDER = ["less", "defensive", "similar", "more", "high", "very_high"];
export const betaKey = (key: string | null | undefined, v: number | null | undefined) => (v == null ? null : (BETA_ORDER.indexOf(key ?? "") + 1) * 1000 + v);
const PARTS = [["performance", "Performance"], ["risk", "Risk"], ["cost", "Cost"], ["quality", "Quality"]] as const;
/** #660 04-2 / 04-i: each part's heading says only "Higher is better" (one line); what "higher" means on each part is in the Score parts tip. */
export const PARTS_TIP = "Each part compares the fund with funds in the same category, 0 to 100. Higher is better.";
export const PARTS_HOW = `Strong, Fair or Weak, with the part's number under it. ${PARTS.map(([k, l]) => `${l}: ${PART_HIGH[k]}`).join(". ")}.`;
const TONE = (w: string | null | undefined) => (/strong|healthy/i.test(w || "") ? "g" : /average|fair/i.test(w || "") ? "m" : /weak|poor/i.test(w || "") ? "b" : "n");
const cap = (w: string | null | undefined) => (w ? w.charAt(0).toUpperCase() + w.slice(1).toLowerCase() : "");
const STATUS = (s: string | null | undefined) => (s === "RATED" ? "Rated" : s === "PROVISIONAL" ? "Provisional" : s === "NOT RATED" ? "Not rated" : s === "NOT SCORED" ? "Not scored" : cap(s));
const b2 = (x: number | null | undefined) => (x == null ? "–" : x.toFixed(2));
const shortDate = (iso: string) => dateFormat({ day: "numeric", month: "short" }).format(new Date(iso + "T00:00:00"));
export const isIdcw = (h: Holding) => /idcw|dividend/i.test(h.option || "");
const shortHouse = (amc: string | null) => (amc || "").replace(/\s+mutual\s+fund$/i, "").replace(/^Jio BlackRock$/i, "Jio BlackRock");
const optShort = (o: string | null) => (o || "").replace(/ option$/i, "").replace(/^(growth|idcw).*$/i, (m) => (/^idcw/i.test(m) ? "IDCW" : "Growth"));

/** Task #389 (developer file 32, Words): "Balanced Advantage / Dynamic Asset Allocation" reads "Balanced Advantage" in the category cells and the type strip. */
export const catName = (l: string | null | undefined) => (l ?? "").replace(/^Balanced Advantage \/ Dynamic Asset Allocation$/, "Balanced Advantage");

/** The fund type strip's groups (Equity / Hybrid / Debt / …), with each group's categories and share of the list. Exported for tests. */
export function typeStrip(hs: Holding[]) {
  const valued = hs.length > 0 && hs.every((h) => h.current != null && h.current > 0), tot = valued ? hs.reduce((a, h) => a + (h.current as number), 0) : hs.length;
  const m = new Map<string, { n: number; w: number; cats: Set<string> }>();
  for (const h of hs) { const t = typeOf(h.category); const g = m.get(t) ?? { n: 0, w: 0, cats: new Set<string>() }; g.n++; g.w += valued ? (h.current as number) : 1; g.cats.add(catName(h.categoryLabel) || "Other"); m.set(t, g); }
  const order = ["Equity", "Hybrid", "Debt", "Solution oriented", "Others"];
  return [...m].sort((a, b) => order.indexOf(a[0]) - order.indexOf(b[0])).map(([t, g]) => ({ type: t, n: g.n, share: Math.round((g.w / tot) * 100), cats: [...g.cats].sort() }));
}

/** Three things to know about the funds themselves: a theme held twice, how the scores read, and cost. Exported for tests. */
/** Task #493 (C4): the scheme codes behind the shared theme. The readings name each scheme by its largest plan (`code`), so every plan, option and folio of
 *  that scheme (`codes`) carries the theme's tag in the table. */
export function themeCodes(sp: MfSpread | undefined): Set<number> {
  return new Set((sp?.readings.theme.funds ?? []).flatMap((c) => sp?.funds.find((f) => f.code === c)?.codes ?? [c]));
}

export function fundsInsights(hs: Holding[], sp: MfSpread | undefined): Card[] {
  const out: Card[] = [];
  const th = sp?.readings.theme, inTheme = themeCodes(sp);
  if (th?.theme && th.funds.length > 1) out.push({ kind: "watch", title: `${th.funds.length === 2 ? "Two" : th.funds.length} funds share one theme`, text: `${[...new Set(hs.filter((h) => inTheme.has(h.code)).map((h) => fundName(h.name)))].join(" and ")} both follow ${th.theme} companies, so they hold many of the same kind of stocks.` });
  const scored = hs.filter((h) => h.score.label);
  const byWord = new Map<string, number>(); scored.forEach((h) => byWord.set(cap(h.score.label), (byWord.get(cap(h.score.label)) ?? 0) + 1));
  const most = [...byWord].sort((a, b) => b[1] - a[1])[0];
  if (most) out.push({ kind: "insight", title: `${most[1] === 1 ? "One fund reads" : `${["No", "One", "Two", "Three", "Four", "Five", "Six"][most[1]] ?? most[1]} funds read`} ${most[0]}`, text: `Of your ${hs.length} funds, ${[...byWord].map(([w, n]) => `${n} ${w.toLowerCase()}`).join(", ")} on the Mutual Fund Score.` });
  const ter = hs.filter((h) => h.ter != null).sort((a, b) => (a.ter as number) - (b.ter as number));
  if (ter.length > 1) { const lo = ter[0], hi = ter[ter.length - 1];
    out.push({ kind: /liquid|overnight|money/i.test(lo.categoryLabel || "") ? "good" : "insight", title: /liquid|overnight|money/i.test(lo.categoryLabel || "") ? "Low cost where it matters least" : "Costs differ",
      text: `${fundName(lo.name)} costs ${lo.ter!.toFixed(2)}% a year and ${fundName(hi.name)} ${hi.ter!.toFixed(2)}%, the highest in your list.` }); }
  return out;
}

function Word({ w, n }: { w: string | null | undefined; n?: number | null }) {
  return <span className="mff-pw"><span className={"mff-chip " + TONE(w)}>{w || "–"}</span>{n != null && <small>{Math.round(n)}</small>}</span>;
}

/** `listLabel`: the server's word for the list's average score (its band function; the page never cuts the number itself). */
const HEALTH_ORDER = ["Strong", "Healthy", "Average", "Weak", "Poor"];
/** The table's filters (task #275, change 18): the fund type and the Mutual Fund Score band, in the API's words. Exported for tests. */
export const FACETS: Facet<Holding>[] = [
  { key: "type", label: "Type", get: (h) => typeOf(h.category), order: ["Equity", "Hybrid", "Debt", "Solution oriented", "Others"] },
  { key: "health", label: "Health", get: (h) => (h.score.label ? cap(h.score.label) : "No score"), order: [...HEALTH_ORDER, "No score"] },
];
export const fundText = (h: Holding) => [fundName(h.name), h.amc, h.isin, h.categoryLabel].filter(Boolean).join(" ");
export const TABLE_VIEWS: [string, string][] = [["overview", "Overview"], ["returns", "Returns & costs"], ["risk", "Risk"], ["type", "By fund type"]];

/** Task #235 (pack C1, C4, C5, C6): with `lots`, Overview shows each fund's money in three groups (What you paid · What it is worth now · Gain or loss: Units,
 *  Avg buy NAV, Invested · Latest NAV, Value now · ₹, %), each fund opens into its buys and sales (first in, first out within each platform; no Today:
 *  NAVs change once a day), and a total row sits at the foot. */
/** The table's frame: the heading row follows the page down under the section bar, or the table's own filter row once it takes the bar's place. */
function Frame({ label, children }: { label: string; children: ReactNode }) {
  // task #389 (developer file 40 v4, M5 / SHARED.md S2): under the LOWEST of these bars, worked out again whenever either bar changes class (stuck, away)
  return <FrozenTable label={label} pinBelow=".ptk-frow.stuck, .ptk-bar:not(.away)" pinWatch=".ptk-bar, .ptk-frow" className="mff-frz">{children}</FrozenTable>;
}

export function FundsTable({ hs, rk, sp, actions, listLabel, lots, stuck, lead, after, busy }: { hs: Holding[]; rk: MfRisk | undefined; sp: MfSpread | undefined; actions: (h: Holding) => ReactNode; listLabel: string | null; lots?: LotsProps;
  /** task #629: a fund whose change is being saved (its XIRR reads "Working out…" until the server's new figure is back) */ busy?: (h: Holding) => boolean;
  /** task #275 (change 11): inside the long table the filter row takes the view bar's place, with the picker, the views and Sections ▾ first */ stuck?: boolean; lead?: ReactNode;
  /** task #389: what sits after the table inside the section (Sold) */ after?: ReactNode }) {
  const [capOpen, setCapOpen] = useState(false);
  const [view, setView] = useState<FundsView>("overview"), [picks, setPicks] = useState<Picks>({}), [fq, setFq] = useState(""), [sort, setSort] = useState<{ k: string; dir: 1 | -1 }>({ k: "name", dir: 1 });
  const [open, setOpen] = useState<Set<string>>(new Set(["Equity", "Hybrid", "Debt", "Solution oriented", "Others"]));
  // task #275 (change 9): "Show the Poor funds" in Key figures sets the Health filter here
  useEffect(() => { const on = (e: Event) => { const d = (e as CustomEvent<{ key: string; v: string }>).detail; if (d?.key) { setPicks({ [d.key]: [d.v] }); setFq(""); setView("overview"); } };
    addEventListener("mff-filter", on); return () => removeEventListener("mff-filter", on); }, []);
  const by = useMemo(() => new Map((rk?.funds ?? []).map((f) => [f.code, f])), [rk]);
  const theme = sp?.readings.theme, inTheme = themeCodes(sp), themeTag = (h: Holding) => (theme?.theme && theme.funds.length > 1 && inTheme.has(h.code) ? `${theme.theme} ×${theme.funds.length}` : null);
  const COLS: Record<FundsView, Col[]> = {
    overview: [{ k: "name", label: "Fund", get: (h) => fundName(h.name) }, { k: "type", label: "Category · Type", get: (h) => catName(h.categoryLabel) },
      { k: "nav", label: "NAV", num: true, get: (h) => h.nav }, { k: "score", label: "Score", num: true, get: (h) => rankKey(h.score.label, h.score.final) },
      ...PARTS.map(([k, l]) => ({ k, label: l, num: true, hint: PART_LEAD.replace(/:$/, ""), get: (h: Holding) => rankKey(h.score.words?.[k], h.score.parts?.[k]) })),
      { k: "status", label: "Status", num: true, get: (h) => (h.score.rank ? 1 - h.score.rank.rank / h.score.rank.of : null) }],
    returns: [{ k: "name", label: "Fund", get: (h) => fundName(h.name) }, { k: "type", label: "Category · Type", get: (h) => catName(h.categoryLabel) },
      { k: "r1y", label: "1 year", num: true, get: (h) => h.returns.r1y }, { k: "r3y", label: "3 years, a year", num: true, get: (h) => h.returns.r3y }, { k: "r5y", label: "5 years, a year", num: true, get: (h) => h.returns.r5y },
      { k: "ter", label: "Expense ratio", num: true, help: ["What the fund charges a year, as a share of the money in it (AMFI's TER file).", "Lower keeps more of the fund's return for you."], get: (h) => h.ter },
      { k: "aum", label: "Fund size", num: true, get: (h) => h.aum }],
    risk: [{ k: "name", label: "Fund", get: (h) => fundName(h.name) }, { k: "swing", label: "Swing a year · 3 yrs", num: true, get: (_h, f) => f?.swing ?? null },
      { k: "fall", label: "Worst fall · 3 yrs", num: true, get: (_h, f) => f?.worstFall ?? null },
      { k: "beta", label: "Beta against its benchmark · Past year", num: true, help: ["How much the fund moved for every 1% its own category's benchmark moved, from weekly NAVs over the past year.", "1 moves with its benchmark, above 1 more, below 1 less; the tag names its range."], get: (_h, f) => (f?.compared === false ? null : betaKey(f?.band?.key, f?.betaOwn)) },
      { k: "bench", label: "Benchmark", get: (_h, f) => f?.benchmark ?? null },
      { k: "risk", label: "Share of the risk", num: true, help: ["The fund's share of the list's weekly ups and downs over the past year; the shares add to 100%.", "Above its share of the list: it adds more than its size to how the list moves."], get: (_h, f) => f?.riskShare ?? null }],
    type: [{ k: "name", label: "Fund", get: (h) => fundName(h.name) }, { k: "type", label: "Category", get: (h) => catName(h.categoryLabel) },
      { k: "score", label: "Mutual Fund Score", num: true, get: (h) => rankKey(h.score.label, h.score.final) }, { k: "swing", label: "Swing a year · 3 yrs", num: true, get: (_h, f) => f?.swing ?? null }],
  };
  if (lots) {   // task #235: the money columns replace NAV in Overview
    const f = (h: Holding) => holdingFigs(lots, keyOf(h.id));
    COLS.overview = [COLS.overview[0], COLS.overview[1], { k: "qty", label: "Units", num: true, get: (h) => f(h).a?.qty ?? null }, { k: "avg", label: "Avg buy NAV", num: true, get: (h) => f(h).a?.avg ?? null },
      { k: "invested", label: "Invested", num: true, get: (h) => f(h).a?.invested ?? null }, { k: "price", label: "Latest NAV", num: true, get: (h) => h.nav },
      { k: "now", label: "Value now", num: true, get: (h) => f(h).now }, { k: "gain", label: "₹", num: true, get: (h) => f(h).gain }, { k: "gainPct", label: "%", num: true, get: (h) => f(h).gainPct },
      // task #629: the fund's XIRR, after Gain or loss (the server's figure for the account picked)
      { k: "xirr", label: "XIRR", num: true, hint: "a year, on your dated buys", get: (h) => h.xirr },
      ...COLS.overview.slice(3)];
  }
  const cols = COLS[view];
  // task #275 (change 18): Find a fund · Type ▾ · Health ▾ (the Healthy / Average / Weak / Poor row moved into it) · Columns, the shared filter row
  const shown = applyFilters(hs, FACETS, picks, fq, fundText);
  const col = cols.find((c) => c.k === sort.k) ?? cols[0];
  const rows = [...shown].sort((a, b) => { const x = col.get(a, by.get(a.code)), y = col.get(b, by.get(b.code));
    if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
    return (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y))) * sort.dir; });   // a dash (null) sorts last both ways
  const capped = capRows(rows, CAP_FUNDS, capOpen), shownRows = capped.shown;
  const th = (c: Col, extraCls = "") => {
    const on = sort.k === c.k;
    return <th key={c.k} scope="col" className={(c.num ? "r " : "") + (c.k === "name" || c.k === "type" ? "fp-l " : "") + extraCls} aria-sort={on ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
      <button type="button" className="mff-sort" onClick={() => setSort({ k: c.k, dir: on && sort.dir === 1 ? -1 : 1 })}>{c.label}{on ? (sort.dir === 1 ? " ▲" : " ▼") : ""}</button>
      {c.help && <Tip text={c.help[0]} how={c.help[1]} label={`About “${c.label}”`} />}{c.hint && <span className={"px-hint" + (c.wrapHint ? " mff-pl403" : "")}>{c.hint}</span>}</th>;
  };
  // task #389 (Your funds 5): the heading row stays under the section bar (or the table's own filter row, which takes the bar's place inside the table)
  const more = capped.capped ? <ShowAll n={rows.length} noun="fund" open={capOpen} onToggle={() => setCapOpen(!capOpen)} className="mff-more" /> : null;
  const fundCell = (h: Holding, buys = false) => (
    <th scope="row" className="fp-l"><Link to={`/funds/${h.code}`} className="mfp-fund">{fundName(h.name) || `Scheme ${h.code}`}</Link>
      <small className="mfp-sub">{[shortHouse(h.amc), h.plan, optShort(h.option)].filter(Boolean).map(afterDot).join(" · ")}{h.folio ? ` · Folio ${h.folio}` : ""}{h.firstBought ? ` · First bought ${dateIN(h.firstBought)}` : ""}</small>
      <small className="mfp-isin" title={h.isin ? "ISIN: names the exact plan and option" : h.isinWhy ?? undefined}>{h.isin ?? "No ISIN"}{buys && lots && <LotToggle p={lots} symbol={keyOf(h.id)} />}</small>{view === "overview" && actions(h)}</th>);
  // task #275 (change 8): "Category · type": the category, then the fund type under it ("Sectoral / Thematic", "Equity")
  const catCell = (h: Holding, tag = false) => <td className="fp-l">{catName(h.categoryLabel) || "–"}{tag && themeTag(h) && <span className="mff-tag">{themeTag(h)}</span>}{h.category && <small className="mfp-sub mff-type">{typeOf(h.category)}</small>}</td>;
  const navCell = (h: Holding, cls = "r") => <td className={cls} data-p1-keep="">{h.nav == null ? "–" : <><b>{rupees(h.nav, true)}</b><small className="mfp-sub">{h.navDate ? shortDate(h.navDate) : ""}</small></>}</td>;
  const overviewRow = (h: Holding) => { const s = h.score; const row = (
    <tr key={h.id} className={TONE(s.label) === "b" ? "mff-weak" : undefined}>{fundCell(h, true)}
      {catCell(h, true)}
      {lots ? <><HoldingRowCells p={lots} symbol={keyOf(h.id)} priceCell={navCell(h, "r x-c2 x-gs cg-h")} changeCell={null} /><XirrCell h={h} busy={busy?.(h)} /></> : navCell(h)}
      <td className="mff-sc mff-div">{s.final == null ? <span className="sp-note" title={s.reason || undefined}>{STATUS(s.status) || "No score"}</span> : <FundScoreBadge score={s.final} label={s.label} size="sm" />}</td>
      {PARTS.map(([k], i) => <td key={k} className={"c" + (i === 0 ? " mff-div" : "")}>{s.parts ? <Word w={s.words?.[k] ?? null} n={s.parts[k]} /> : "–"}</td>)}
      <td className="mff-st mff-div">{s.status ? <span className={"mff-status " + (s.status === "RATED" ? "g" : "m")}>{STATUS(s.status)}</span> : "–"}
        {s.rank && <small className="mfp-sub">{s.rank.rank} of {s.rank.of} in category</small>}{s.inherited && <small className="mfp-sub">Growth plan's score</small>}</td>
      </tr>);
    return lots ? [row, lots.open.has(keyOf(h.id)) && <LotRows key={h.id + ":lots"} p={lots} symbol={keyOf(h.id)} lead={2} rest={7} />] : row; };
  const avg = (xs: (number | null | undefined)[]) => { const v = xs.filter((x): x is number => x != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };
  const listAvg = avg(hs.map((h) => h.score.final)), labelOf = () => listLabel;
  const risk = rk?.own?.list;
  // task #660 (04-ph2): on a phone the Overview is a list of cards (the table was 1,850 px wide in a 345 px box, rows 100 px): the fund and its category,
  // value now, gain or loss, XIRR, the Mutual Fund Score and its four parts in words, then Edit | Record a sale
  const phone = useMedia(PHONE_Q);
  const phoneCard = (h: Holding) => { const s = h.score, f = lots ? holdingFigs(lots, keyOf(h.id)) : null;
    const xirr = (XirrCell({ h, busy: busy?.(h) }) as ReactElement<{ children?: ReactNode }>).props.children;
    return <li key={h.id} className={"mff-pc" + (TONE(s.label) === "b" ? " mff-weak" : "")}>
      <div className="mff-pc-h"><Link to={`/funds/${h.code}`} className="mfp-fund">{fundName(h.name) || `Scheme ${h.code}`}</Link><small className="mfp-sub">{catName(h.categoryLabel) || "–"}{h.category ? ` · ${typeOf(h.category)}` : ""}</small></div>
      <dl className="mff-pc-kv">
        {f && <><div><dt>Value now</dt><dd>{f.now == null ? "–" : rupees(f.now)}</dd></div>
          <div><dt>Gain or loss</dt><dd>{f.gain == null ? "–" : <>{f.gain > 0 ? "+" : ""}{rupees(f.gain)} · {pct1(f.gainPct, true)}</>}</dd></div>
          <div><dt>XIRR</dt><dd>{xirr}</dd></div></>}
        <div><dt>Mutual Fund Score</dt><dd>{s.final == null ? <span className="sp-note">{STATUS(s.status) || "No score"}</span> : <FundScoreBadge score={s.final} label={s.label} size="sm" />}</dd></div>
        {PARTS.map(([k, l]) => <div key={k}><dt>{l}</dt><dd>{s.parts ? <Word w={s.words?.[k] ?? null} n={s.parts[k]} /> : "–"}</dd></div>)}
      </dl>
      <div className="mff-pc-a">{actions(h)}</div></li>; };
  const strip = typeStrip(hs), stripShown = shown.length === hs.length ? strip : typeStrip(shown);
  return (
    <Section id="mfp-funds" title="Your funds" help="Each fund in your list with its Mutual Fund Score and four Score parts, its returns and costs, and its risk against its own benchmark." how="Pick a view on the right; click a heading to sort, again to reverse. A tinted row reads Weak."
      sub={`${hs.length} ${hs.length === 1 ? "fund" : "funds"}. Click a column heading to sort.`}
>
      <div className="mff-strip">{strip.map((g) => <div key={g.type} className={"mff-g mff-" + g.type.toLowerCase().split(" ")[0]}><b>{g.type}</b> {g.n} · {g.share}%<small>{g.cats.map(afterDot).join(" · ")}</small></div>)}</div>
      <Insights items={fundsInsights(hs, sp)} scope="mf.funds" />
      <div id="mfp-zone">
      <FilterRow rows={hs} facets={FACETS} picks={picks} setPicks={setPicks} q={fq} setQ={setFq} text={fundText} find="Find a fund" noun={["fund", "funds"]} cols={TABLE_VIEWS} col={view}
        setCol={(c) => { setView(c as FundsView); setSort({ k: "name", dir: 1 }); }} shown={shown.length} stuck={stuck} lead={lead} />
      {/* task #389 (developer file 40 v4, M2 / SHARED.md F4): every column group has its line, as Score parts has: Mutual Fund Score and Score had none
          (check-tables.js "lines"); the group heading, the column heading and the body column each carry mff-div */}
      {view === "overview" && phone && <ul className="mff-pl" aria-label="Your funds">{shownRows.map(phoneCard)}</ul>}
      {view === "overview" && !phone && <Frame label="your funds"><table className={"sp-tb mff-t kit-grid" + (lots ? " x-grp" : "")}>
        <thead><tr className="mff-groups">{lots ? <><th colSpan={2} /><GroupBand mf /><th className="mff-gh mff-div mfx-g">Your return</th></> : <th colSpan={3} />}<th className="mff-gh mff-div">Mutual Fund Score</th><th colSpan={4} className="mff-gh mff-div">Score parts<Tip text={PARTS_TIP} how={PARTS_HOW} label="About “Score parts”" /></th><th className="mff-gh mff-div">Score</th><th /></tr>
          {lots ? <tr>{cols.slice(0, 2).map((c) => th(c))}<HoldingHeads mf sortHead={(id, _l, cls) => th(cols.find((c) => c.k === id)!, cls)} />{th(cols[9], "mfx-h mff-div")}{th(cols[10], "mff-sc mff-div")}{cols.slice(11, 15).map((c, i) => th(c, "c" + (i === 0 ? " mff-div" : "")))}{th(cols[15], "mff-div")}</tr>
            : <tr>{cols.slice(0, 3).map((c) => th(c))}{th(cols[3], "mff-sc mff-div")}{cols.slice(4, 8).map((c, i) => th(c, "c" + (i === 0 ? " mff-div" : "")))}{th(cols[8], "mff-div")}</tr>}</thead>
        <tbody>{shownRows.map(overviewRow)}</tbody>
        <tfoot>{lots && <TotalRow p={lots} symbols={hs.map((h) => keyOf(h.id))} lead={2} rest={7} noun={["fund", "funds"]} />}<tr><th scope="row" colSpan={lots ? 10 : 3}>List average</th><td className="mff-sc mff-div">{listAvg == null ? "–" : <span className="mff-score"><b className={"mff-num " + TONE(labelOf())}>{Math.round(listAvg)}</b> <span className={"mff-w " + TONE(labelOf())}>{cap(labelOf())}</span></span>}</td>
          {PARTS.map(([k], i) => { const v = avg(hs.map((h) => h.score.parts?.[k])); return <td key={k} className={"c" + (i === 0 ? " mff-div" : "")}><b>{v == null ? "–" : Math.round(v)}</b></td>; })}<td className="mff-div" /></tr></tfoot>
      </table></Frame>}
      {view === "returns" && <Frame label="returns and costs"><table className="sp-tb mff-t kit-grid"><thead><tr>{cols.map((c) => th(c))}</tr></thead>
        <tbody>{shownRows.map((h) => <tr key={h.id}>{fundCell(h)}{catCell(h)}
          {(["r1y", "r3y", "r5y"] as const).map((k) => <td key={k} className="r">{h.returns[k] == null ? <span className="pf-dash" title={h.returns.why || h.returns.partialWhy || undefined}>–</span> : pct1(h.returns[k])}</td>)}
          <td className="r">{h.ter == null ? <span className="pf-dash" title={h.terWhy || undefined}>–</span> : `${h.ter.toFixed(2)}%`}</td><td className="r">{h.aum == null ? <span className="pf-dash" title={h.aumWhy || undefined}>–</span> : crores(h.aum)}</td>
          </tr>)}</tbody></table></Frame>}
      {view === "risk" && <Frame label="risk of each fund"><table className="sp-tb mff-t kit-grid"><thead><tr>{cols.map((c) => th(c))}</tr></thead>
        <tbody>{shownRows.map((h) => { const f = by.get(h.code); return <tr key={h.id}>{fundCell(h)}
          <td className="r">{f?.swing == null ? "–" : `${f.swing.toFixed(1)}%`}</td><td className="r sp-red">{f?.worstFall == null ? "–" : `${f.worstFall < 0 ? "−" : ""}${Math.abs(f.worstFall).toFixed(1)}%`}</td>
          <td className="r">{f?.compared === false ? <span className="sp-note">Not compared</span> : f?.betaOwn == null ? <span className="sp-note">{f?.why ?? "Under a year"}</span> : <><b>{b2(f.betaOwn)}</b> {f.band && <span className={"mff-rd r-" + f.band.key}>{betaRangeWord(f.band.key, f.band.word)}</span>}</>}</td>
          <td>{f?.benchmark ?? "–"}{f?.standIn && <span className="mff-tag stand" title={f.benchWhy ?? undefined}>Stand-in</span>}</td>
          <td className="r">{f?.riskShare == null ? "–" : `${f.riskShare.toFixed(1)}%`}</td></tr>; })}</tbody>
        <tfoot><tr><th scope="row">Your list</th><td className="r">{rk?.list.swing == null ? "–" : `${rk.list.swing.toFixed(1)}%`}</td><td className="r sp-red">{rk?.list.worstFall == null ? "–" : `−${Math.abs(rk.list.worstFall).toFixed(1)}%`}</td>
          <td className="r"><b>{b2(risk?.betaOwn)}</b> {risk?.betaOwnBand && <span className={"mff-rd r-" + risk.betaOwnBand.key}>{betaRangeWord(risk.betaOwnBand.key, risk.betaOwnBand.word)}</span>}</td><td>Each fund's own</td><td className="r">100%</td></tr>
          <tr><th scope="row">Nifty 500</th><td className="r">{rk?.bench.swing == null ? "–" : `${rk.bench.swing.toFixed(1)}%`}</td><td className="r sp-red">{rk?.bench.worstFall == null ? "–" : `−${Math.abs(rk.bench.worstFall).toFixed(1)}%`}</td><td className="r">1.00</td><td>–</td><td /></tr></tfoot></table></Frame>}
      {view === "type" && <div className="mff-types"><div className="mff-oa"><button type="button" className="eq-oa" onClick={() => setOpen(open.size ? new Set() : new Set(stripShown.map((g) => g.type)))}>{open.size ? "Close all" : "Open all"}</button></div>
        <Frame label="funds by type"><table className="sp-tb mff-t kit-grid"><thead><tr>{cols.map((c) => th(c))}</tr></thead>
          {stripShown.map((g) => { const its = rows.filter((h) => typeOf(h.category) === g.type), a = avg(its.map((h) => h.score.final)), sw = avg(its.map((h) => by.get(h.code)?.swing)), on = open.has(g.type);
            return <tbody key={g.type}><tr className="mff-grow"><th scope="rowgroup" colSpan={4}><button type="button" aria-expanded={on} onClick={() => setOpen((o) => { const n = new Set(o); if (n.has(g.type)) n.delete(g.type); else n.add(g.type); return n; })}>
              <b>{g.type}</b> · {g.n} {g.n === 1 ? "fund" : "funds"} · {g.share}% of the list · Average score {a == null ? "–" : Math.round(a)} · Average swing {sw == null ? "–" : `${sw.toFixed(1)}%`} <span aria-hidden="true">{on ? "▴" : "▾"}</span></button></th></tr>
              {on && its.map((h) => { const f = by.get(h.code); return <tr key={h.id}>{fundCell(h)}<td>{catName(h.categoryLabel)}</td><td className="r">{h.score.final == null ? "–" : Math.round(h.score.final)}</td><td className="r">{f?.swing == null ? "–" : `${f.swing.toFixed(1)}%`}</td></tr>; })}</tbody>; })}
        </table></Frame></div>}
      {view !== "type" && more}
      </div>
      {after}
      <p className="sp-note">Score parts: Strong, Fair or Weak against funds in the same category. Higher is better on all four: a strong Risk part means a calmer ride, smaller falls; a strong Cost part means lower costs. "Provisional": under 3 years of NAVs, so the score is trusted in proportion.</p>
      {hs.some((h) => h.score.inherited) && <p className="sp-note">IDCW options carry the score of the Growth plan of the same fund.</p>}
      {view === "returns" && hs.some(isIdcw) && <p className="sp-note mfp-idcw" role="note">IDCW options show no 1, 3 or 5 year return: each payout lowers the NAV, so the change in NAV would understate what was earned. The fund's Growth plan shows the full return.</p>}
    </Section>
  );
}
