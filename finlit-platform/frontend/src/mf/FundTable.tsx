// The scheme table: sortable columns, the columns you chose, a tick box to add a scheme to the comparison. Wide tables scroll inside their own box.
import { NavDate } from "./NavDate";
import { Link } from "react-router";
import { HScroll } from "../components/HScroll";
import { useEffect, useRef, useState } from "react";
import { PHONE_ROWS, useIsPhone } from "../components/PhoneFold";
import { Info, useInfoPop } from "../components/Info";
import { MF_TIP } from "../lib/mfTips";
import type { Glossary } from "../lib/api";
import {
  COLUMNS, COL_GROUPS, GROWTH_RETURNS_LABEL, PLAN_SCORE_NOTE, aumBucket, aumText, costLevel, growthFigure, returnBand, categoryShort, checklistLines, navFull, navText, noReturnsText, terText,
  type ColDef, type ColId, type FundRow, type ListQuery, type PeerStats, type SortKey,
} from "../lib/mf";
import { dateIN } from "../lib/format";
import { Fig, MetaLine, planWords } from "./Bits";
import { tintOf } from "../lib/mfSummary";
import { useUI } from "../lib/ui";
import { useScores, type ScoreItem } from "../lib/mfScore";
import { isEtfCategory, ScoreCell } from "./ScoreCell";
import "../styles/fundRows426.css";   // task #426: the frozen Scheme column (full row height, solid, snaps to column edges while the table slides)
import "../styles/task488.css";   // task #488: the column names stand out (strongest colour, bold, 13px, on a deeper band)
import { AumDot } from "./AumWatch";   // task #497: the AUM watch's red dot (task #636: beside the name)
import { displayName } from "../lib/displayName";   // task #542 (item 12): names from data in capitals, for display
import "../styles/mfaudit624.css";   // task #624 (MF-10): the pinned column names
import "../styles/mfaudit624c.css";   // task #624 part 3: the header rows (MF-11)
import "../styles/mf660s.css";   // task #660 part S: phone headings and compact rows, the headings' i, Show all clear of the Tools button

const shortAmc = (a: string) => a.replace(/\s*mutual fund\s*$/i, "");
/** Task #660 part S (29-i1, 29-i2, 29-i3): the columns whose heading has the shared i; the score's i also says what its label word means (the list has
 *  no Label column: the word sits in the score's badge). */
const HEAD_TIP: Partial<Record<ColId, Glossary>> = { score: MF_TIP.score, checklist: MF_TIP.checklist };
/** A heading's words: the full name, and the short one a phone shows instead (styles/mf660s.css: there the full name is kept for screen readers only). */
const headLabel = (c: ColDef) => (c.short ? <><span className="mf-hl">{c.label}</span><span className="mf-hsh" aria-hidden="true">{c.short}</span></> : c.label);
import { Icon } from "../lib/icons";
const MARK = { pass: "✓", fail: "✗", unknown: "–" } as const;

/** "3/5": checks passed of those that could be worked out. Hover, focus or tap shows each check with the figures behind it. */
function ChecklistCell({ r, peers }: { r: FundRow; peers?: Record<string, PeerStats> }) {
  const show = useInfoPop();
  const c = r.checklist;
  if (!c) {
    const why = r.optionClass !== "Growth" ? "The checklist is worked out for Growth options." : !r.active ? "This scheme has stopped publishing NAVs." : "Not worked out yet for this scheme.";
    return <span className="mf-na" title={why} aria-label={`No checklist. ${why}`}>—</span>;
  }
  const lines = checklistLines(r, peers);
  const [, plan] = c.peer.split("|");
  const g = {
    key: "checklist", label: `Checklist: ${c.pass} of ${c.of} checks passed`, lines: lines.map((l) => `${MARK[l.state]} ${l.text}`),
    read: `Compared with the active ${plan} plan Growth options of ${categoryShort(r.category)} (both spellings AMFI uses). A dash (–) is a check that could not be worked out; it is not counted.`,
  };
  const label = `Checklist: ${c.pass} of ${c.of} checks passed. ` + lines.map((l) => `${l.state === "pass" ? "Passed" : l.state === "fail" ? "Not passed" : "Not known"}: ${l.text}`).join(" ");
  return (
    <button type="button" className={"mf-chk" + (c.of && c.pass / c.of >= 0.6 ? " hi" : "")} aria-label={label}
      onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)} onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)}
      onClick={(e) => { e.stopPropagation(); show(g, e.currentTarget); }}>
      <span className="mf-chk-n"><b>{c.pass}</b>/{c.of}</span>{/* task #430: the figure only (five marks sat beside it); each check is in the box on hover, focus or tap */}
    </button>
  );
}

