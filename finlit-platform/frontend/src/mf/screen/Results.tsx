// The Mutual Fund Screener's result table. Plain numbers in one ink colour: the screener describes figures, it does not grade them. Task #454 (team,
// 28 Nov 2026: "colour coding is missing. make proper colour coding", red box on Volatility 3 yrs, Biggest fall, Rank 3 yrs): only those three columns carry
// a colour, and only where it describes where the figure sits against its own category; the key printed under the table says so in words.
// Every dash has a reason in its tooltip. Columns follow the filters: a range set on a measure that has no column yet adds one, so you can see what you filtered by.
// Task #131: a tick box before each fund to compare up to 4 (the tray of /funds), a Mutual Fund Score column after the fund (Gold, the founder kept the plan;
// below Gold a lock, never a value), and the Fund column frozen while the table scrolls sideways.
import { NavDate } from "../NavDate";
import { Link } from "react-router";
import { useState, type ReactNode } from "react";
import { Info } from "../../components/Info";
import { useIsPhone } from "../../components/PhoneFold";
import { MF_TIP } from "../../lib/mfTips";
import type { Glossary } from "../../lib/api";
import "../../styles/mfs660s.css";   // task #660 part S: the phone's fewer columns, the headings' i, the 44 px sort tap area
import { HScroll } from "../../components/HScroll";
import { NoteFold } from "../../components/NoteFold";   // task #547: the notes under the table as a drop-down
import "../../styles/task453.css";   // task #453: the NAV column
import { MINUS, nf } from "../../lib/format";
import { GROWTH_RETURNS_LABEL, PLAN_SCORE_NOTE, aumText, categoryShort, growthFigure, navText, noReturnsText, pctText, terText } from "../../lib/mf";
import { figureOf, type ScreenRow, type SQ } from "../../lib/mfScreen";
import { NUM_BY, unitText } from "../../lib/mfScreenDefs";
import { MetaLine } from "../Bits";
import { AumDot } from "../AumWatch";   // task #497: the red dot of the AUM watch (task #636: beside the name)
import { isEtfCategory, ScoreCell } from "../ScoreCell";
import type { ScoreItem } from "../../lib/mfScore";
import "../../styles/task451.css";   // task #451: an IDCW row's Growth-option figures with no words under them, upright like every figure (task #519: no "G" mark)
import "../../styles/task454.css";   // task #454: the table's colour rule
import "../../styles/score612.css";   // task #612: the score's number 20px again in the score column
import "../../styles/task489.css";   // task #489: the heading row a step darker than the rows, so it reads as the column headings
import "../../styles/mfaudit624c.css";   // task #624 part 3: the line under each name (MF-12), the name cell (MF-30)

type Tone = "pos" | "neg" | "";
type ToneNote = { t: Tone; note: string };
type Col = { id: string; label: string; sort?: string; field?: string; hint: string; cell: (r: ScreenRow) => string; why?: (r: ScreenRow) => string;
  /** task #497: drawn right after the figure (the Size column's red dot of the AUM watch) */ after?: (r: ScreenRow) => ReactNode;
  tone?: (r: ScreenRow) => ToneNote };
/** Volatility against the median of the same category and plan (x_vol_rel): below 0.9x moved less than most peers, above 1.1x more. */
export function volTone(rel: number | null | undefined): ToneNote {
  if (rel == null) return { t: "", note: "Plain: no category median to compare with (needs three funds of the same category and plan with a figure)" };
  if (rel < 0.9) return { t: "pos", note: `Green: lower volatility than most funds of its category and plan (${nf(rel, 2)}x the category median)` };
  if (rel > 1.1) return { t: "neg", note: `Red: higher volatility than most funds of its category and plan (${nf(rel, 2)}x the category median)` };
  return { t: "", note: `Plain: close to the category median (${nf(rel, 2)}x)` };
}
/** Biggest fall against the median fall of the same category and plan (x_fall_rel, depth over median depth): below 0.9x a shallower fall
 *  than most peers, above 1.1x a deeper one. Plain until the nightly job has worked the figure out. */
