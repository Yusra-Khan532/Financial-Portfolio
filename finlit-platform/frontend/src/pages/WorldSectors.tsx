// Sector heat from world events and the analog explorer (/world/sectors; Global Desk Part 17, docs/WORLD.md D93-D96, task #642).
// Heat map: NSE's 22 sectors (rows, in NSE's order, grouped by macro sector) against the world drivers active in the window (columns, in the
// driver library's order); a cell exists where a channel rule links the driver to the sector, its shade is the intensity (coverage plus the size
// of the market move, never a direction), its channel and stories show on hover, focus or tap, and selecting it opens the Global Desk on exactly
// its stories. Sector Pulse's breadth sits beside each sector (or a dash and the reason). A table view gives the same figures as text.
// Analog explorer: one of Part 14b's eight triggers, each FinLit sector against the Nifty 500 after its past episodes, GDELT coverage beside the
// episodes, and the event studies. Behind the world_desk switch, then the Gold tier like Sector Pulse. Data: lib/worldSectors.ts. Styles:
// styles/world-sectors.css (classes wsh-).
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { SectorLocked } from "../components/sectors/SectorGoldOnly";
import { useSectorsOpen } from "../lib/sectorAccess";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import {
  ANALOG_LINE, CHOKEPOINT_NOTE, CLOSED_LINE, COVERAGE_TITLE, EVENTS_LINE, EVENTS_TITLE, HOVER_HINT, LOCK_POINTS, NOT_A_FORECAST, PAGE_LINE, PAGE_TITLE,
  SMALL_N, TABLE_NOTE, TAP_HINT, UNLINKED, WINDOWS, WINDOW_TEXT, analogRows, cellText, day, isLinked, moveText, pct, share, useAnalogs, useEvents,
  useSectorHeat, type AnalogRow, type HeatColumn, type HeatRow, type HeatWindow, type LinkedCell, type SectorHeat, type Trigger,
} from "../lib/worldSectors";
import "../styles/world-sectors.css";
import { withFixed } from "../lib/pageDisclaimer";
import { AskWorldButton } from "../components/world/AskWorld";   // Global Desk Part 20 (task #649)

const LINKS = ["/sectors", "/sectors/rotation"];
/** The page header's one line (the founder's rule for the Global Desk pages: never cut by the header's two-line clamp at 390 px). The longer
 *  PAGE_LINE is the document description only, so the top of the page never says the same thing twice. */
export const SECTORS_HEAD = "Which Indian sectors today's world drivers touch, and what past episodes show.";

function LockExample() {
  return (<>
    <p className="faint">Layout only. Example cells with no real sector, driver or figure.</p>
    <div className="tw"><table><thead><tr><th scope="col" className="fp-l">Sector</th><th scope="col">Stocks rising</th><th scope="col">Driver A</th><th scope="col">Driver B</th></tr></thead>
      <tbody>{["A", "B", "C", "D"].map((n) => <tr key={n}><th scope="row" className="fp-l">Example sector {n}</th><td>—</td><td>—</td><td>—</td></tr>)}</tbody></table></div>
  </>);
}

const Locked = () => <SectorLocked title={PAGE_TITLE} description={SECTORS_HEAD} points={LOCK_POINTS} example={<LockExample />} links={LINKS} />;

function Closed() {
  return (
    <div className="wrap wsh">
      <PageHeader plan="gold" title={PAGE_TITLE} eyebrow="Global Desk" description={SECTORS_HEAD} links={LINKS} learn={false} />
      <section className="card wsh-closed" data-testid="wsh-closed"><h2>The Global Desk is not open yet</h2><p>{CLOSED_LINE}</p>
        <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>
    </div>
  );
}

