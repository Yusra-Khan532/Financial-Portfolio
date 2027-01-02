import { ScreenerFrame, SortTh, GroupRow } from "../components/screener/ScreenerFrame";
import { ADVANCED_DESC } from "../components/screener/ScreenerHead";
import { HowDialog } from "../components/screener/controls";
import { AdvFilterBar } from "../components/screener/AdvFilterBar";
import { PrismPart, PrismScore, PrismTrend } from "../components/screener/cells";
import { AdvancedUpgrade } from "../components/screener/AdvancedUpgrade";
import { useScreener } from "../components/screener/useScreener";
import { ColumnsMenu, PRICE_COL_COUNT, PriceCells, PriceHeads, usePriceColumns } from "../components/screener/PriceColumns";
import { ScreensStrip, closeDay } from "../components/screener/presets/ScreensStrip";
import { GroupTip, PRISM_TIP } from "../components/screener/GroupTip";
import { PresetPage } from "../components/screener/presets/PresetPage";
import { useOpenFirstList, usePresetRoute } from "../components/screener/presets/usePresetRoute";
import { useSearchParams } from "react-router";
import { useEffect, useRef } from "react";
import { useAuthMaybe } from "../lib/auth";
import { LoadingRows } from "../components/screener/presets/LoadingRows";
import { useDocTitle } from "../lib/title";
import { useFeature } from "../lib/features";
import { useUI } from "../lib/ui";
import { dateIN, MINUS } from "../lib/format";
import { closeDayOf, screenerDateLine, useScreenerDates } from "../lib/proscreen";
import { LABEL_WORD as LEAD_WORD } from "../lib/leadership";
import { CAPS, CAP_RANGE, TECH_BANDS, industryOf, nsePath, type Item } from "../lib/scoreScreen";

/** SPEC §4 / task #504 (file 45, S6): the company's NSE industry (one of 59) for the second line of its cell ("Name · Industry"), with macro sector › sector ›
 *  industry on hover. The size is in the Market cap column. A company NSE does not classify (listed only on the BSE, say) keeps its own sector label. */
function coLine(r: Item): { industry: string; path?: string | null } {
  const ind = industryOf(r);
  return ind ? { industry: ind, path: nsePath(r) } : { industry: r.sector || "Sector not listed" };
}
import { EXPLAIN, PRISM_PARTS, coverageLine } from "../lib/scorePrism";
import "../styles/scorescreen.css";
import "../styles/sx45.css";
import { afterDot } from "../lib/dots";

/** Advanced stock screener (Gold only): the whole company universe with the FinLit Prism rating, its four parts and its two technical views.
 *  Informational; not a recommendation. Plans below Gold get the upgrade page and never request the universe. */
/** The page's one status line. Task #542, item 18 (M18): it starts with the screener family's line, the same on all three pages ("Prism scores 5 Dec 2026 ·
 *  prices of the 4 Dec close", lib/proscreen screenerDateLine). Task #504 (file 45, S9): the trend views and the ready-made lists are built after a close; a
 *  close that differs from the prices' is named after it ("… · trend views from the 2 Dec close · ready-made lists from the 1 Dec close"), so each date is
 *  said once, with what it is. */
export function headerDateLine(family: string | null, pricesAt: string | null | undefined, techAsOf: string | null | undefined, screensAsOf: string | null | undefined): string | null {
  const price = closeDayOf(pricesAt), tech = closeDay(techAsOf), lists = closeDay(screensAsOf);
  const later = (d: string | null) => (d && d !== price ? d : null);
  const closes = later(tech) && tech === lists ? [`trend views and ready-made lists from the ${tech} close`]
    : [later(tech) && `trend views from the ${tech} close`, later(lists) && `ready-made lists from the ${lists} close`];
  return [family, ...closes].filter(Boolean).map(afterDot).join(" · ") || null;
}

export function AdvancedScoreScreener() {
  const { has } = useUI();
  const auth = useAuthMaybe();
  useDocTitle("Advanced stock screener", "Every listed company with its Prism Fundamental score: the four financial-health parts and the short-term and long-term technical views. Gold plan.");
  // task #659 (fault 16): until the account answers, the page does not know the plan: a loading state, never "Unlock with Gold" to a Gold or Platinum member
  if (auth && auth.ready === false) return <PlanWait />;
  return has("gold") ? <Advanced /> : <AdvancedUpgrade />;
}