/** Task #430 (team, 27 Nov 2026: "there is no need of write up in this we just need the numbers to show nothing else and this is applicable for all the
 *  columns"): every cell shows its figure only. The words that sat under a figure (a return's band, "Insufficient history", "Growth option's returns
 *  (before payouts)", a fund size's band, a cost level, the score's word) and the thin bars are gone from the cells; each one's words are in that cell's
 *  hover text and its screen-reader label instead, and "How to read this table" explains them. */
const tipOf = (...parts: (string | null | undefined | false)[]) => parts.filter(Boolean).join(". ") || undefined;
type Scale = Partial<Record<ColId, number>>;
type Scores = { map: Map<number | null, ScoreItem>; locked: boolean; loading: boolean };

function cell(c: ColDef, r: FundRow, peers?: Record<string, PeerStats>, scores?: Scores, latest?: string | null) {
  const why = noReturnsText(r.noReturns);
  switch (c.id) {
    case "amc": return shortAmc(r.amc);
    case "category": return <span title={r.category}>{categoryShort(r.category)}</span>;
    case "plan": return r.plan === "Unspecified" ? "—" : r.plan;
    case "option": return r.option || "—";
    // task #656: the day of each NAV under it ("Show ... the date under each NAV in the table"), amber when the fund house has not published the latest
    case "nav": return r.nav == null ? <span className="mf-na" aria-label="No NAV">—</span>
      : <span className="mf-navv"><span title={navFull(r.nav)}>{navText(r.nav)}</span>{r.navDate && <NavDate date={r.navDate} latest={latest} active={r.active} opts={{ day: "numeric", month: "short" }} />}</span>;
    case "navDate": return r.navDate ? <NavDate as="span" date={r.navDate} latest={latest} active={r.active} /> : "—";
    case "change": return <span className="mf-rf"><Fig v={r.change} why={r.active ? "No previous NAV: it is not on file yet." : tipOf("Stopped", why)} /></span>;
    case "r1y": case "r3y": case "r5y": {
      const years = c.id === "r1y" ? 1 : c.id === "r3y" ? 3 : 5;
      const own = r[c.id] ?? null;
      const g = own == null ? growthFigure(r, c.id) : null;   // task #281: an IDCW row shows its Growth option's return, labelled; never as its own
      if (g != null && r.growthReturns) {   // task #281: never shown as the IDCW option's own figure: named on hover and to screen readers
        // task #444 (team, 28 Nov 2026: "the boxes have different colour for different filter chosen so uniformity in this aspect is still missing"): the
        // figure looks exactly like a Growth row's (same tinted cell, weight and colour; see tint() below).
        // Task #519 reopened (team, 6 Dec 2026: "G is still present like it was present before"): no small "G" after it on this list either, as on the
        // screener; the hover words, the screen-reader words and the note above the table say whose figure it is.
        return <span className="mf-rf mf-grf" title={`${GROWTH_RETURNS_LABEL}: ${r.growthReturns.name} (${r.plan}, Growth). This option's own NAV change is not shown because payouts would make it wrong.`}>
          <Fig v={g} why="" /><span className="sr-only"> {GROWTH_RETURNS_LABEL}</span></span>;
      }
      const v = own;
      if (v == null && r.retHeld?.includes(c.id)) return <span className="mf-rf"><Fig v={null} why={r.retHeldWhy || "Held back while it is being checked."} /></span>;   // task #656 (F)
      const band = returnBand(c.id, v);
      return <span className="mf-rf" title={v == null ? undefined : tipOf(band && `Band: ${band.label} (a screening band, not a performance standard; compare a fund with its own category)`)}>
        <Fig v={v} why={tipOf(shortWhy(r.noReturns, "Insufficient history"), why || `Younger than ${years} year${years > 1 ? "s" : ""}, or no NAV near the start date.`)} /></span>;
    }
    case "aum": {
      if (r.aum == null) return <span className="mf-na" title="Fund size is not in AMFI's latest quarterly AUM report or the fund house's month-end portfolio file loaded." aria-label="No fund size">—</span>;
      const when = r.aumAsOf ? dateIN(r.aumAsOf, { month: "short", year: "numeric" }) : "";
      const src = r.aumKind === "m" ? `Net assets at the end of ${when}, all plans together (fund house's portfolio file)` : `Average for the quarter to ${when}, all plans together (AMFI)`;
      const size = aumBucket(r.aum);
      // task #636: the AUM watch's red dot moved from here to beside the fund's name
      return <span className="mf-aum" title={tipOf(src, size && `Size: ${size.label} (${size.range}); size says how big the fund is, not how good it is`)}>{aumText(r.aum)}</span>;
    }
    case "ter": return r.ter == null
      ? <span className="mf-na" title="Not published yet: this plan is not in AMFI's latest expense ratio (TER) file or the fund house's TER page." aria-label="No expense ratio">—</span>
      : (() => {
        const cost = costLevel(r.ter, r.checklist ? peers?.[r.checklist.peer]?.ter : null);
        return <span className="mf-aum" title={tipOf(`Total expense ratio of the ${r.plan} plan, percent a year${r.terDate ? `, as of ${dateIN(r.terDate)}` : ""} (AMFI)`,
          cost && `${cost.label} for category: against the median of the same category and plan (low is 20% or more under it, high is 20% or more over it)`)}>{terText(r.ter)}</span>;
      })();
    case "score": return <ScoreCell item={scores?.map.get(r.code)} locked={!!scores?.locked} loading={!!scores?.loading} etf={isEtfCategory(r.category)} bare why={r.optionClass !== "Growth" ? "Not scored: IDCW and other options show the score of the Growth option of the same plan, and this fund has none scored." : !r.active ? "Not scored: stopped publishing NAVs." : "Not scored yet."} />;
    case "checklist": return <ChecklistCell r={r} peers={peers} />;
  }
}
/** The short visible reason under a dash (the full sentence is in the tooltip and read out by screen readers). */
function shortWhy(code: FundRow["noReturns"], young: string): string {
  switch (code) {
    case "stopped": return "stopped";
    case "idcw": return "IDCW option";
    case "unstated": return "no Growth option";
    case "no_history": return "history loading";
    default: return young;
  }
}

