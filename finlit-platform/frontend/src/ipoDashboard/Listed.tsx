// Task #716: the Listed tab, the pack's src/components/Listed.jsx: a diverging listing-day chart and the sortable performance table, with linked hover.
// A listing opens its IPO report (/ipo/<record>) when FinLit holds one, otherwise its details panel. A figure the API does not send shows "—" with
// its reason in the cell's title; the chart leaves out a listing whose listing price is not recorded and says how many.
import type { CSSProperties } from "react";
import { crore, fmtDate, initials, LISTED_COLS, money, pct, times, type Listed } from "./model";
import { Tile } from "./parts";
import { touchWords } from "../lib/touchWords";
import { ReadDrhp } from "../components/ipo/ReadDrhp";

const gainColor = (v: number | null) => (v == null ? "var(--ipd-tx2)" : v > 0 ? "var(--ipd-pos)" : v < 0 ? "var(--ipd-neg)" : "var(--ipd-tx2)");

export function ListingChart({ listed, avgPct, hover, onHover, onOpen }: { listed: Listed[]; avgPct: number | null; hover: string | null; onHover: (id: string | null) => void; onOpen: (l: Listed) => void }) {
  const known = listed.filter((l) => l.listingGainPct != null) as (Listed & { listingGainPct: number })[];
  const max = Math.max(...known.map((l) => Math.abs(l.listingGainPct)), 1);
  const span = max + 5, zero = (5 / span) * 100;   // room below 0% for small negative moves
  const sorted = known.slice().sort((a, b) => b.listingGainPct - a.listingGainPct);
  const up = known.filter((l) => l.listingGainPct > 0).length, down = known.filter((l) => l.listingGainPct < 0).length;
  const missing = listed.length - known.length;
  return (
    <div className="ipd-card ipd-chart">
      <div className="ipd-chart__head">
        <span className="ipd-chart__t">Listing-day move, last 30 days</span>
        <span className="ipd-chart__s"><b className="ipd-num" style={{ color: "var(--ipd-pos)" }}>{up}</b> listed above issue price · <b className="ipd-num">{known.length - up - down}</b> flat · <b className="ipd-num" style={{ color: "var(--ipd-neg)" }}>{down}</b> below
          {" "}· average <b className="ipd-num" style={{ color: gainColor(avgPct) }}>{avgPct == null ? "—" : pct(avgPct)}</b></span>
      </div>
      {known.length ? (
        <div className="ipd-lbars">
          <span className="ipd-lbars__zero" style={{ bottom: `${zero}%` }} /><span className="ipd-lbars__zl" style={{ bottom: `${zero}%` }}>0%</span>
          {sorted.map((l) => {
            const h = Math.max(2, (Math.abs(l.listingGainPct) / span) * 100);
            return (
              <button key={l.id} type="button" className={`ipd-lb ${hover === l.id ? "is-hot" : ""}`} aria-label={`${l.name}: ${pct(l.listingGainPct)}`}
                onMouseEnter={() => onHover(l.id)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(l.id)} onBlur={() => onHover(null)} onClick={() => onOpen(l)}>
                <i style={{ height: `${h}%`, bottom: `${l.listingGainPct >= 0 ? zero : zero - h}%`, background: l.listingGainPct === 0 ? "var(--ipd-line2)" : gainColor(l.listingGainPct) } as CSSProperties} />
                <span className="ipd-tb ipd-lb__tb"><b>{l.name}</b>Listed {fmtDate(l.listedOn)} at {money(l.listingPrice)} · {pct(l.listingGainPct)} vs issue {money(l.issuePrice)}</span>
              </button>
            );
          })}
        </div>
      ) : <div className="ipd-chart__none">No listing price is recorded for these listings yet, so there is nothing to draw.</div>}
      <div className="ipd-chart__note">Each bar is one listing, sorted by its move. {touchWords("Hover a bar to find it in the table.")}{missing > 0 ? ` ${missing} without a recorded listing price ${missing === 1 ? "is" : "are"} left out.` : ""}</div>
    </div>
  );
}

