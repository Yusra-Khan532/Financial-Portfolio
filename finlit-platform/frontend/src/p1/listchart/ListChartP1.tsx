// Task #621, pack 08 (Screener List + chart, switch p1_listchart): the Advanced screener's List + chart view with the pack's three changes and nothing else.
// 1. Pointing at a row previews its chart after 90 ms (a fast sweep draws once, at the end); leaving the list returns to the kept company. A click keeps
//    (gold bar, aria-selected); the up and down keys and the chart's arrows move and keep. Touch screens and pens have no hover: a tap keeps and, on a
//    phone, brings the chart into view. Each company's prices are kept for the session (usePrice's `keep`), so a row pointed at again never asks again.
// 2. Names are never cut off: the figure's label sits once in the list header, above the value column; rows show only the value; the company column
//    is at least 150 px and the symbol never shrinks (the industry line ends with … and carries the full name in its title).
// 3. The chart is drawn in a trading-terminal style through the panel's own option (look="terminal"); every other chart on the site is unchanged.
// With the switch off, components/screener/presets/ListChart.tsx draws the live view exactly as before.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChartPanel, type PanelRow } from "../../components/screener/ChartPanel";
import { CoLogo } from "../../components/CoLogo";
import { P1Info } from "../track/Info";
import { RankMark, restLine } from "../../components/screener/presets/RankMark";
import { chartToMark } from "../../components/screener/chartPanelParts";
import { nf, MINUS } from "../../lib/format";
import { industryOf, shownName, signed1 } from "../../lib/screener659p7";
import type { PresetRow } from "../../lib/presets";
import "../p1.css";
import "../track/track.css";      // task #660 (09-s3): the key head's i note
import "./listchart.css";

/** The wait before a pointed-at row draws its chart (the pack: 90 ms, so sweeping across rows does not redraw each one). */
export const PEEK_MS = 90;
/** Whether this screen has a mouse that can point (the pack: `(hover: hover) and (pointer: fine)`); touch screens and pens do not preview. */
export const canPeek = (): boolean => { try { return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(hover: hover) and (pointer: fine)").matches; } catch { return false; } };
const isPhone = (): boolean => { try { return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia("(max-width: 760px)").matches; } catch { return false; } };
const signed = (v: number) => `${signed1(v)}%`;      // task #659 (fault 25): 0.0%, never "+0.0%", as in the table
const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) ? v : null);

export type ListChartProps = {
  rows: PresetRow[]; pick: string | null; onPick: (symbol: string) => void; toPanel: (r: PresetRow) => PanelRow; listDay?: string | null;
  first?: number; count?: number; topCount?: number | null;
  /** task #659 (D20): the screen's own number (the key column), its note and a short second line */
  figure: ListFigure | null;
};
export type ListFigure = { label: string; about?: string; show: (r: PresetRow) => React.ReactNode; line2?: (r: PresetRow) => string | null };

