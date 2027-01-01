// Task #716: one IPO card (Open / Upcoming / Closed), the pack's src/components/IpoCard.jsx. The whole card opens the details panel through a
// full-size .ipd-hit button underneath; the star and Compare sit above it as their own buttons (no nested buttons). A figure the API does not send
// shows the pack's blank ("—", "TBA", "Not announced") with its reason on the card.
import type { CSSProperties } from "react";
import { crore, daysBetween, fmtDate, fmtDay, gmpText, inr, initials, isUrgent, journey, lots, nextEvent, price, priceLabel, subsWidth, type Issue } from "./model";
import { I, Icon, Meter, Tile, Tip } from "./parts";
import { Info } from "../components/Info";
import { ReadDrhp } from "../components/ipo/ReadDrhp";

/** Task #660 part R (27-i2): the site's one i beside "Subscribed", with the pack's text. */
const SUBSCRIBED = { key: "ipo-subscribed", label: "Subscribed (×)", what: "How many times the shares on offer were applied for." };

function pill(today: string, i: Issue): [string, string] {
  if (i.status === "open") return isUrgent(today, i) ? ["var(--ipd-warn)", "var(--ipd-warnT)"] : ["var(--ipd-pos)", "var(--ipd-posT)"];
  return i.status === "upcoming" ? ["var(--ipd-info)", "var(--ipd-infoT)"] : ["var(--ipd-acc)", "var(--ipd-accT)"];
}

export function IpoCard({ ipo: i, today, index, watched, inCompare, compareFull, onOpen, onWatch, onCompare }: {
  ipo: Issue; today: string; index: number; watched: boolean; inCompare: boolean; compareFull: boolean; onOpen: (el: HTMLElement) => void; onWatch: () => void; onCompare: () => void;
}) {
  const [pc, pb] = pill(today, i);
  const prog = journey(today, i);
  const upcoming = i.status === "upcoming";
  const starLabel = watched ? "Remove from watchlist" : "Add to watchlist";
  const subs = i.subscribedX;
  return (
    <div className={`ipd-card ipd-ipc ${inCompare ? "is-cmp" : ""}`} style={{ animationDelay: `${Math.min(index, 9) * 40}ms` } as CSSProperties} data-ipo={i.id}>
      <button type="button" className="ipd-hit" aria-label={`Open ${i.name} IPO details`} onClick={(e) => onOpen(e.currentTarget)} />
      <span className="ipd-cb ipd-ipc__body">
        <span className="ipd-ipc__head">
          <Tile>{initials(i.name)}</Tile>
          <span className="ipd-ipc__title">
            <span className="ipd-nmx" title={i.name}>{i.name}</span>
            <span className="ipd-ipc__tags">
              <span className="ipd-qb">{i.board === "sme" ? "SME" : "Mainboard"}</span>
              {i.exchanges.length ? i.exchanges.map((x) => <span key={x} className="ipd-qb">{x}</span>) : <span className="ipd-qb ipd-qb--na" title="The data provider did not send the exchange">Exchange not stated</span>}
            </span>
          </span>
          <span className="ipd-ipc__side">
            <span className={`ipd-chipw ${isUrgent(today, i) ? "ipd-pulse" : ""}`} style={{ background: pb, color: pc }}>{nextEvent(today, i)}</span>
            <Tip text={starLabel} right short className="ipd-act">
              <button type="button" className={`ipd-star ${watched ? "is-on" : ""}`} aria-pressed={watched} aria-label={`${starLabel}: ${i.name}`} onClick={onWatch}>
                <Icon d={I.star} fill={watched ? "currentColor" : "none"} />
              </button>
            </Tip>
          </span>
        </span>
        <span className="ipd-fx">
          <span><span className="ipd-k">Open date</span><span className="ipd-v ipd-num">{fmtDate(i.opensOn)}</span></span>
          <span><span className="ipd-k">Close date</span><span className="ipd-v ipd-num">{fmtDate(i.closesOn)}</span></span>
          <span><span className="ipd-k">Listing date</span><span className="ipd-v ipd-num" title={i.listsOn ? undefined : "The listing date has not been announced yet"}>{i.listsOn ? fmtDate(i.listsOn) : "TBA"}</span></span>
        </span>
        <span className="ipd-jr" aria-hidden="true">
          <span className="ipd-jr__f" style={{ width: `${prog}%` }} />
          <i className={daysBetween(today, i.opensOn) <= 0 ? "is-d" : ""} style={{ left: "0%" }} />
          <i className={daysBetween(today, i.closesOn) <= 0 ? "is-d" : ""} style={{ left: "50%" }} />
          <i className={i.listsOn && daysBetween(today, i.listsOn) <= 0 ? "is-d" : ""} style={{ left: "100%" }} />
          <span className="ipd-jr__t" style={{ left: `${prog}%` }}>Today</span>
        </span>
        <span className="ipd-fx">
          <span><span className="ipd-k">Issue size</span><span className="ipd-v ipd-num">{crore(i.issueSizeCr)}</span></span>
          <span><span className="ipd-k">{priceLabel(i)}</span><span className="ipd-v ipd-num">{price(i)}</span></span>
          <span><span className="ipd-k">Lot size</span><span className="ipd-v ipd-num">{i.lotSize ? lots(i.lotSize) : "—"}</span></span>
        </span>
        <span className="ipd-lotline">{i.lotSize && i.minInvestment ? `1 lot at upper band ${inr(i.minInvestment)} · ${lots(i.lotSize)} shares`
          : i.lotSize ? "Price band not announced yet" : "Lot size not announced yet"}</span>
      </span>
      <span className="ipd-foot ipd-cb">
        <span className="ipd-foot__main">
          <span className="ipd-foot__k">{upcoming ? "Bidding opens" : <>Subscribed<span className="ipd-act ipd-fi"><Info g={SUBSCRIBED} /></span></>}</span>
          <span className="ipd-foot__v ipd-num" style={{ color: upcoming || subs == null ? "var(--ipd-tx)" : subs >= 1 ? "var(--ipd-pos)" : "var(--ipd-warn)" }}>
            {upcoming ? fmtDay(i.opensOn) : subs == null ? "—" : subs.toFixed(2) + "x"}</span>
          {!upcoming && (subs == null ? <span className="ipd-foot__s">Bid count not recorded yet</span> : <Meter width={subsWidth(subs)} className="ipd-meter--card" />)}
          <span className="ipd-foot__s ipd-num">GMP (unofficial) {i.gmp ? gmpText(i.gmp) : "— not recorded"}</span>
        </span>
        <span className="ipd-foot__end">
          <button type="button" className={`ipd-cmpb ipd-act ${inCompare ? "is-on" : ""}`} aria-pressed={inCompare} aria-label={`${inCompare ? "Comparing" : "Compare"}: ${i.name}`} onClick={onCompare}
            disabled={!inCompare && compareFull} title={!inCompare && compareFull ? "Three are picked: remove one from the tray first" : undefined}>{inCompare ? "✓ Comparing" : "+ Compare"}</button>
          <span className="ipd-act"><ReadDrhp id={i.recordId} name={i.name} className="ipd-btn ipd-btn--sm" /></span>
          <span className="ipd-go">View details <span aria-hidden="true">→</span></span>
        </span>
      </span>
    </div>
  );
}
