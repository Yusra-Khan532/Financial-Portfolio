// Task #660 (F1, approved on 29 Dec 2026): the IPOs as rows on a phone, so the first one comes on the first screen: its name and price band, then the
// board, the next date and the bids. A tap opens the same details as the card (dates, lot, GMP, the star), or its IPO report; the tick box compares.
import { Fragment } from "react";
import { ReadDrhp } from "../components/ipo/ReadDrhp";
import { fmtDate, money, nextEvent, pct, price, times, type Issue, type Listed } from "./model";

const board = (b: string) => (b === "sme" ? "SME" : "Mainboard");
export function IpoRows({ items, today, compare, onCompare, onOpen }: { items: Issue[]; today: string; compare: string[]; onCompare: (id: string) => void; onOpen: (id: string, el: HTMLElement) => void }) {
  return (
    <ul className="pl660 lp660-list" aria-label="IPO list">
      {items.map((i) => { const on = compare.includes(i.id); return (
        <li key={i.id} className="pl660-it lp660-ticked" data-ipo={i.id}>
          <label className="lp660-cb"><input type="checkbox" checked={on} disabled={!on && compare.length >= 3} onChange={() => onCompare(i.id)} aria-label={`Compare ${i.name}`} /></label>
          <button type="button" className="pl660-row lp660-row ipd-hit660" onClick={(e) => onOpen(i.id, e.currentTarget)}>
            <span className="pl660-l"><b>{i.name}</b><b className="pl660-n">{price(i)}</b></span>
            <span className="pl660-l pl660-s"><span>{board(i.board)} · {nextEvent(today, i)}</span>
              {i.status !== "upcoming" && <span className="pl660-n">{i.subscribedX == null ? "Bids not recorded yet" : `Bids ${times(i.subscribedX)}`}</span>}</span>
          </button>
          <ReadDrhp id={i.recordId} name={i.name} className="ipd-btn ipd-btn--sm" />
        </li>); })}
    </ul>);
}

export function ListedRows({ rows, onOpen }: { rows: Listed[]; onOpen: (l: Listed, el: HTMLElement) => void }) {
  return (
    <ul className="pl660 lp660-list" aria-label="Listed in the last 30 days">
      {rows.map((l) => (
        <li key={l.id} className="pl660-it">
          <button type="button" className="pl660-row lp660-row" onClick={(e) => onOpen(l, e.currentTarget)}>
            <span className="pl660-l"><b>{l.name}</b><b className={"pl660-n" + (l.listingGainPct == null ? "" : l.listingGainPct > 0 ? " pl660-buy" : l.listingGainPct < 0 ? " pl660-sell" : "")}>{l.listingGainPct == null ? "Not recorded" : pct(l.listingGainPct)}</b></span>
            <span className="pl660-l pl660-s"><span>{[`${board(l.board)}, ${fmtDate(l.listedOn)}`, `issue ${money(l.issuePrice)}`, `listed ${money(l.listingPrice)}`].map((x, n) => <Fragment key={n}>{n ? " · " : ""}{x}</Fragment>)}</span></span>
          </button>
          <ReadDrhp id={l.recordId} name={l.name} className="ipd-btn ipd-btn--sm" />
        </li>))}
    </ul>);
}