export function P1ListChart({ rows, pick, onPick, toPanel, figure, listDay = null, first = 0, count, topCount }: ListChartProps) {
  const list = useRef<HTMLUListElement>(null), chartBox = useRef<HTMLDivElement>(null), timer = useRef<number | null>(null);
  const [ends, setEnds] = useState<Record<string, string>>({});
  const [peek, setPeek] = useState<string | null>(null), [sheet, setSheet] = useState<string | null>(null);
  const fine = useMemo(canPeek, []);
  const onChartEnd = useCallback((sym: string, day: string) => setEnds((e) => (e[sym] === day ? e : { ...e, [sym]: day })), []);
  const cur = rows.find((r) => r.symbol === pick) ?? rows[0];
  const shown = (peek ? rows.find((r) => r.symbol === peek) : undefined) ?? cur;
  const stop = () => { if (timer.current != null) { window.clearTimeout(timer.current); timer.current = null; } };
  useEffect(() => stop, []);
  const keep = (sym: string, tapped: boolean) => {
    stop(); setPeek(null); onPick(sym);
    if (tapped && !fine && isPhone()) setSheet(sym);       // task #659 (D22): on a phone the list comes first; a tap opens the chart in a sheet
  };
  const step = (dir: 1 | -1) => { const i = rows.findIndex((r) => r.symbol === cur?.symbol), n = rows[i + dir]; if (n) keep(n.symbol, false); };
  const point = (sym: string) => (e: React.PointerEvent) => {
    if (!fine || e.pointerType !== "mouse") return;            // touch and pen: no hover preview
    stop();
    timer.current = window.setTimeout(() => { timer.current = null; setPeek(sym === cur?.symbol ? null : sym); }, PEEK_MS);
  };
  const leave = () => { stop(); setPeek(null); };               // leaving the list returns to the kept company
  useEffect(() => {
    const el = list.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    el?.scrollIntoView?.({ block: "nearest" });
    if (el && list.current?.contains(document.activeElement) && document.activeElement !== el) el.focus({ preventScroll: true });
  }, [cur?.symbol]);
  if (!cur || !shown) return null;
  const gold = rows.some((r) => r.top === true);
  return (
    <div className="p1-root p1lc" data-p1="chart">
      <div className="p1lc-lw">
        <div className={"p1lc-box" + (gold ? " p1m-gold" : "")}>
          {/* task #660 (09-s3): the key head keeps its full name in an i (the head's words stay hidden from screen readers; the i is a real button) */}
          <div className="p1lc-h">
            <span aria-hidden="true">#</span><span className="p1m-co" aria-hidden="true">Company</span>
            <span className="p1m-hr"><span className="p1m-cd" aria-hidden="true">Close · day</span>{figure && <span className="p1m-lab fl-klab"><span data-testid="p1lc-label" aria-hidden="true" title={figure.about}>{figure.label}</span>{figure.about && <P1Info label={figure.label}>{figure.about}</P1Info>}</span>}</span>
          </div>
          <ul ref={list} className="p1lc-list" role="listbox" aria-label="Companies on this screen" onPointerLeave={leave}>
            {rows.map((r, i) => {
              const on = r.symbol === cur.symbol, price = num(r.price), chg = num(r.ret_1d), mark = chartToMark(ends[r.symbol], listDay);
              const top = r.top === true, rank = typeof r.rank === "number" ? r.rank : first + i + 1;
              const rest = !top && i > 0 && rows.slice(0, i).every((x) => x.top === true);
              const sector = industryOf(r);       // task #659 (fault 42): the industry the Industry filter names
              const cls = ["p1lc-row", on && "p1m-on", peek === r.symbol && "p1m-peek", rest && "p1m-rest"].filter(Boolean).join(" ");
              return (
                <li key={r.symbol} role="option" aria-selected={on} className={cls} data-sym={r.symbol} data-sep={rest ? restLine(topCount ?? i, count ?? rows.length) : undefined}
                  onClick={() => keep(r.symbol, true)} onPointerEnter={point(r.symbol)}
                  onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); keep(r.symbol, false); } }} tabIndex={on ? 0 : -1}>
                  <RankMark rank={rank} top={top} />
                  <CoLogo symbol={r.symbol} name={r.name} size={30} />
                  <span className="p1m-nm"><b title={r.symbol}>{shownName(r)}</b>{sector && <small title={sector}>{sector}</small>}</span>
                  <span className="p1m-px">{price != null ? nf(price, 2) : MINUS}
                    {chg != null && <small className={chg >= 0 ? "p1m-up" : "p1m-dn"}>{signed(chg)}</small>}
                    {chg == null && typeof r.ret_1d_note === "string" && <small title={r.ret_1d_note} aria-label={`Day change not shown: ${r.ret_1d_note}`}>{MINUS}</small>}</span>
                  {figure && <span className="p1m-sc"><span className="p1-sr">{figure.label}: </span>{figure.show(r)}{(() => { const t = figure.line2?.(r); return t ? <small className="fl-k2">{t}</small> : null; })()}</span>}
                  {mark && <span className="p1m-mk"><span>{mark}</span></span>}
                </li>);
            })}
          </ul>
        </div>
        <p className="p1lc-tip"><span className="p1lc-tip-h">Point at a company to preview its chart; click to keep it. ↑ ↓ move through the list.</span>
          <span className="p1lc-tip-t">Tap a company to show its chart. ↑ ↓ beside the chart move through the list.</span></p>
      </div>
      <div className="p1lc-cw" ref={chartBox}>
        <ChartPanel key={shown.symbol} row={toPanel(shown)} onClose={() => undefined} onStep={step} inline onChartEnd={onChartEnd} look="terminal" />
      </div>
      {sheet && (() => { const r = rows.find((x) => x.symbol === sheet); if (!r) return null;
        const go = (dir: 1 | -1) => { const i = rows.findIndex((x) => x.symbol === sheet), n = rows[i + dir]; if (n) { onPick(n.symbol); setSheet(n.symbol); } };
        return <ChartPanel key={"sheet-" + r.symbol} row={toPanel(r)} onClose={() => setSheet(null)} onStep={go} />; })()}
    </div>);
}