export function WorldSectorsPage() {
  useDocTitle(PAGE_TITLE, PAGE_LINE);
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "analogs" ? "analogs" : "heat";
  const win: HeatWindow = params.get("window") === "7d" ? "7d" : "24h";
  const status = useWorldStatus();
  const sectorsOpen = useSectorsOpen();
  const deskOpen = status.isError || !!status.data?.desk;
  const heat = useSectorHeat(deskOpen && sectorsOpen && tab === "heat", win);
  const set = (patch: Record<string, string>) => {
    const n = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setParams(n, { replace: true });
  };
  const code = heat.error?.body?.status;
  if ((status.data && !status.data.desk) || code === "desk_closed") return <Closed />;
  if (!sectorsOpen || code === "plan_required") return <Locked />;

  return (
    <div className="wrap wsh">
      <PageHeader plan="gold" title={PAGE_TITLE} eyebrow="Global Desk" description={SECTORS_HEAD} links={LINKS} learn={false} />
      {status.data?.adminOnly && <p className="wsh-admin" role="note">Administrators only: members see this page once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      <p className="wak-at"><AskWorldButton kind="heat" id={tab} label="Sector heat" page={tab === "analogs" ? "/world/sectors?tab=analogs" : "/world/sectors"} text="Ask FinLit AI about sector heat" /></p>{/* Part 20 */}
      <div className="wsh-tabs" role="tablist" aria-label="Sector heat views">
        <button type="button" role="tab" id="wsh-t-heat" aria-controls="wsh-p" aria-selected={tab === "heat"} onClick={() => set({ tab: "" })}>Heat map</button>
        <button type="button" role="tab" id="wsh-t-analogs" aria-controls="wsh-p" aria-selected={tab === "analogs"} onClick={() => set({ tab: "analogs" })}>Analog explorer</button>
      </div>
      <div id="wsh-p" role="tabpanel" aria-labelledby={tab === "heat" ? "wsh-t-heat" : "wsh-t-analogs"} className="wsh-panel">
        {tab === "heat"
          ? (status.isLoading || heat.isLoading ? <div className="skeleton wsh-skel" />
            : heat.isError || !heat.data ? <div className="formerr" role="alert">Sector heat could not be loaded. Please try again shortly.</div>
            : <Heat v={heat.data} win={win} view={params.get("view") === "table" ? "table" : "map"} set={set} />)
          : <Explorer on={deskOpen} params={params} set={set} />}
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the heat map
type Tip = { r: number; c: number; rect: { left: number; top: number; bottom: number; right: number }; pinned: boolean };

function Heat({ v, win, view, set }: { v: SectorHeat; win: HeatWindow; view: "map" | "table"; set: (p: Record<string, string>) => void }) {
  const cols = v.columns;
  return (
    <section className="wsh-heat" aria-labelledby="wsh-heat-h">
      <h2 id="wsh-heat-h" className="sr-only">{v.title}</h2>
      <div className="wsh-bar">
        <span className="wsh-label">{NOT_A_FORECAST}</span>
        <div className="seg wsh-seg" role="group" aria-label="Time window">
          {WINDOWS.map((w) => <button key={w.id} type="button" aria-pressed={win === w.id} onClick={() => set({ window: w.id === "24h" ? "" : w.id })}>{w.label}</button>)}
        </div>
        <div className="seg wsh-seg" role="group" aria-label="Show as">
          <button type="button" aria-pressed={view === "map"} onClick={() => set({ view: "" })}>Map</button>
          <button type="button" aria-pressed={view === "table"} onClick={() => set({ view: "table" })}>Table</button>
        </div>
        <p className="wsh-asof">As of {v.asOfIst} IST · {v.counts.drivers} {v.counts.drivers === 1 ? "driver" : "drivers"} · {v.counts.stories} {v.counts.stories === 1 ? "story" : "stories"}</p>
      </div>
      <p className="wsh-line">{v.line}</p>
      {v.empty && <p className="wsh-empty" role="status">{v.empty}</p>}
      {v.breadthWhy && <p className="wsh-note"><b>{v.breadthLabel}:</b> {v.breadthWhy}</p>}
      {view === "table" ? <HeatTable v={v} /> : <Grid v={v} cols={cols} />}
      <Legend v={v} />
      {cols.length > 0 && <Drivers v={v} />}
      <details className="wsh-method"><summary>How the map is made</summary><ul>{v.method.map((m) => <li key={m}>{m}</li>)}</ul>
        <p>{v.breadthLine}</p>{v.factorSnapshot && <p>Factor statistics as of {day(v.factorSnapshot.asOf)}.</p>}</details>
      <p className="wsh-disc">{withFixed(v.disclaimer)}</p>
    </section>
  );
}

function useCoarse(): boolean {
  const [coarse, setCoarse] = useState(false);
  useEffect(() => {
    const m = typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia("(hover: none)") : null;
    if (!m) return;
    setCoarse(m.matches);
    const on = (e: MediaQueryListEvent) => setCoarse(e.matches);
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, []);
  return coarse;
}

function Grid({ v, cols }: { v: SectorHeat; cols: HeatColumn[] }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const coarse = useCoarse();
  const close = useCallback(() => setTip(null), []);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [close]);
  const groups = useMemo(() => {
    const out: { macro: string; rows: { row: HeatRow; i: number }[] }[] = [];
    v.rows.forEach((row, i) => {
      const last = out[out.length - 1];
      if (last && last.macro === row.macro) last.rows.push({ row, i }); else out.push({ macro: row.macro, rows: [{ row, i }] });
    });
    return out;
  }, [v.rows]);
  const show = (r: number, c: number, el: HTMLElement, pinned: boolean) => {
    const b = el.getBoundingClientRect();
    setTip({ r, c, rect: { left: b.left, top: b.top, bottom: b.bottom, right: b.right }, pinned });
  };
  return (
    <div className="wsh-gridbox">
      <p className="wsh-hint">{coarse ? TAP_HINT : HOVER_HINT}</p>
      <div className="wsh-scroll" role="region" aria-label="Sector heat map (scrolls sideways)" tabIndex={0} onScroll={() => setTip((t) => (t && !t.pinned ? null : t))}>
        <table className="wsh-grid" data-testid="wsh-grid">
          <caption className="sr-only">{`${v.title}, ${v.windowLabel.toLowerCase()}. ${NOT_A_FORECAST}. Rows: NSE sectors; columns: world drivers; each cell's intensity from 0 to 100.`}</caption>
          <thead>
            <tr>
              <th scope="col" className="wsh-sec fp-l">Sector</th>
              <th scope="col" className="wsh-br" title={v.breadthLine}>{v.breadthLabel}</th>
              {cols.map((c) => (
                <th scope="col" key={c.code} className="wsh-col">
                  <Link to={c.href}>{c.name}</Link>
                  <small>{c.stories} {c.stories === 1 ? "story" : "stories"}</small>
                  {c.factor?.size != null && c.factor.fresh && <small>Move {c.factor.size.toFixed(1)}× usual</small>}
                </th>))}
            </tr>
          </thead>
          <tbody>
            {groups.map((g) => (
              <Fragment key={g.macro}>
                <tr className="wsh-macro"><th scope="rowgroup" colSpan={2} className="wsh-sec fp-l">{g.macro}</th>{cols.length > 0 && <td colSpan={cols.length} aria-hidden="true" />}</tr>
                {g.rows.map(({ row, i }) => (
                  <tr key={row.code}>
                    <th scope="row" className="wsh-sec fp-l">{row.name}</th>
                    <td className="wsh-br"><BreadthValue b={row.breadth} /></td>
                    {row.cells.map((cell, j) => (
                      <td key={cell.driver} className="wsh-td">
                        {isLinked(cell) ? (
                          <Link to={cell.deskHref} className={`wsh-cell wsh-s${cell.step}`} data-testid={`wsh-cell-${row.code}-${cell.driver}`}
                            aria-label={`${cellText(cell, cols[j].name, row.name)} Opens these stories on the Global Desk.`}
                            aria-describedby={tip && tip.r === i && tip.c === j ? "wsh-tip" : undefined}
                            onMouseEnter={(e) => !coarse && show(i, j, e.currentTarget, false)} onMouseLeave={() => setTip((t) => (t && !t.pinned ? null : t))}
                            onFocus={(e) => show(i, j, e.currentTarget, false)} onBlur={() => setTip((t) => (t && !t.pinned ? null : t))}
                            onClick={(e) => { if (coarse && !(tip && tip.pinned && tip.r === i && tip.c === j)) { e.preventDefault(); show(i, j, e.currentTarget, true); } }}>
                            <span className="wsh-fill" aria-hidden="true" />
                            <span className="wsh-v" aria-hidden="true">{cell.intensity}</span>
                          </Link>
                        ) : <span className="wsh-none" title={UNLINKED}><span aria-hidden="true">·</span><span className="sr-only">{UNLINKED}</span></span>}
                      </td>))}
                  </tr>))}
              </Fragment>))}
          </tbody>
        </table>
      </div>
      {tip && <CellTip v={v} tip={tip} onClose={close} />}
    </div>
  );
}

/** A blank figure: the dash, a few words of the reason beside it, and the full reason on hover and for a screen reader. */
function Blank({ note, why }: { note: string; why: string }) {
  return <span className="wsh-dash" title={why}><span aria-hidden="true">— </span><small aria-hidden="true">{note}</small><span className="sr-only">{why}</span></span>;
}

function BreadthValue({ b }: { b: HeatRow["breadth"] }) {
  // a blank always shows its reason: a few words under the dash, the full reason on hover and for a screen reader (and in the table view)
  if (b.value == null) {
    const why = b.why || "Sector Pulse gives no figure for this sector.";
    return (<span className="wsh-dash wsh-dash-br" title={why}>
      <span aria-hidden="true">—</span><small aria-hidden="true">{b.note || "No figure"}</small><span className="sr-only">{why}</span>
    </span>);
  }
  const txt = `${Math.round(b.value)}%`;
  return b.href ? <Link to={b.href} title={`${b.counted ?? "—"} stocks counted · ${day(b.date)}`}>{txt}</Link> : <span>{txt}</span>;
}

function CellTip({ v, tip, onClose }: { v: SectorHeat; tip: Tip; onClose: () => void }) {
  const row = v.rows[tip.r];
  const col = v.columns[tip.c];
  const cell = row?.cells[tip.c];
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number } | null>(null);
  useEffect(() => {
    if (tip.pinned || !ref.current) { setPos(null); return; }
    const w = ref.current.offsetWidth || 320, h = ref.current.offsetHeight || 200;
    const vw = window.innerWidth, vh = window.innerHeight;
    const left = Math.max(8, Math.min(tip.rect.left, vw - w - 8));
    const below = tip.rect.bottom + 6;
    const top = below + h > vh - 8 && tip.rect.top - h - 6 > 8 ? tip.rect.top - h - 6 : below;
    setPos({ left, top });
  }, [tip]);
  if (!row || !col || !cell || !isLinked(cell)) return null;
  const c = cell as LinkedCell;
  const stories = c.storyIds.map((id) => v.stories[String(id)]).filter(Boolean);
  return (
    <div ref={ref} id="wsh-tip" role={tip.pinned ? "dialog" : "tooltip"} aria-label={tip.pinned ? `${col.name} and ${row.name}` : undefined}
      className={`wsh-tip${tip.pinned ? " wsh-tip-pinned" : ""}`} style={tip.pinned ? undefined : pos ? { left: pos.left, top: pos.top } : { visibility: "hidden", left: 0, top: 0 }}
      data-testid="wsh-tip">
      <div className="wsh-tip-h"><b>{col.name} · {row.name}</b><span>Intensity {c.intensity} of 100</span>
        {tip.pinned && <button type="button" className="wsh-x" onClick={onClose} aria-label="Close">✕</button>}</div>
      <p className="wsh-tip-parts">Coverage {c.coverage.part.toFixed(1)} of 70 from {c.coverage.stories} {c.coverage.stories === 1 ? "story" : "stories"}
        {c.coverage.named ? ` (${c.coverage.named} naming the sector)` : ""} · Market move {c.factor.part.toFixed(1)} of 30</p>
      {c.factor.why && <p className="wsh-tip-why">{c.factor.why}</p>}
      <ul className="wsh-tip-rules">{c.rules.slice(0, 2).map((r) => (
        <li key={`${r.channel}-${r.target}`}><p><b>{r.mechanism || r.channel}</b>{r.channelLine ? `: ${r.channelLine}` : ""}</p><span>{r.line}</span>
          <small>{r.strengthLabel} · {r.level} {r.target}</small></li>))}
        {c.rules.length + c.moreRules > 2 && <li><small>{c.rules.length + c.moreRules - 2} more {c.rules.length + c.moreRules - 2 === 1 ? "rule" : "rules"} in the driver library</small></li>}
      </ul>
      {stories.length > 0 && <ol className="wsh-tip-st">{stories.map((s) => (
        <li key={s.id}>{tip.pinned ? <Link to={s.href}>{s.title}</Link> : <span>{s.title}</span>}<small>{s.outlet}{s.lastSeenText ? ` · ${s.lastSeenText}` : ""}</small></li>))}</ol>}
      {tip.pinned ? <p className="wsh-tip-go"><Link className="btn sm primary" to={c.deskHref}>Open these stories on the Global Desk</Link> <Link to={col.href}>Driver card</Link></p>
        : <p className="wsh-tip-go"><small>Select the cell to open these stories on the Global Desk.</small></p>}
      <p className="wsh-tip-note">{v.reverseNote}</p>
    </div>
  );
}

function HeatTable({ v }: { v: SectorHeat }) {
  const lines = v.rows.flatMap((r) => r.cells.map((c, j) => ({ r, c, col: v.columns[j] })).filter((x) => isLinked(x.c)));
  return (
    <div className="wsh-tables">
      <p className="wsh-hint">{TABLE_NOTE}</p>
      <div className="tw wsh-tw"><table className="wsh-t" data-testid="wsh-table">
        <caption className="sr-only">{`${v.title}: each linked cell as text`}</caption>
        <thead><tr><th scope="col" className="fp-l">Sector</th><th scope="col" className="fp-l">Driver</th><th scope="col">Intensity</th><th scope="col">Coverage</th><th scope="col">Market move</th>
          <th scope="col" className="fp-l">Channel</th><th scope="col" className="fp-l">Stories</th></tr></thead>
        <tbody>{lines.length ? lines.map(({ r, c, col }) => {
          const x = c as LinkedCell;
          return (<tr key={`${r.code}-${x.driver}`}>
            <th scope="row" className="fp-l">{r.name}</th><td className="fp-l"><Link to={col.href}>{col.name}</Link></td><td>{x.intensity}</td>
            <td>{x.coverage.part.toFixed(1)} <small>({x.coverage.stories})</small></td><td>{x.factor.part.toFixed(1)}</td>
            <td className="fp-l">{x.rules[0] ? `${x.rules[0].mechanism || x.rules[0].channel}: ${x.rules[0].line}` : UNLINKED}</td>
            <td className="fp-l"><Link to={x.deskHref}>Open {x.coverage.stories} on the Global Desk</Link></td></tr>);
        }) : <tr><td colSpan={7} className="fp-l">{v.empty || "No linked cell in this window."}</td></tr>}</tbody>
      </table></div>
      <div className="tw wsh-tw"><table className="wsh-t">
        <caption className="wsh-cap">{v.breadthLabel}</caption>
        <thead><tr><th scope="col" className="fp-l">Sector</th><th scope="col">Stocks rising</th><th scope="col" className="fp-l">Note</th></tr></thead>
        <tbody>{v.rows.map((r) => <tr key={r.code}><th scope="row" className="fp-l">{r.name}</th><td><BreadthValue b={r.breadth} /></td><td className="fp-l">{r.breadth.why || (r.breadth.counted ? `${r.breadth.counted} stocks counted` : "")}</td></tr>)}</tbody>
      </table></div>
    </div>
  );
}

function Legend({ v }: { v: SectorHeat }) {
  return (
    <div className="wsh-legend" aria-label="Legend">
      <div className="wsh-ramp">
        <span className="wsh-k">Intensity</span>
        <ol>{v.steps.map((s) => <li key={s.step}><span className={`wsh-sw wsh-s${s.step}`} aria-hidden="true" />{s.from + 1}–{s.to}</li>)}</ol>
        <span className="wsh-k2"><span className="wsh-sw wsh-s0" aria-hidden="true" />0</span>
        <span className="wsh-k2"><span className="wsh-none" aria-hidden="true">·</span>No channel rule</span>
      </div>
      <ul className="wsh-legend-lines">{v.legend.map((l) => <li key={l}>{l}</li>)}</ul>
    </div>
  );
}

function Drivers({ v }: { v: SectorHeat }) {
  return (
    <details className="wsh-drivers" open>
      <summary>The drivers in this window</summary>
      <ul>{v.columns.map((c) => (
        <li key={c.code}>
          <p className="wsh-d-h"><Link to={c.href}><b>{c.name}</b></Link><span>{c.family}</span><span>{c.stories} {c.stories === 1 ? "story" : "stories"} · reaches {c.sectorsReached} {c.sectorsReached === 1 ? "sector" : "sectors"}</span></p>
          <p className="wsh-d-m">{moveText(c.factor)}</p>
          {c.topStories.length > 0 && <ol>{c.topStories.slice(0, 3).map((s) => <li key={s.id}><Link to={s.href}>{s.title}</Link><small>{s.outlet}</small></li>)}</ol>}
        </li>))}</ul>
    </details>
  );
}

// ------------------------------------------------------------------------------------------------ the analog explorer
const HORIZONS = [1, 5, 20];

function Explorer({ on, params, set }: { on: boolean; params: URLSearchParams; set: (p: Record<string, string>) => void }) {
  const trigger = params.get("trigger") || "brent_up_5pct_week";
  const h = HORIZONS.includes(Number(params.get("h"))) ? Number(params.get("h")) : 5;
  const q = useAnalogs(on, trigger);
  const v = q.data;
  if (q.isLoading) return <div className="skeleton wsh-skel" />;
  if (q.isError || !v) return <div className="formerr" role="alert">The analog explorer could not be loaded. Please try again shortly.</div>;
  const t = v.triggers.find((x) => x.key === trigger);
  const rows = analogRows(v.rows, h);
  return (
    <section className="wsh-an" aria-labelledby="wsh-an-h" data-testid="wsh-explorer">
      <h2 id="wsh-an-h">Analog explorer</h2>
      <p className="wsh-line">{ANALOG_LINE}</p>
      <div className="wsh-bar">
        <span className="wsh-label">{v.caption}</span>
        {v.triggers.length > 0 && <label className="wsh-pick">Market trigger{" "}
          <select value={trigger} onChange={(e) => set({ trigger: e.target.value })}>{v.triggers.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}</select></label>}
        <div className="seg wsh-seg" role="group" aria-label="Sessions after the episode">
          {HORIZONS.map((x) => <button key={x} type="button" aria-pressed={h === x} onClick={() => set({ h: x === 5 ? "" : String(x) })}>{x === 1 ? "1 session" : `${x} sessions`}</button>)}
        </div>
      </div>
      {!v.snapshot ? <p className="wsh-empty" role="status">{v.why}</p> : (<>
        {t && <TriggerFacts t={t} snapshotAsOf={v.snapshot.asOf} />}
        <div className="tw wsh-tw"><table className="wsh-t" data-testid="wsh-analogs">
          <caption className="sr-only">{`${t?.label || trigger}: each sector against the Nifty 500, ${h === 1 ? "1 session" : `${h} sessions`} after the episodes`}</caption>
          <thead><tr><th scope="col" className="fp-l">Sector</th><th scope="col">N</th><th scope="col">Median</th><th scope="col">Middle half (IQR)</th><th scope="col">Above the Nifty 500</th><th scope="col" className="fp-l">Sample</th></tr></thead>
          <tbody>{rows.length ? rows.map((r) => <AnalogLine key={`${r.entity}-${r.horizon}`} r={r} />)
            : <tr><td colSpan={6} className="fp-l">No figures for this trigger in the newest snapshot.</td></tr>}</tbody>
        </table></div>
        <p className="wsh-note">The Nifty 500's row is its own return over the same sessions, and how often it was positive. A sector's figures are its return less the Nifty 500's. Below {v.minN} episodes a row reads "{SMALL_N}" with its N.</p>
        {t && v.coverage && <CoverageTable t={t} v={v} />}
        <p className="wsh-note">{CHOKEPOINT_NOTE}</p>
        <details className="wsh-method"><summary>How the analogs are worked out</summary><ul>{v.method.map((m) => <li key={m}>{m}</li>)}</ul>
          <p>Snapshot {v.snapshot.snapshotId} as of {day(v.snapshot.asOf)}.</p></details>
        <p className="wsh-disc">{withFixed(v.disclaimer)}</p>
      </>)}
      <EventStudies on={on} params={params} set={set} />
    </section>
  );
}

function TriggerFacts({ t, snapshotAsOf }: { t: Trigger; snapshotAsOf: string }) {
  const starts = t.episodes.map((e) => e.start).filter(Boolean) as string[];
  return (
    <dl className="wsh-facts">
      <div><dt>Rule</dt><dd>When {t.rule}</dd></div>
      <div><dt>Series</dt><dd>{t.series}{t.source ? ` (${t.source})` : ""}, counted {t.publicationLagDays} {t.publicationLagDays === 1 ? "day" : "days"} after publication</dd></div>
      <div><dt>Episodes</dt><dd>{t.closed} closed{t.open ? `, ${t.open} still open` : ""}{starts.length ? `, ${day(starts[0])} to ${day(starts[starts.length - 1])}` : ""}</dd></div>
      <div><dt>Snapshot</dt><dd>As of {day(snapshotAsOf)}</dd></div>
    </dl>
  );
}

function AnalogLine({ r }: { r: AnalogRow }) {
  const idx = r.entityType === "index";
  const name = idx ? "Nifty 500 (its own return)" : r.name;
  const sample = r.sampleStart ? `${day(r.sampleStart)} – ${day(r.sampleEnd)}` : <Blank note="No episodes" why="No past episode of this trigger has figures for this sector yet, so there are no sample dates." />;
  if (r.status !== "ok") {
    return (<tr className="wsh-small" title={r.line}><th scope="row" className="fp-l">{name}</th><td>{r.n}</td>
      <td colSpan={3} className="fp-l">{SMALL_N}: {r.n} of {r.nNeeded} needed</td><td className="fp-l">{sample}</td></tr>);
  }
  const k = r.hitRate != null ? Math.round(r.hitRate * r.n) : null;
  return (<tr title={r.line} className={idx ? "wsh-idx" : undefined}><th scope="row" className="fp-l">{name}</th><td>{r.n}</td><td>{pct(r.median)}</td>
    <td>{pct(r.q1)} to {pct(r.q3)}</td><td>{k != null ? `${k} of ${r.n} (${share(r.hitRate)})${idx ? " positive" : ""}` : <Blank note="Not counted" why="FinLit's analog figures give no share positive for this row." />}</td><td className="fp-l">{sample}</td></tr>);
}

function CoverageTable({ t, v }: { t: Trigger; v: NonNullable<ReturnType<typeof useAnalogs>["data"]> }) {
  const cov = v.coverage!;
  const by = new Map(cov.episodes.map((e) => [e.episode, e]));
  return (
    <section className="wsh-cov" aria-labelledby="wsh-cov-h">
      <h3 id="wsh-cov-h">{COVERAGE_TITLE}</h3>
      {cov.line && <p className="wsh-note">{cov.line}</p>}
      {cov.why && <p className="wsh-note">{cov.why}</p>}
      {t.episodes.length > 0 && <div className="tw wsh-tw"><table className="wsh-t">
        <thead><tr><th scope="col">Episode</th><th scope="col" className="fp-l">Start</th><th scope="col" className="fp-l">End</th><th scope="col">Size</th><th scope="col" className="fp-l">Status</th><th scope="col" className="fp-l">Articles a day (GDELT)</th></tr></thead>
        <tbody>{t.episodes.map((e) => {
          const c = by.get(e.episode);
          return (<tr key={e.episode}><td>{e.episode}</td><td className="fp-l">{day(e.start)}</td><td className="fp-l">{day(e.end)}</td>
            <td>{e.size == null ? <Blank note="Not measured" why="The episode's size was not recorded with it." /> : `${e.size > 0 ? "+" : ""}${e.size.toFixed(t.unit === "basis points" ? 0 : 1)}${t.unit === "basis points" ? " bp" : "%"}`}</td>
            <td className="fp-l">{e.status === "open" ? "Open" : "Closed"}</td>
            <td className="fp-l">{c?.perDay != null ? `${c.perDay} over ${c.days} ${c.days === 1 ? "day" : "days"}` : <span className="wsh-dash"><span aria-hidden="true">— </span><small>{c?.why || cov.why || "Not counted."}</small></span>}</td></tr>);
        })}</tbody>
      </table></div>}
    </section>
  );
}

const EV_WINDOWS = ["0_1", "0_5", "m1_5"];

function EventStudies({ on, params, set }: { on: boolean; params: URLSearchParams; set: (p: Record<string, string>) => void }) {
  const idx = useEvents(on, "");
  const kind = params.get("kind") || idx.data?.kinds[0]?.key || "";
  const ev = useEvents(on && !!kind, kind);
  const w = EV_WINDOWS.includes(params.get("ew") || "") ? params.get("ew")! : "0_5";
  const v = ev.data;
  const k = (v || idx.data)?.kinds.find((x) => x.key === kind);
  return (
    <section className="wsh-ev" aria-labelledby="wsh-ev-h">
      <h3 id="wsh-ev-h">{EVENTS_TITLE}</h3>
      <p className="wsh-note">{EVENTS_LINE}</p>
      {idx.isLoading ? <div className="skeleton wsh-skel-s" /> : !idx.data ? <p className="wsh-note">The event studies could not be loaded just now.</p> : (<>
        <div className="wsh-bar">
          <label className="wsh-pick">Event kind{" "}
            <select value={kind} onChange={(e) => set({ kind: e.target.value })}>{idx.data.kinds.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}</select></label>
          <div className="seg wsh-seg" role="group" aria-label="Window around day 0">
            {EV_WINDOWS.map((x) => <button key={x} type="button" aria-pressed={w === x} onClick={() => set({ ew: x === "0_5" ? "" : x })}>{WINDOW_TEXT[x]}</button>)}
          </div>
        </div>
        {k && <p className="wsh-note">{k.how}{k.found != null ? ` Found ${k.found}, used ${k.used ?? 0}${k.first ? `, ${day(k.first)} to ${day(k.last)}` : ""}.` : ""}</p>}
        {k?.note && <p className="wsh-note">{k.note}</p>}
        {!v ? (ev.isLoading ? <div className="skeleton wsh-skel-s" /> : null) : !v.snapshot ? <p className="wsh-empty" role="status">{v.why}</p> : (
          <div className="tw wsh-tw"><table className="wsh-t" data-testid="wsh-events">
            <thead><tr><th scope="col" className="fp-l">Sector or group</th><th scope="col">N</th><th scope="col">Mean</th><th scope="col">Median</th><th scope="col">Positive</th><th scope="col">Sign test p</th><th scope="col">Placebo share</th><th scope="col" className="fp-l">Sample</th></tr></thead>
            <tbody>{v.rows.filter((r) => r.window === w).map((r) => r.status !== "ok"
              ? <tr key={`${r.entity}-${r.window}`} className="wsh-small" title={r.line}><th scope="row" className="fp-l">{r.name}</th><td>{r.n}</td><td colSpan={5} className="fp-l">{SMALL_N}: {r.n} of {r.nNeeded} needed</td><td className="fp-l">{r.sampleStart ? `${day(r.sampleStart)} – ${day(r.sampleEnd)}` : <Blank note="No events" why="No event of this kind has figures for this row yet, so there are no sample dates." />}</td></tr>
              : <tr key={`${r.entity}-${r.window}`} title={r.line}><th scope="row" className="fp-l">{r.name}</th><td>{r.n}</td><td>{pct(r.meanCar)}</td><td>{pct(r.medianCar)}</td><td>{share(r.positiveShare)}</td>
                <td>{r.signP == null ? <Blank note="Not tested" why="Every event's return was exactly zero, so the sign test has nothing to count." /> : r.signP.toFixed(2)}</td>
                <td>{r.placeboP == null ? <Blank note="Not run" why="Too few sessions lie away from the events to draw placebo dates from, so no placebo share is given." /> : r.placeboP.toFixed(2)}</td><td className="fp-l">{day(r.sampleStart)} – {day(r.sampleEnd)}</td></tr>)}
              {!v.rows.some((r) => r.window === w) && <tr><td colSpan={8} className="fp-l">No figures for this event kind in the newest snapshot.</td></tr>}</tbody>
          </table></div>)}
        {v?.snapshot && <p className="wsh-disc">{withFixed(v.disclaimer)}</p>}
      </>)}
    </section>
  );
}