/** Task #659 (fault 16): the page while the member's plan is not known yet. */
export function PlanWait() {
  return <div className="wrap scr-wrap sx-root" style={{ paddingTop: 22 }}><div className="fl-planwait" role="status" aria-live="polite"><LoadingRows label="Checking your plan" /></div></div>;
}

/** Task #659 (fault 15): the ready-made list opens at once. The list named in the address (or the one the bare address opens) is asked for together
 *  with the menu of screens, and the whole-market table is only read when the page shows it (?all=1, Back to all filters, Clear screen). */
function Advanced() {
  const route = usePresetRoute();   // the prebuilt screen in the address (?preset=...)
  const [params, setParams] = useSearchParams();
  const wasAll = useRef(false);
  const bare = [...params.keys()].length === 0;   // only the bare address waits for its first list; ?all=1 and the filters' own addresses show every company
  // the whole-market table's own Clear all empties the address: it stays on every company (?all=1), it does not jump to the first list
  const keepAll = bare && wasAll.current;
  useOpenFirstList(route, !keepAll);
  useEffect(() => { if (keepAll) setParams((prev) => { const n = new URLSearchParams(prev); n.set("all", "1"); return n; }, { replace: true }); }, [keepAll, setParams]);
  const all = !route.id && (keepAll || !bare || route.list.isError || (!route.list.isLoading && route.groups.length === 0));
  wasAll.current = all;
  return all ? <AdvancedAll route={route} /> : <PresetPage route={route} />;
}