export function fallTone(rel: number | null | undefined): ToneNote {
  if (rel == null) return { t: "", note: "Plain: no category median to compare with (needs three funds of the same category and plan with a figure)" };
  if (rel < 0.9) return { t: "pos", note: `Green: a smaller biggest fall than most funds of its category and plan (${nf(rel, 2)}x the category median fall)` };
  if (rel > 1.1) return { t: "neg", note: `Red: a deeper biggest fall than most funds of its category and plan (${nf(rel, 2)}x the category median fall)` };
  return { t: "", note: `Plain: close to the category median fall (${nf(rel, 2)}x)` };
}
/** Rank in category: the top third green, the bottom third red, the middle plain. Needs at least three funds. */
export function rankTone(k: { rank: number; of: number } | null | undefined): ToneNote {
  if (!k || k.of < 3) return { t: "", note: "" };
  const third = Math.ceil(k.of / 3);
  if (k.rank <= third) return { t: "pos", note: "Green: its 3-year return is in the top third of its category and plan" };
  if (k.rank > k.of - third) return { t: "neg", note: "Red: its 3-year return is in the bottom third of its category and plan" };
  return { t: "", note: "Plain: in the middle third of its category" };
}
const noRet = (r: ScreenRow) => noReturnsText(r.noReturns) || "Not enough NAV history for this period.";
const noRisk = "Needs 37 consecutive month-end NAVs and a Growth option; younger funds, IDCW options and funds not yet worked out have none.";
const pct = (v: number | null | undefined, d = 1) => (v == null ? "" : pctText(v, d, false));

export const BASE_COLS: Col[] = [
  { id: "r1y", label: "1 year", sort: "r1y", field: "r1y", hint: "Total change in NAV over one year", cell: (r) => pct(r.r1y), why: noRet },
  { id: "r3y", label: "3 yrs a year", sort: "r3y", field: "r3y", hint: "Yearly rate (CAGR) over three years", cell: (r) => pct(r.r3y), why: noRet },
  { id: "r5y", label: "5 yrs a year", sort: "r5y", field: "r5y", hint: "Yearly rate (CAGR) over five years", cell: (r) => pct(r.r5y), why: noRet },
  // task #530 (team, 5 Dec 2026: "remove xirr from mutual fund screener and it shall only be visibile in mf portfolio"): the SIP 3 yrs / 5 yrs (XIRR) columns
  // that task #484 added here are gone, with the SIP return (XIRR) filter and sorts (Panel.tsx, mfScreenDefs.ts, mfScreen.ts). The MF portfolio keeps its XIRR.
  { id: "ter", label: "Expense", sort: "ter", field: "ter", hint: "Total expense ratio of this plan, percent a year", cell: (r) => (r.ter == null ? "" : terText(r.ter)), why: () => "Not published yet: this plan is not in AMFI's latest expense-ratio file or the fund house's TER page." },
  { id: "aum", label: "Size", sort: "aum", field: "aum", hint: "Fund size (AUM), all plans together", cell: (r) => (r.aum == null ? "" : aumText(r.aum)), why: () => "No fund size from AMFI or the fund house's portfolio file." },   // task #636: its red dot is beside the name now
  { id: "vol3", label: "Volatility 3 yrs", sort: "vol", field: "vol3", hint: "How much returns moved from month to month over 3 years, shown as a yearly figure", cell: (r) => (r.x?.risk.vol3 == null ? "" : nf(r.x.risk.vol3, 1) + "%"), why: () => noRisk, tone: (r) => volTone(r.x?.risk.volRel) },
  { id: "fall", label: "Biggest fall", sort: "fall", field: "fall", hint: "Largest drop between month-end NAVs in the last 36 months", cell: (r) => (r.fall3y == null ? "" : pctText(r.fall3y, 1, false)), why: () => noRisk, tone: (r) => fallTone(r.x?.risk.fallRel) },
  { id: "rank3", label: "Rank 3 yrs", sort: "rank3y", hint: "Rank of the 3-year return among funds of the same category and plan (1 = highest)", cell: (r) => (r.x?.rank["3y"] ? `${r.x.rank["3y"]!.rank} of ${r.x.rank["3y"]!.of}` : ""), why: () => "Needs at least three funds of the same category and plan with a 3-year return.", tone: (r) => rankTone(r.x?.rank["3y"]) },
];
const BASE_FIELDS = new Set(BASE_COLS.map((c) => c.field).filter(Boolean) as string[]);
const SORT_OF: Record<string, string> = { r1y: "r1y", r3y: "r3y", r5y: "r5y", ter: "ter", aum: "aum", age: "age", fall: "fall", vol3: "vol", sharpe: "sharpe", ex3y: "ex3y", consist: "consist", r1m: "r1m", r6m: "r6m", ter_gap: "gap", worst_m: "worst", neg_share: "negshare", cy1: "cy1", down_dev: "downdev" };