export function ListedTable({ rows, sortKey, dir, onSort, hover, onHover, onOpen }: {
  rows: Listed[]; sortKey: string; dir: 1 | -1; onSort: (k: string) => void; hover: string | null; onHover: (id: string | null) => void; onOpen: (l: Listed) => void;
}) {
  return (
    <div className="ipd-twrap"><div className="ipd-tw ipd-scr" tabIndex={0} role="region" aria-label="Listed in the last 30 days"><table data-pin-head className="ipd-t" id="ipd-listed">
      <caption className="ipd-sr">Listed in the last 30 days, sorted by {LISTED_COLS.find((c) => c[0] === sortKey)?.[1] ?? "Listed"}, {dir === 1 ? "highest or newest first" : "lowest or oldest first"}</caption>
      <thead><tr>
        <th scope="col" className="ipd-t__co">Company</th>
        {LISTED_COLS.map(([k, label]) => {
          const on = sortKey === k;
          return (
            <th key={k} scope="col" className="ipd-t__n" aria-sort={on ? (dir === 1 ? "descending" : "ascending") : "none"}>
              <button type="button" className={`ipd-sorth ${on ? "is-on" : ""}`} onClick={() => onSort(k)}>{label}<span aria-hidden="true">{on ? (dir === 1 ? " ↓" : " ↑") : ""}</span></button>
            </th>
          );
        })}
        <th scope="col" className="ipd-t__doc">Offer document</th>
      </tr></thead>
      <tbody>
        {rows.map((l) => (
          <tr key={l.id} className={hover === l.id ? "is-hot" : ""} onClick={() => onOpen(l)} onMouseEnter={() => onHover(l.id)} onMouseLeave={() => onHover(null)}>
            <td><button type="button" className="ipd-nm" onClick={(e) => { e.stopPropagation(); onOpen(l); }} aria-label={`${l.name}: ${l.recordId ? "full IPO report" : "details"}`}>
              <Tile size={30}>{initials(l.name)}</Tile><span className="ipd-nm__t"><span className="ipd-nm__n">{l.name}</span><span className="ipd-nm__s">{[l.board === "sme" ? "SME" : "Mainboard", l.sector].filter(Boolean).join(" · ")}</span></span></button></td>
            <td className="ipd-num">{fmtDate(l.listedOn)}</td>
            <td className="ipd-num" title={l.issuePrice == null ? "Issue price not recorded" : undefined}>{money(l.issuePrice)}</td>
            <td className="ipd-num" title={l.listingPrice == null ? "Listing price not recorded yet" : undefined}>{money(l.listingPrice)}</td>
            <td className="ipd-num" title={l.listingGainPct == null ? "Needs the listing and issue prices; one is not recorded" : undefined}>
              <b style={{ color: gainColor(l.listingGainPct) }}>{l.listingGainPct == null ? "—" : pct(l.listingGainPct)}</b>
              {l.listingGainPct != null && <span className="ipd-gbar" style={{ width: Math.max(2, Math.min(48, Math.abs(l.listingGainPct) * 1.1)), background: gainColor(l.listingGainPct) }} />}</td>
            <td className="ipd-num ipd-muted" title={l.gmpSaidPct == null ? "No GMP was recorded before listing" : undefined}>{l.gmpSaidPct == null ? "—" : pct(l.gmpSaidPct)}</td>
            <td className="ipd-num" title={l.subscribedX == null ? "Subscription not recorded" : undefined}>{times(l.subscribedX)}</td>
            <td className="ipd-num">{l.issueSizeCr == null ? <span title="Issue size not stated by the source">—</span> : crore(l.issueSizeCr)}</td>
            <td className="ipd-t__doc"><ReadDrhp cell id={l.recordId} name={l.name} className="ipd-btn ipd-btn--sm" /></td>
          </tr>
        ))}
      </tbody>
    </table></div></div>
  );
}
