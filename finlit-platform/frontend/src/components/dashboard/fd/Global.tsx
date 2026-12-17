// Task #616 (pack 10): Global markets (#fd-global). README: half card. Region tiles US · Europe · Asia (average move); table for the chosen region: index,
// place, last, 1D, 1W, 1M, 1-month sparkline (sorts by heading); commodities and currency/yields boxes. "N of 7 open" and local time chip.
// qa: region tiles switch the table; table sorts.
// Every figure is GET /api/global-markets (the world data store, as the old card and /world/markets read it); a row without a figure keeps its reason.
// Compact keeps the tiles, the table's last and 1D, and drops the 1W, 1M and 1-month columns and the two boxes (the pack's "det" parts).
// Task #748 (pack 01 §10) turned the region tiles into five tabs with one table (stale feeds greyed); the boxes and 1-month lines moved to /world/markets.
// Describes past moves; never advice.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../../lib/icons";
import { level } from "../../../lib/worldRows";
import { chip, globalLine, isRegion, isStale, monthLine, mv, mv1, nextSort, regionAvg, regionRows, REGIONS, rowLine, sortRows, tabLabel, TABS, tone, type Region, type Sort, type SortKey } from "../../../lib/fdGlobal";
import { MINUS } from "../../../lib/format";
import { useGlobalMarkets } from "../GlobalMarkets";
import { Waiting } from "../../LoadState";   // task #660 (SW-28): a wait says when it is slow; a failure offers Retry

const KEY = "fd-global-v1";
const readRegion = (): Region => { try { const v = localStorage.getItem(KEY); return isRegion(v) ? v : "US"; } catch { return "US"; } };

/** The line under the title, from the answer ("3 of 7 open now · 9 overseas indices at their last close: 7 down, 2 up"). */
export function useGlobalNote(): string {
  return globalLine(useGlobalMarkets().data);
}

/** The chip (the time in India the figures were read) and the ⋯ menu. */
export function GlobalTools({ menu }: { menu: ReactNode }) {
  const c = chip(useGlobalMarkets().data);
  const [m, setM] = useState(false), box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (!m) return; const f = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setM(false); }; const k = (e: KeyboardEvent) => { if (e.key === "Escape") setM(false); };
    document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [m]);
  return (
    <div className="fd-m-tools fd-w-tools fd-gm-tools">
      {c && <span className="fd-asof" title="The time in India these figures were read. Each row's own date is beside it.">{c}</span>}
      <div className="fd-m-more" ref={box}>
        <button type="button" className="fd-ib" aria-label="More for Global markets" aria-haspopup="menu" aria-expanded={m} onClick={() => setM(!m)}><Icon name="more" size={16} /></button>
        {m && <div className="fd-menu fd-m-menu" role="menu" onClick={() => setM(false)}>{menu}</div>}
      </div>
    </div>
  );
}

const COLS: { key: SortKey; label: (g: Region) => string; det?: boolean }[] = [
  { key: "name", label: (g) => tabLabel(g) }, { key: "last", label: () => "Last" }, { key: "d1", label: () => "1 day" }, { key: "w1", label: () => "1 week", det: true }, { key: "m1", label: () => "1 month", det: true }];
const istToday = () => new Date(Date.now() + 330 * 60_000).toISOString().slice(0, 10);

/** Task #748 (pack 01 §10): tabs `US −1.1% | Europe −0.1% | Asia +0.8% | Commodities | Currency & yields`, one table Name (date under) | Last | 1 day |
 *  1 week | 1 month (the last two leave on a phone and in Compact), a stale feed greyed with its day move a dash. Headings still sort. */
export function GlobalBody({ compact, today = istToday() }: { compact: boolean; today?: string }) {
  const q = useGlobalMarkets(), d = q.data;
  const [reg, setReg] = useState<Region>(readRegion), [sort, setSort] = useState<Sort>(null);
  const pick = (g: Region) => { setReg(g); setSort(null); try { localStorage.setItem(KEY, g); } catch { /* the choice is only for this visit */ } };
  if (q.isLoading) return <Waiting className="fd-wnone">Loading world markets…</Waiting>;
  if (q.isError || !d) return <p className="fd-wnone">World market figures are not available right now. <Link to="/world/markets">Open World markets →</Link></p>;
  const rows = sortRows(regionRows(d, reg), sort);
  return (
    <div className="fd-gm">
      <div className="fd-seg fd-gm-tabs" role="tablist" aria-label="Region">
        {TABS.map((g) => { const reg3 = (REGIONS as readonly string[]).includes(g), a = reg3 ? regionAvg(regionRows(d, g).filter((r) => !isStale(r, today))) : null; return (
          <button key={g} type="button" role="tab" aria-selected={reg === g} onClick={() => pick(g)} title={reg3 ? `${g}: the average day move of its ${regionRows(d, g).length} indices` : undefined}>
            {tabLabel(g)}{reg3 && a != null && <> <b className={reg === g ? undefined : tone(a)}>{mv1(a)}</b></>}</button>); })}
      </div>
      <div className="fd-gm-tw">
        <table className="fd-gm-t">
          <caption className="sr-only">{tabLabel(reg)}: last figure, and the {compact ? "day's move" : "moves over 1 day, 1 week and 1 month"}. Press a heading to sort.</caption>
          <thead><tr>
            {COLS.filter((c) => !(compact && c.det)).map((c) => { const on = sort?.key === c.key; return (
              <th key={c.key} scope="col" className={c.det ? "fd-hs" : undefined} aria-sort={on ? (sort!.dir === "asc" ? "ascending" : "descending") : "none"}>
                <button type="button" onClick={() => setSort(nextSort(sort, c.key))}>{c.label(reg)}{on && <span aria-hidden="true">{sort!.dir === "asc" ? " ▲" : " ▼"}</span>}</button></th>); })}
          </tr></thead>
          <tbody>
            {rows.map((r) => { const st = isStale(r, today); return (
              <tr key={r.key} title={monthLine(r) ?? undefined} className={st ? "fd-gm-stale" : undefined}>
                <td><b>{r.label}</b><small>{rowLine(r, today)}</small></td>
                <td>{level(r)}</td>
                <td className={st ? undefined : tone(r.d1)}>{st ? MINUS : mv(r.d1, r.unit)}</td>
                {!compact && <><td className={"fd-hs " + (tone(r.w1) ?? "")}>{mv(r.w1, r.unit)}</td><td className={"fd-hs " + (tone(r.m1) ?? "")}>{mv(r.m1, r.unit)}</td></>}
              </tr>); })}
          </tbody>
        </table>
      </div>
      <div className="fd-ft"><Link to="/world/markets">Globe, every region and 1-month lines →</Link></div>
    </div>
  );
}
