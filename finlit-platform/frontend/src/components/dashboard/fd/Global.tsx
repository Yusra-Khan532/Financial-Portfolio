// Task #616 (pack 10): Global markets (#fd-global). README: half card. Region tiles US · Europe · Asia (average move); table for the chosen region: index,
// place, last, 1D, 1W, 1M, 1-month sparkline (sorts by heading); commodities and currency/yields boxes. "N of 7 open" and local time chip.
// qa: region tiles switch the table; table sorts.
// Every figure is GET /api/global-markets (the world data store, as the old card and /world/markets read it); a row without a figure keeps its reason.
// Compact keeps the tiles, the table's last and 1D, and drops the 1W, 1M and 1-month columns and the two boxes (the pack's "det" parts).
// Describes past moves; never advice.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../../../lib/icons";
import { level } from "../../../lib/worldRows";
import { boxItems, chip, globalLine, isRegion, monthLine, mv, nextSort, placeLine, regionAvg, regionRows, REGIONS, sortRows, sparkPath, tone, type Region, type Sort, type SortKey } from "../../../lib/fdGlobal";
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
  { key: "name", label: (g) => g }, { key: "last", label: () => "Last" }, { key: "d1", label: () => "1D" }, { key: "w1", label: () => "1W", det: true }, { key: "m1", label: () => "1M", det: true }];

export function GlobalBody({ compact }: { compact: boolean }) {
  const q = useGlobalMarkets(), d = q.data;
  const [reg, setReg] = useState<Region>(readRegion), [sort, setSort] = useState<Sort>(null);
  const pick = (g: Region) => { setReg(g); try { localStorage.setItem(KEY, g); } catch { /* the choice is only for this visit */ } };
  if (q.isLoading) return <Waiting className="fd-wnone">Loading world markets…</Waiting>;
  if (q.isError || !d) return <p className="fd-wnone">World market figures are not available right now. <Link to="/world/markets">Open World markets →</Link></p>;
  const rows = sortRows(regionRows(d, reg), sort), boxes = [["Commodities", boxItems(d, "Commodities")], ["Currency and yields", boxItems(d, "Currency and yields")]] as const;
  return (
    <div className="fd-gm">
      <div className="fd-gm-rg" role="group" aria-label="Region">
        {REGIONS.map((g) => { const a = regionAvg(regionRows(d, g)); return (
          <button key={g} type="button" aria-pressed={reg === g} onClick={() => pick(g)} title={`${g}: the average day move of its ${regionRows(d, g).length} indices`}>
            <b>{g}</b><span className={tone(a)}>{a == null ? "No figure" : mv(a, "")}</span></button>); })}
      </div>
      <div className="fd-gm-tw">
        <table className="fd-gm-t">
          <caption className="sr-only">{reg} indices: last figure, and the {compact ? "day's move" : "moves over 1 day, 1 week and 1 month"}. Press a heading to sort.</caption>
          <thead><tr>
            {COLS.filter((c) => !(compact && c.det)).map((c) => { const on = sort?.key === c.key; return (
              <th key={c.key} scope="col" aria-sort={on ? (sort!.dir === "asc" ? "ascending" : "descending") : "none"}>
                <button type="button" onClick={() => setSort(nextSort(sort, c.key))}>{c.label(reg)}{on && <span aria-hidden="true">{sort!.dir === "asc" ? " ▲" : " ▼"}</span>}</button></th>); })}
            {!compact && <th scope="col" className="fd-gm-sp">1 month</th>}
          </tr></thead>
          <tbody>
            {rows.map((r) => { const p = sparkPath(r.line); return (
              <tr key={r.key} title={monthLine(r) ?? undefined}>
                <td><b>{r.label}</b><small>{placeLine(r)}</small></td>
                <td>{level(r)}</td>
                <td className={tone(r.d1)}>{mv(r.d1, r.unit)}</td>
                {!compact && <><td className={tone(r.w1)}>{mv(r.w1, r.unit)}</td><td className={tone(r.m1)}>{mv(r.m1, r.unit)}</td>
                  <td className="fd-gm-sp">{p && <svg viewBox="0 0 88 26" aria-hidden="true" className={(r.m1 ?? 0) >= 0 ? "fd-gm-sk fd-up" : "fd-gm-sk fd-dn"}><path d={p} /></svg>}</td></>}
              </tr>); })}
          </tbody>
        </table>
      </div>
      {!compact && <div className="fd-gm-cx">
        {boxes.map(([name, items]) => (
          <div key={name}><b>{name}</b>{items.length ? items.map((x, i) => <span key={x.key} title={x.title}>{i > 0 && " · "}<span className="fd-gm-nw">{x.name} <span className={x.tone}>{x.move}</span></span></span>) : "No figures from the source"}</div>))}
      </div>}
      <div className="fd-ft"><Link to="/world/markets">Globe, every region and 1-month lines →</Link></div>
    </div>
  );
}