/** Task #426 (team, 27 Nov 2026: "when we slide left to see other columns then all boxes are going into each other"). While the table slides, a column
 *  half under the frozen Scheme column left a strip of its figures beside it ("…7", "…2"). The sideways scroll now stops only where a column starts
 *  right at the frozen column's edge (CSS scroll snap, styles/mf341.css), so no column is ever half hidden. This sets the frozen column's width as the
 *  snap offset (--mf-fz), and pads the end of the scroll box so the last stop is also a column edge (the box can scroll exactly that far).
 *  Exported for the test. */
export function snapPad(starts: number[], max: number): number {
  if (max <= 0) return 0;
  const s = starts.find((x) => x >= max - 1);
  return s == null ? 0 : Math.max(0, Math.ceil(s - max));
}
function useSnapColumns(tref: React.RefObject<HTMLTableElement | null>, rows: unknown, cols: unknown) {
  useEffect(() => {
    const t = tref.current, sc = t?.parentElement;
    if (!t || !sc || typeof ResizeObserver === "undefined") return;
    const fit = () => {
      // task #624 MF-11: the columns outside a group span both header rows, so every column heading is read (not only the last row's), left to right
      const heads = [...t.querySelectorAll<HTMLElement>("thead th[scope=col]")].filter((h) => h.offsetParent !== null).sort((a, b) => a.offsetLeft - b.offsetLeft);   // hidden on a phone: left out
      if (heads.length < 2) return;
      const fz = heads[0].getBoundingClientRect().width;
      sc.style.setProperty("--mf-fz", `${fz}px`);
      sc.style.paddingRight = "0px";
      const starts = heads.slice(1).map((c) => c.offsetLeft - fz).sort((a, b) => a - b);
      const pad = snapPad(starts, sc.scrollWidth - sc.clientWidth);
      if (pad) sc.style.paddingRight = `${pad}px`;
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(t); ro.observe(sc);
    return () => ro.disconnect();
  }, [tref, rows, cols]);   // the columns and the rows decide the widths
}

export function FundTable({ rows, cols, q, onSort, picked, onPick, peers, wish, empty, navLatest, start }: {
  rows: FundRow[]; cols: ColId[]; q: ListQuery; onSort: (s: SortKey) => void; picked: number[]; onPick: (code: number, name?: string) => void; peers?: Record<string, PeerStats>;
  /** Task #375: the Mutual Funds page's wishlist star on each scheme (left out where the table is drawn elsewhere). */
  wish?: { has: (code: number) => boolean; toggle: (code: number, name: string) => void };
  /** Task #481: what to say when there are no rows; the table keeps its column names and its card, and the words sit under the head. */
  empty?: React.ReactNode;
  /** Task #656: the NAV in use (the list's dataDate); a live scheme on an older NAV shows its date in amber. */
  navLatest?: string | null;
  /** Task #656 (layout item 6: "Table at full width, with a # column numbering rows 1, 2, 3"): the rows before this page (page 2 of 50 starts at 51).
   *  Given, each row shows its number in a narrow lane at the left of the frozen Scheme cell, under a "#" heading, so it stays in view while the table slides. */
  start?: number;
}) {
  const defs = COLUMNS.filter((c) => cols.includes(c.id));
  // task #660 part S (29-d4: in the Status "Stopped" view the rows were 130 px tall at 1440, the house, plan and "Stopped publishing" label wrapping
  // to three lines in the Scheme cell): there every row has stopped, as the Status filter and the line above the table say, so the row's label is
  // left out and the Scheme column takes more of the width (the Returns columns are blank for these schemes); the house and plan sit on one line
  const stopView = q.status === "stopped";
  const { has } = useUI();
  const showScore = defs.some((c) => c.id === "score");
  const sq = useScores(rows.map((r) => r.code), has("gold"));   // one batch request for the score column
  const scores: Scores = { map: new Map((sq.data?.items || []).map((i) => [i.code, i])), locked: showScore && (!has("gold") || !!sq.data?.locked), loading: sq.isLoading };
  // the heading row above: neighbouring columns of one group share a heading ("Returns"; task #530: no SIP returns (XIRR) group)
  const runs: { group?: ColDef["group"]; n: number }[] = [];
  for (const c of defs) { const last = runs[runs.length - 1]; if (last && last.group === c.group) last.n++; else runs.push({ group: c.group, n: 1 }); }
  // task #624 MF-37: a row's name for screen readers is its name and plan; where two rows on the page still read the same (AMFI lists some old plans,
  // such as SBI Liquid Fund's two "Regular · Growth" schemes, with nothing else to tell them apart), the scheme code is added so each label is its own
  const baseLabel = (r: FundRow) => `${displayName(r.name)}, ${planWords(r.plan, r.option, r.category)}`;
  const seen = new Map<string, number>(); for (const r of rows) seen.set(baseLabel(r), (seen.get(baseLabel(r)) ?? 0) + 1);
  const rowLabel = (r: FundRow) => (seen.get(baseLabel(r))! > 1 ? `${baseLabel(r)}, scheme ${r.code}` : baseLabel(r));
  const sorted = (key: SortKey | null) => (key && q.sort === key ? (q.dir === "asc" ? "ascending" : "descending") : key ? "none" : undefined);
  const scale: Scale = {};
  // task #444: the figure a cell shows (an IDCW row's 1, 3 and 5-year cells show its Growth option's return), so that cell is tinted like a Growth row's
  const shownFig = (r: FundRow, id: "r1y" | "r3y" | "r5y") => r[id] ?? growthFigure(r, id);
  for (const id of ["r1y", "r3y", "r5y"] as const) scale[id] = Math.max(0, ...rows.map((r) => Math.abs(shownFig(r, id) ?? 0)));
  const tint = (c: ColDef, r: FundRow): React.CSSProperties | undefined => {
    if (c.id !== "r1y" && c.id !== "r3y" && c.id !== "r5y") return undefined;
    const t = tintOf(shownFig(r, c.id), scale[c.id] ?? 0);
    // task #310 G: the share runs through --ui-heat-scale (1 in light, .66 in dark), so green figures on the green tint keep 4.5:1 in dark (were 3.8 to 4.4)
    return t ? ({ "--tint": `color-mix(in srgb, var(${t.tone === "pos" ? "--gain" : "--loss"}) calc(${Math.round(8 + t.k * 22)}% * var(--ui-heat-scale)), transparent)` } as React.CSSProperties) : undefined;
  };
  // task #542 (item 10): the scheme name and the category are left (fp-l); every other column is centred by the site's table style
  const cls = (c: ColDef) => (c.num ? "num" : "txt") + (c.id === "category" ? " fp-l" : "") + (c.group ? ` mf-retcol mf-g-${c.group}` : "") + ` mf-c-${c.id}`;
  // one header cell: the Scheme heading (c null) or a column's; rowSpan 2 when the header has a group row and this column is outside any group
  const head = (c: ColDef | null, rowSpan?: number) => c == null
    ? <th key="scheme" scope="col" rowSpan={rowSpan} className="fp-l" aria-sort={sorted("name")}>{start != null && <span className="mf-rnh" aria-hidden="true">#</span>}<button className="mf-sort" onClick={() => onSort("name")}>Scheme{q.sort === "name" && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button></th>
    : <th key={c.id} scope="col" rowSpan={rowSpan} aria-sort={sorted(c.sort)} className={cls(c)} title={HEAD_TIP[c.id] ? undefined : c.hint}>
        {/* task #660 part S (29-1): on a phone the long names show their short form ("Score", "Expense") on one line; the full name stays in the
            heading for screen readers (only drawn off screen). 29-i1 and 29-i2: the Mutual Fund Score and Checklist columns carry the shared i (hover, focus or tap), not only a hover title */}
        <span className="mf-hw">
          {c.sort && !(c.id === "score" && scores.locked)
            ? <button className="mf-sort" aria-label={c.group ? `${COL_GROUPS[c.group]}, ${c.label}` : undefined} onClick={() => onSort(c.sort!)}>{headLabel(c)}{q.sort === c.sort && <i aria-hidden="true">{q.dir === "asc" ? "▲" : "▼"}</i>}</button>
            : headLabel(c)}
          {HEAD_TIP[c.id] && <Info g={HEAD_TIP[c.id]} />}
        </span>
      </th>;
  // task #310 part E (05-phone.md, fix 6): on a phone the list shows its first 5 schemes and a Show all button; desktop shows every row
  const tref = useRef<HTMLTableElement>(null);
  useSnapColumns(tref, rows, cols);
  const phone = useIsPhone();
  const [all, setAll] = useState(false);
  useEffect(() => { setAll(false); }, [rows]);
  const cut = phone && !all && rows.length > PHONE_ROWS;
  const shown = cut ? rows.slice(0, PHONE_ROWS) : rows;
  const at = new Map(rows.map((r, i) => [r.code, i]));   // task #656: each row's place on the page, for its number (start + place + 1)
  return (
    <>
    <HScroll label="schemes table" className="mf-tw" pinBelow="header.top, .ma-hub, .fbar.fb-min, .fbar.fb-phone" pinWatch="header.top, .ma-hub, .fbar" pinCells>{/* task #341: the header stays in view while the list scrolls down. Task #624 (MF-10): it now follows the
      page under the site's top bar (pinBelow) instead of a 712px inner scroll box, so there is one scroll; the ◀ ▶ buttons and the slider show when the
      columns do not fit (at 1150px only Scheme to NAV fitted and the return columns were cut at the edge with no cue) */}
      <table className={"mf-table" + (stopView ? " mf-stopview" : "")} ref={tref}>
        <caption className="sr-only">Mutual fund schemes. Use the column buttons to sort.</caption>
        <thead>
          {/* task #624 MF-11: the group heading ("Returns") sits only over its own columns; Scheme and every column outside a group span both rows, so
              there is no empty band above them (it read as a broken row while "Returns" was off to the side) */}
          {runs.some((r) => r.group) ? <>
            <tr className="mf-grouprow mf-g2">
              {head(null, 2)}
              {runs.map((r, i, all) => { const start = all.slice(0, i).reduce((n, x) => n + x.n, 0); return r.group
                ? <th key={"g" + i} colSpan={r.n} scope="colgroup" aria-hidden="true" className={`mf-retgrp mf-g-${r.group}`}><span className="mf-retgrp-t">{COL_GROUPS[r.group]}</span></th>
                : defs.slice(start, start + r.n).map((c) => head(c, 2)); })}
            </tr>
            <tr className="mf-sub">{defs.filter((c) => c.group).map((c) => head(c))}</tr>
          </> : <tr>{head(null)}{defs.map((c) => head(c))}</tr>}
        </thead>
        <tbody>
          {shown.map((r) => (
            <tr key={r.code} className={r.active ? "" : "mf-stopped"}>
              <th scope="row" className="mf-name fp-l">
                {/* task #426: the cell stays a table cell (it was display:flex, so it was only as tall as its own text and its row's lines did not meet);
                    the tick, the star and the name sit side by side in this box instead */}
                <span className="mf-namein">
                {start != null && <span className="mf-rn mono">{(start + (at.get(r.code) ?? 0) + 1).toLocaleString("en-IN")}</span>}
                <span className="mf-rowacts">{/* task #375: the compare tick and, under it, the wishlist star */}
                <label className="mf-pickbox" title={picked.includes(r.code) ? "Remove from comparison" : "Add to comparison"}>
                  <input type="checkbox" checked={picked.includes(r.code)} onChange={() => onPick(r.code, `${displayName(r.name)} · ${planWords(r.plan, r.option, r.category)}`)} aria-label={`Compare ${rowLabel(r)}`} />
                </label>
                  {wish && <button type="button" className="mf-wish" aria-pressed={wish.has(r.code)} onClick={() => wish.toggle(r.code, r.name)}
                    aria-label={`${wish.has(r.code) ? "Remove" : "Add"} ${rowLabel(r)}, ${wish.has(r.code) ? "from" : "to"} your wishlist`} title={wish.has(r.code) ? "In your wishlist: press to remove" : "Add to your wishlist"}>
                    <Icon name="star" size={16} /></button>}
                </span>
                <span className="mf-nm">
                  {/* task #304 (the team, 22 Nov 2026): no score chip beside the name: the Mutual Fund Score column already gives it ("2 times score") */}
                  {r.aumWatch /* task #636: the blinking red dot of the AUM watch sits right after the name */
                    ? <span className="mf-awn"><Link to={`/funds/${r.code}`} title={displayName(r.name)}>{displayName(r.name)}</Link><AumDot w={r.aumWatch} /></span>
                    : <Link to={`/funds/${r.code}`} title={displayName(r.name)}>{displayName(r.name)}</Link>}
                  <MetaLine house={shortAmc(r.amc)} plan={r.plan} option={r.option} category={r.category} extra={!r.active && !stopView && <span className="chip ghost">Stopped publishing</span>} />
                  {r.nav != null && <small className="mf-navm">NAV <span className="mono" title={navFull(r.nav)}>{navText(r.nav)}</span>{r.navDate && <> · <NavDate as="span" date={r.navDate} latest={navLatest} active={r.active} opts={{ day: "numeric", month: "short" }} /></>}</small>}
                </span>
                </span>
              </th>
              {defs.map((c) => <td key={c.id} className={cls(c) + (tint(c, r) ? " mf-tinted" : "")} style={tint(c, r)}>{cell(c, r, peers, scores, navLatest)}</td>)}
            </tr>))}
        </tbody>
      </table>
      {rows.length > 0 && defs.some((c) => c.id === "score") && <p className="mf-plannote" data-testid="plan-note">{PLAN_SCORE_NOTE}</p>}{/* task #481: no score note over an empty list */}
    </HScroll>
    {rows.length === 0 && empty && <div className="mf-emptyin" role="status">{empty}</div>}
    {cut && <button type="button" className="ui-btn ui-btn--secondary mf-showall" onClick={() => setAll(true)}>Show all {rows.length} schemes</button>}
    </>
  );
}