function AdvancedAll({ route }: { route: ReturnType<typeof usePresetRoute> }) {
  const s = useScreener("advanced");
  const [priceCols, setPriceCols] = usePriceColumns();
  const { cover, prismAsOf, techAsOf } = s;
  const oneLine = useFeature("p1_track");   // task #621 (pack 01): one line per group in the ready-made screens
  const dates = useScreenerDates();   // task #542 (item 18): the screener family's one date line

  const dateLine = headerDateLine(screenerDateLine(dates.data?.prismAsOf, dates.data?.pricesAt), dates.data?.pricesAt, techAsOf, route.list.data?.asOf);


  return (
    <ScreenerFrame s={s} splitKey="score-adv" eyebrow="Advanced stock screener" title="Advanced stock screener" sideLabel="Advanced stock screener filters" errorTitle="The advanced stock screener is unavailable right now"
      intro={ADVANCED_DESC}
      dateLine={dateLine} howTitle="How FinLit Prism works" columnsMenu={<ColumnsMenu on={priceCols} set={setPriceCols} />}
      leadTag={(r) => r.lead ? <span className={"sxl-tag " + r.lead} title={`${LEAD_WORD[r.lead]} among its peers on 52-week price performance${r.lead_line ? ` (${r.lead_line})` : ""}. Describes past price performance only.`}>{LEAD_WORD[r.lead]}</span> : null}
      tier="gold" sortChoices={[{ key: "prism_final", label: "Prism Fundamental" }, ...PRISM_PARTS.map((x) => ({ key: x.col, label: x.label })), { key: "prism_st_score", label: "Short term" }, { key: "prism_lt_score", label: "Long term" }]}
      presets={null} screens={<ScreensStrip route={route} oneLine={oneLine} />}
      filters={null} topFilters={<AdvFilterBar s={s} />} coLine={coLine}
      tiles={[]}
      groupHead={<GroupRow groups={[
        // task #504 (file 45, S17): FinLit Prism is the score with its 4 fundamental and 2 technical pillars: one group. Task #555 (A3): no date, no second
        // row of parts; the group's (i) says what it holds
        { g: "prism", n: 7, label: "FinLit Prism", own: true, info: <GroupTip name="FinLit Prism" text={PRISM_TIP} /> },
        ...(priceCols ? [{ g: "range", n: PRICE_COL_COUNT, label: "52 weeks & returns" }] : [])]} />}
      columnHeads={<>
        {/* task #555 (A4): "Prism Fundamental", built from the 4 pillars beside it (one gold-bracketed set) */}
        <SortTh s={s} k="prism_final" label="Prism Fundamental" cls="pzs-h fl-pf fl-gs" title={EXPLAIN.prism} after={<small className="fl-from">from the 4 pillars <span aria-hidden="true">→</span></small>} />
        {PRISM_PARTS.map((x, i) => <SortTh key={x.col} s={s} k={x.col} label={x.label} short={x.label.split(" & ")[0]} of="Prism" cls={"ss-ph fl-pil" + (i === 0 ? " fl-pil-a" : "") + (i === PRISM_PARTS.length - 1 ? " fl-pil-z" : "")} title={"Prism " + x.label + ": " + x.say} />)}
        <SortTh s={s} k="prism_st_score" label="Short term" of="Technical" cls="ss-ph sxp-tr1 fl-ss" title="Prism's short-term price-trend reading" />
        <SortTh s={s} k="prism_lt_score" label="Long term" of="Technical" cls="ss-ph" title="Prism's long-term price-trend reading" />
        {priceCols && <PriceHeads s={s} />}
      </>}
      colSpan={12 + (priceCols ? PRICE_COL_COUNT : 0)}
      cells={(r) => <>
        <td className="pzs-c fl-gs"><PrismScore r={r} gold /></td>
        {PRISM_PARTS.map((x) => <td key={x.col} className="ss-pc"><PrismPart r={r} v={r[x.col]} gold /></td>)}
        <td className="sxp-tr1 fl-ss fl-trc"><PrismTrend r={r} score={r.prism_st_score} gold col="st" /></td><td className="fl-trc"><PrismTrend r={r} score={r.prism_lt_score} gold col="lt" /></td>
        {priceCols && <PriceCells r={r} />}
      </>}
      plain="A screen narrows a long list. FinLit Prism describes financial health and price trend from filings and prices; it is not a recommendation. Open a company's Prism page to see why a rating looks the way it does."
      how={<HowDialog title="How FinLit Prism works" onClose={() => s.setHow(false)}>
        <p><b>What FinLit Prism means.</b> {EXPLAIN.prism} <b>Technical views.</b> {EXPLAIN.technical}</p>
        {cover && cover.total > 0 && <p>{coverageLine(cover)}</p>}
        <p>Every Prism figure runs from 0 to 100 (the technical views from {MINUS}100 to +100) and is worked out from a company's filed statements and its prices.</p>
        <dl>
          <dt>FinLit Prism</dt><dd>{EXPLAIN.prism} {prismAsOf ? <>Newest ratings were calculated on {dateIN(prismAsOf)}.</> : null}{techAsOf ? <> Technical columns use prices up to {dateIN(techAsOf)}.</> : null}</dd>
          <dt>Prism parts</dt><dd>{PRISM_PARTS.map((x) => `${x.label}: ${x.say}`).join(" ")} Each part is 0 to 100 and higher is better; a high Safety index means lower risk.</dd>
          <dt>Technical views</dt><dd>{EXPLAIN.technical} The filter bands are the ones on the Prism card: {TECH_BANDS.pos.label}, {TECH_BANDS.neutral.label} and {TECH_BANDS.neg.label}. A strong uptrend counts as {TECH_BANDS.pos.label} and a strong downtrend as {TECH_BANDS.neg.label}.</dd>
          <dt>Not rated yet</dt><dd>Prism Fundamental scores are calculated about 30 seconds each from the provider's data, so they are added in steps: first for companies with a full report, then a few hundred more companies every night, largest first. A company without one shows "Not rated yet" and a Rate now link to its Prism page, which starts the calculation when opened. "Not rated" means Prism looked and the filed data was not enough.</dd>
          <dt>Size</dt><dd>By market value, one scale for the whole site: {CAPS.map((c) => `${c} cap ${CAP_RANGE[c].charAt(0).toLowerCase()}${CAP_RANGE[c].slice(1)}`).join(", ")}. A company with no market value has no size.</dd>
          <dt>Macro sector, sector and industry</dt><dd>NSE's own classification: 12 macro sectors, 22 sectors and 59 industries. The three lists are linked: picking a macro sector narrows the sectors and industries offered. Inside one list, ticking more than one shows any of them; across lists, a company must match each. A company NSE does not classify (listed only on the BSE, for example) is left out while any of the three is set.</dd>
          <dt>Prism Fundamental score filter</dt><dd>Rating words follow the Prism Fundamental score, from Strong down to Poor, and Not rated without a score. Score ranges run 0 to 100 (an empty box means no limit). The technical views use five words: Strong uptrend, Uptrend, Sideways, Downtrend and Strong downtrend.</dd>
          <dt>Leader, In line, Laggard</dt><dd>After a company's name: where its 52-week price performance ranks among its peers, from the weekly peer ranking. It describes past price performance only.</dd>
          <dt>Missing data</dt><dd>A dash means the figure is not available (not rated yet, or not enough data). It never counts as a pass and is never treated as zero.</dd>
        </dl>
      </HowDialog>} />
  );
}