/** The columns for this query: the base set plus one per range filter that has no column of its own yet. */
export function columnsFor(q: SQ): Col[] {
  const extra: Col[] = Object.keys(q.rng).filter((f) => !BASE_FIELDS.has(f) && NUM_BY[f]).map((f) => {
    const d = NUM_BY[f];
    return { id: "f:" + f, label: d.label.replace(/ \(.*$/, ""), sort: SORT_OF[f], field: f, hint: d.hint || d.label, cell: (r: ScreenRow) => { const v = figureOf(r, f); return v == null ? "" : unitText(d, v); },
      why: () => "This fund has no figure for this measure (see “N of M funds have this figure” under its slider)." };
  });
  return [...BASE_COLS, ...extra];
}

export type ScoreProps = { gold: boolean; items: Map<number, ScoreItem>; loading: boolean };
export type PickProps = { picked: number[]; onPick: (code: number) => void };
/** Task #660 part S (30-ph1): the score's heading; a phone shows the short word "Score" (the full name stays for screen readers, drawn off screen). */
const SCORE_HEAD = <><span className="mfs-hl">Mutual Fund Score</span><span className="mfs-hsh" aria-hidden="true">Score</span></>;
const NO_SCORE = "This plan has no Mutual Fund Score yet (funds younger than a year and some categories are not scored; an IDCW option shows its same-plan Growth option's score when there is one).";
export const COLOUR_KEY = "Colours describe where a figure sits against its category and plan: Volatility 3 yrs and Biggest fall green below 0.9x and red above 1.1x the category median; Rank 3 yrs green in the top third and red in the bottom third by 3-year return. They are not a rating or a recommendation.";
const RET_IDS = new Set(["r1y", "r3y", "r5y"]);

/** Task #281: an IDCW row's empty return shows its same-plan Growth option's figure, labelled as that option's (before payouts), never as its own.
 *  Task #451 (team, 28 Nov 2026: "the 3rd image shows what we have to remove from the content"): the words no longer sit under the figure (they made
 *  IDCW rows about three times as tall as Growth rows); the words are in its hover text and read out to screen readers.
 *  3 Dec 2026 (founder: "why there is two ways of fonts of the numbers ... Put in a uniform way"): no italics any more; the figure is in the same upright
 *  font as every other figure.
 *  Task #519 (team, 5 Dec 2026: "we need to remove these 'G' whereveer in this mutual fund screener"): no small "G" after the figure either, on the returns or
 *  on the score. The figure looks like every other one; the hover text and the screen-reader words still name it as the Growth option's, and IDCW_NOTE
 *  under the table says so in plain words for every IDCW row (the plan chip on the row reads "IDCW"). */
// review fix: the figures carry only a title (no tap or keyboard tip), so the note does not tell people to hover or tap them
export const IDCW_NOTE = "On an IDCW (payout) row, the returns and the score shown are the same plan's Growth option's, before payouts.";
function GrowthRet({ r, id }: { r: ScreenRow; id: "r1y" | "r3y" | "r5y" }) {
  const g = growthFigure(r, id);
  if (g == null || !r.growthReturns) return null;
  return <span className="mf-grf mfs-grf451" title={`${GROWTH_RETURNS_LABEL}: ${r.growthReturns.name} (${r.plan}, Growth). This option's own NAV change is not shown because payouts would make it wrong.`}>
    {pctText(g, 1, false).replace("-", MINUS)}<span className="sr-only"> {GROWTH_RETURNS_LABEL}</span></span>;
}

// Task #453 (team, 28 Nov 2026): "add nav in the columns. 1st column Mutual fund score then nav". The NAV moves out of the fund cell into its own
// sortable column straight after the score, with the day it is for under it; a plan with no NAV says why.
const NAV_HINT = "Net asset value of one unit of this plan, in rupees, from AMFI, with the day it is for";
const NO_NAV = "AMFI has not published a NAV for this plan.";
function NavCell({ r, latest }: { r: ScreenRow; latest?: string | null }) {
  if (r.nav == null) return <span className="mf-na" title={NO_NAV} aria-label={`No figure. ${NO_NAV}`}>—</span>;
  // task #656: amber, with the reason, when a live scheme's fund house has not published the latest NAV yet
  return <span className="mfs-navv"><span>{navText(r.nav)}</span>{r.navDate && <NavDate date={r.navDate} latest={latest} active={r.active} opts={{ day: "numeric", month: "short" }} />}</span>;
}

/** Task #660 part S (30-i1, 30-i2, 30-i3): the columns whose heading carries the shared i (tap, focus or hover), with the pack's words. */
const HEAD_TIP: Record<string, Glossary> = { vol3: MF_TIP.vol3, fall: MF_TIP.fall, rank3: MF_TIP.rank3 };
/** Task #660 part S (30-ph1: 11 columns, 1,220 px in a 317 px box on a phone): the columns a phone leaves for "All columns". The fund, its score, the three
 *  returns, the expense ratio and every column a filter added stay; a column the list is sorted by stays too. */
const PHONE_LATER = new Set(["aum", "vol3", "fall", "rank3"]);

export function ResultTable({ rows, q, onSort, loading, score, pick, navLatest }: { rows: ScreenRow[]; q: SQ; onSort: (key: string) => void; loading: boolean; score: ScoreProps; pick: PickProps; navLatest?: string | null }) {
  const phone = useIsPhone();
  const [wide, setWide] = useState(false);
  const all = columnsFor(q);
  const narrow = phone && !wide;
  const cols = narrow ? all.filter((c) => !PHONE_LATER.has(c.id) || c.sort === q.sort) : all;
  const showNav = !narrow || q.sort === "nav";
  const later = all.length - cols.length + (showNav ? 0 : 1);
  const sorted = (k?: string) => (k && q.sort === k ? (q.dir === "asc" ? "ascending" : "descending") : k ? "none" : undefined);
  return (
    <HScroll className="mfs-tw" label="funds table" tall
      head={phone && (later > 0 || wide) ? <p className="mfs-cols660"><button type="button" className="btn sm" aria-pressed={wide} onClick={() => setWide((w) => !w)}>{wide ? "Fewer columns" : `All columns (${later} more)`}</button></p> : undefined}
      // task #451: the notes sit under the sideways-scrolling box (they scrolled with the columns and ran past the card's edge on a phone);
      // task #454: the colour key sits there too; task #547 (team, 6 Dec 2026: "hide the red box give it a drop down"): both behind "How to read this
      // table", closed on arrival, with one line saying what is inside
      foot={<NoteFold className="mfs-how547" hint="Direct and Regular scores, IDCW rows, and what the green and red cells mean.">
        <p className="mf-plannote" data-testid="plan-note">{PLAN_SCORE_NOTE} {IDCW_NOTE}</p><p className="mf-plannote mfs-key454" data-testid="colour-key">{COLOUR_KEY}</p></NoteFold>}>
      <table data-pin-head className={"mfs-table" + (loading ? " is-loading" : "")}>
        <caption className="sr-only">Mutual funds that match the filters. Use the column buttons to sort.</caption>
        <thead>
          <tr>
            <th scope="col" className="mfs-n" aria-sort={sorted("name")}><span className="mfs-nh"><span className="mfs-tick-h" title="Tick up to 4 funds to compare them">Compare</span><button type="button" className="mf-sort" onClick={() => onSort("name")}>Fund{q.sort === "name" && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button></span></th>
            {/* task #660 part S (30-i4): the score's heading has the same i as the Mutual funds list (it had a hover title only) */}
            <th scope="col" className="mfs-hs" aria-sort={score.gold ? sorted("score") : undefined}><span className="mfs-hw">
              {score.gold ? <button type="button" className="mf-sort" onClick={() => onSort("score")}>{SCORE_HEAD}{q.sort === "score" && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button> : SCORE_HEAD}<Info g={MF_TIP.score} /></span></th>
            {showNav && <th scope="col" className="num mfs-navc" title={NAV_HINT} aria-sort={sorted("nav")}>
              <button type="button" className="mf-sort" onClick={() => onSort("nav")}>NAV{q.sort === "nav" && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button></th>}
            {cols.map((c) => (
              <th key={c.id} scope="col" className="num" title={HEAD_TIP[c.id] ? undefined : c.hint} aria-sort={sorted(c.sort)}><span className="mfs-hw">
                {c.sort ? <button type="button" className="mf-sort" onClick={() => onSort(c.sort!)}>{c.label}{q.sort === c.sort && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button> : c.label}
                {HEAD_TIP[c.id] && <Info g={HEAD_TIP[c.id]} />}</span></th>))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.code} className={[r.active ? "" : "mf-stopped", pick.picked.includes(r.code) ? "is-picked" : ""].filter(Boolean).join(" ") || undefined}>
              <th scope="row" className="mfs-n">
                <span className="mfs-nrow"><input type="checkbox" className="mfs-tick" checked={pick.picked.includes(r.code)} onChange={() => pick.onPick(r.code)} aria-label={`Compare ${r.name}`} />
                <span className="mfs-nm"><Link to={`/funds/${r.code}`}>{r.name}</Link>{r.aumWatch && <AumDot w={r.aumWatch} />}{/* task #636: the blinking red dot right after the name */}
                <MetaLine house={r.amc} plan={r.plan} option={r.option} category={r.category} extra={!r.active && <span className="chip ghost">Stopped publishing</span>} />
                <small className="mfs-nav"><span className="mfs-cat" title={r.category}>{categoryShort(r.category)}</span></small></span></span>
              </th>
              <td className="mfs-hs"><ScoreCell item={score.items.get(r.code)} locked={!score.gold} why={NO_SCORE} loading={score.loading} etf={isEtfCategory(r.category)} quietInherited /></td>
              {showNav && <td className="num mfs-navc"><NavCell r={r} latest={navLatest} /></td>}
              {cols.map((c) => { const t = c.cell(r); const g = !t && RET_IDS.has(c.id) ? <GrowthRet r={r} id={c.id as "r1y" | "r3y" | "r5y"} /> : null;
                const tn = t && c.tone ? c.tone(r) : null;
                const fig = t ? (tn ? <span className={"mfs-t-" + (tn.t || "plain")} title={tn.note || undefined}>{t.replace("-", MINUS)}</span> : t.replace("-", MINUS)) : null, aft = t && c.after ? c.after(r) : null;
                return <td key={c.id} className="num">{t ? (aft ? <span className="mf-aw-cell">{fig}{aft}</span> : fig) : growthFigure(r, c.id as "r1y") != null ? g : <span className="mf-na" title={c.why?.(r)} aria-label={`No figure. ${c.why?.(r) ?? ""}`}>—</span>}</td>; })}
            </tr>))}
        </tbody>
      </table>
    </HScroll>
  );
}
