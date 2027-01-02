// Task #714 (the pack's components/DeckWall.jsx): the day-grouped grid of slide-shaped call cards. The whole card is one button that opens the call
// window; it reacts to keyboard focus as it does to hover.
import { Icon } from "../lib/icons";
import { CALL_TYPES } from "./content";
import { dayLabel, filedLabel, filedOn, groupByDay, initials, type DeckCall } from "./calls";
import { Tip, useNarrow } from "./parts";
import { PhoneCall } from "./PhoneCalls";
import { useRef } from "react";
import { useInfoPop } from "../components/Info";
import { InfoButton } from "../components/InfoButton";
import type { Glossary } from "../lib/api";

const nf = (n: number) => n.toLocaleString("en-IN");

/** Task #660 (26-i): the site's i (InfoButton) with the site's explanation popover, which opens on hover, focus or tap and closes on a tap outside. */
function LabelsInfo({ g, company }: { g: Glossary; company: string }) {
  const show = useInfoPop();
  const touch = useRef(false);
  return (
    <InfoButton label={`What the Deck and AI summary labels mean for ${company}`} onPointerDown={(e) => { touch.current = e.pointerType === "touch" || e.pointerType === "pen"; }}
      onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)} onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)}
      onClick={(e) => { e.stopPropagation(); show(g, e.currentTarget, touch.current); }} />
  );
}

export function DeckCard({ call: c, index, selected, onOpen, showDate = false }: { call: DeckCall; index: number; selected: boolean; onOpen: (id: string, el: HTMLElement) => void; showDate?: boolean }) {
  const t = CALL_TYPES[c.type];
  const when = c.time ? `${c.time} IST` : "Time not in filing";
  const deckText = c.hasDeck ? "The company filed an investor presentation for this call." : c.deckWhy;
  const sumText = c.hasAiSummary ? "An AI summary of the call's filed transcript or presentation. Paid plan." : c.summaryWhy || "Not enough filed material for a summary yet.";
  // task #660 (26-i): the two labels' meaning also sits behind an i that opens on tap (the hover tips stay for the mouse). The card is one button, and
  // a button cannot hold another, so the i sits beside it, over the card's corner next to the labels.
  return (
    <div className="cdw-dk">
    <button
      type="button"
      className={`cdw-card cdw-deck cdw-deck--${t.key}${selected ? " is-sel" : ""}`}
      style={{ animationDelay: `${Math.min(index, 16) * 22}ms` }}
      onClick={(e) => onOpen(c.id, e.currentTarget)}
      data-call={c.id}
      aria-label={`${c.company}, ${t.label}, ${dayLabel(c.date)}. ${filedLabel(c)}.`}
    >
      <span className="cdw-slide">
        <span className="cdw-slide__bar" />
        <span className="cdw-slide__top">
          <span className="cdw-slide__type">{t.label}</span>
          <span className="cdw-slide__q cdw-num">{c.quarter || "Quarter not stated"}</span>
        </span>
        <span className="cdw-slide__bottom">
          <span className="cdw-slide__ini cdw-num">{initials(c.company)}</span>
          <span className="cdw-slide__lines" aria-hidden="true"><i /><i /><i /></span>
        </span>
        <span className="cdw-peek" aria-hidden="true"><span>{filedLabel(c)}</span><span>Open call →</span></span>
      </span>
      <span className="cdw-deck__body">
        <span className="cdw-deck__id">
          <span className="cdw-name">{c.company}</span>
          <span className="cdw-meta cdw-num" title={c.time ? "IST, as the company's letter states it" : c.timeWhy}>
            {c.symbol}{showDate ? ` · ${filedOn(c.date) ?? "Date not stated"}` : ""} · {when}
          </span>
        </span>
        <span className="cdw-row">
          <Tip text={deckText}>
            <span className={`cdw-badge ${c.hasDeck ? "cdw-badge--on" : "cdw-badge--off"}`}><Icon name="monitor" size={16} />{c.hasDeck ? "Deck" : "No deck"}</span>
          </Tip>
          <Tip right text={sumText}>
            <span className={`cdw-badge ${c.hasAiSummary ? "cdw-badge--on" : "cdw-badge--off"}`}><Icon name="sparkle" size={16} />{c.hasAiSummary ? "AI summary" : "No summary"}</span>
          </Tip>
          {c.mine ? <span className="cdw-tag cdw-tag--mine">{c.mine === "portfolio" ? "Portfolio" : "Watchlist"}</span> : null}
        </span>
      </span>
    </button>
    <span className="cdw-dkinfo"><LabelsInfo company={c.company} g={{ key: "cdw-labels-" + c.id, label: "Deck and AI summary", what: "", lines: [{ k: c.hasDeck ? "Deck:" : "No deck:", t: deckText || "" }, { k: c.hasAiSummary ? "AI summary:" : "No summary:", t: sumText }] }} /></span>
    </div>
  );
}

/** The calls, grouped by day; undated calls are always the last group. `days`: the server's count of each day over the whole filtered list. With the
 *  list sorted by company (A–Z) there are no day headings and each card shows its date. */
export function DeckWall({ calls, selectedId, onOpen, onOnlyDay, dayFiltered, days, flat = false }: {
  calls: DeckCall[]; selectedId: string | null; onOpen: (id: string, el: HTMLElement) => void; onOnlyDay: (day: string) => void; dayFiltered: boolean;
  days?: Record<string, number>; flat?: boolean;
}) {
  let i = 0;
  // task #660 (P11): on a phone one plain list, five calls to a screen; each says its own day, so the days need no headings
  const phone = useNarrow(720);
  if (phone) return <ul className="pl660" aria-label="Calls">{calls.map((c) => <li key={c.id} className="pl660-it"><PhoneCall call={c} selected={selectedId === c.id} onOpen={onOpen} /></li>)}</ul>;
  if (flat) {
    return (
      <div className="cdw-grid" role="list" aria-label="Calls by company">
        {calls.map((c) => <div role="listitem" key={c.id} className="cdw-cell"><DeckCard call={c} index={i++} selected={selectedId === c.id} onOpen={onOpen} showDate /></div>)}
      </div>
    );
  }
  return (
    <>
      {groupByDay(calls).map((g) => {
        const n = days?.[g.key === "none" ? "" : g.key] ?? g.rows.length;
        const label = g.key === "none" ? "Date not stated in the filing" : dayLabel(g.key);
        return (
          <section key={g.key} className="cdw-dayg" aria-label={label}>
            <div className="cdw-day">
              <h3 className="cdw-day__label">{label}</h3>
              <span className="cdw-day__rule" />
              {g.key !== "none" && !dayFiltered && (
                <button type="button" className="cdw-day__only" onClick={() => onOnlyDay(g.key)} title={`Show only ${label}`}>Show only this day</button>
              )}
              <span className="cdw-hint cdw-num">{nf(n)} {n === 1 ? "call" : "calls"}</span>
            </div>
            <div className="cdw-grid" role="list">
              {g.rows.map((c) => <div role="listitem" key={c.id} className="cdw-cell"><DeckCard call={c} index={i++} selected={selectedId === c.id} onOpen={onOpen} /></div>)}
            </div>
          </section>
        );
      })}
    </>
  );
}
