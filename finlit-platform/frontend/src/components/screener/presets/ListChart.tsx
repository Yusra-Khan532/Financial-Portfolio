// Task #325 (developer file 25, section 1 row 2): List + chart, the default view of a screen. The companies on the left, the chart of the picked one on the
// right, open without covering anything; picking a row changes the chart, and the up and down arrows move the pick. The list keeps its scroll position.
// Task #394 (developer file 37, C11): a row whose chart ends before the list's day gets a mark on its own line under it ("Chart to 20 Nov"), spanning the
// name, price and level columns, so nothing in the row moves. The chart's last candle is the price answer's (told by the panel once it has it); the list's
// day is the screen's asOf. A row says nothing until its chart is known, and nothing when its chart reaches the list's day.
import { useCallback, useEffect, useRef, useState } from "react";
import { ChartPanel, type PanelRow } from "../ChartPanel";
import { CoLogo } from "../../CoLogo";
import { nf, MINUS } from "../../../lib/format";
import { signed1, industryOf, shownName } from "../../../lib/screener659p7";
import type { PresetRow } from "../../../lib/presets";
import { chartToMark } from "../chartPanelParts";
import { RankMark, restLine } from "./RankMark";
import { useFeature } from "../../../lib/features";
import { P1ListChart, type ListFigure } from "../../../p1/listchart/ListChartP1";

const signed = (v: number) => `${signed1(v, 1)}%`;      // task #659, point 13: never "+0.0%"
const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** Task #621, pack 08: with the p1_listchart switch on, the view with hover previews, the label in the header and the terminal-style chart
 *  (p1/listchart/ListChartP1.tsx); with it off, the live view below, unchanged. */
export function ListChart(props: Parameters<typeof ListChartLive>[0]) {
  return useFeature("p1_listchart") ? <P1ListChart {...props} /> : <ListChartLive {...props} />;
}

function ListChartLive({ rows, pick, onPick, toPanel, figure, listDay = null, first = 0, count, topCount }: {
  /** task #504 (S13): the page's offset (page 2 starts at 26), the screen's count and how many lead it (a Top 10 screen) */ first?: number; count?: number; topCount?: number | null;
  rows: PresetRow[]; pick: string | null; onPick: (symbol: string) => void; toPanel: (r: PresetRow) => PanelRow; /** the list's day (the screen's asOf) */ listDay?: string | null;
  /** the screen's own number (task #659, D20: the key column, its note and a short second line) */ figure: ListFigure | null }) {
  const list = useRef<HTMLUListElement>(null), [sheet, setSheet] = useState<string | null>(null);
  const tap = (sym: string) => { onPick(sym); if (phoneWidth()) setSheet(sym); };     // task #659 (D22): on a phone the list comes first; a tap opens the chart in a sheet
  const [ends, setEnds] = useState<Record<string, string>>({});
  const onChartEnd = useCallback((sym: string, day: string) => setEnds((e) => (e[sym] === day ? e : { ...e, [sym]: day })), []);
  const cur = rows.find((r) => r.symbol === pick) ?? rows[0];
  const step = (dir: 1 | -1) => { const i = rows.findIndex((r) => r.symbol === cur?.symbol), n = rows[i + dir]; if (n) onPick(n.symbol); };
  useEffect(() => {
    const el = list.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    el?.scrollIntoView?.({ block: "nearest" });
    // task #394 (live check 25 Nov): when focus is in the list, it moves with the selection, so the row stepped away from keeps no focus ring (two rows looked picked)
    if (el && list.current?.contains(document.activeElement) && document.activeElement !== el) el.focus({ preventScroll: true });
  }, [cur?.symbol]);
  if (!cur) return null;
  return (
    <div className="psx-lc">
      <ul ref={list} className="psx-lc-list" role="listbox" aria-label="Companies on this screen">
        {rows.map((r, i) => {
          const on = r.symbol === cur.symbol, price = num(r.price), chg = num(r.ret_1d), mark = chartToMark(ends[r.symbol], listDay);
          // task #504 (S13): the Table's rank; the first row after an unbroken run of top rows carries the line "Top 10 above · the other 24 that pass"
          const top = r.top === true, rank = typeof r.rank === "number" ? r.rank : first + i + 1;
          const rest = !top && i > 0 && rows.slice(0, i).every((x) => x.top === true);
          const cls = [on && "is-on", top && "is-top", rest && "psx-lc-rest"].filter(Boolean).join(" ") || undefined;
          return (
            <li key={r.symbol} role="option" aria-selected={on} className={cls} onClick={() => tap(r.symbol)} data-sep={rest ? restLine(topCount ?? i, count ?? rows.length) : undefined}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPick(r.symbol); } }} tabIndex={on ? 0 : -1}>
              <RankMark rank={rank} top={top} />
              <CoLogo symbol={r.symbol} name={r.name} size={22} />
              <span className="psx-lc-n"><b title={r.symbol}>{shownName(r)}</b><small>{industryOf(r)}</small></span>
              <span className="psx-lc-p">{price != null ? nf(price, 2) : MINUS}{chg != null && <small className={chg >= 0 ? "up" : "down"}>{signed(chg)}</small>}{chg == null && typeof r.ret_1d_note === "string" && <small title={r.ret_1d_note} aria-label={`Day change not shown: ${r.ret_1d_note}`}>{MINUS}</small>}</span>   {/* task #394: a blank day change says why */}
              {figure && <span className="psx-lc-f"><small title={figure.about}>{figure.label}</small>{figure.show(r)}{(() => { const t = figure.line2?.(r); return t ? <small className="fl-k2">{t}</small> : null; })()}</span>}
              {mark && <span className="psx-lc-mk"><span>{mark}</span></span>}
            </li>);
        })}
      </ul>
      <ChartPanel key={cur.symbol} row={toPanel(cur)} onClose={() => undefined} onStep={step} inline onChartEnd={onChartEnd} />
      {sheet && (() => { const r = rows.find((x) => x.symbol === sheet); if (!r) return null;
        const go = (dir: 1 | -1) => { const i = rows.findIndex((x) => x.symbol === sheet), n = rows[i + dir]; if (n) { onPick(n.symbol); setSheet(n.symbol); } };
        return <ChartPanel key={"sheet-" + r.symbol} row={toPanel(r)} onClose={() => setSheet(null)} onStep={go} />; })()}
    </div>);
}

/** A phone-width screen (the list + chart stacks below 760 px). */
export const phoneWidth = (): boolean => { try { return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(max-width: 760px)").matches; } catch { return false; } };
