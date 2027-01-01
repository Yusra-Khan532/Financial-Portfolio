// Task #660 (P11, the preview approved on 29 Dec 2026): on a phone each call was a slide-shaped card about 190 px tall, two to a screen. Here a call is its
// company, its day, time and quarter, and a button for each thing that can be opened: Summary, Deck, Audio. What is not known is left out of the line;
// the call's own window says why (and says there whether it was an earnings or an investor call). The name opens that window.
import { ExtMark } from "../lib/icons";
import { CALL_TYPES } from "./content";
import { dayLabel, dayShort, type DeckCall } from "./calls";
import "../styles/phoneLists660.css";

/** "Thu, 31 Dec · 4:00 pm · Q2 FY27", each part only when it is known. Pure. */
export const callLine = (c: Pick<DeckCall, "date" | "time" | "quarter">): string => [dayShort(c.date), c.time, c.quarter].filter(Boolean).join(" · ");

export function PhoneCall({ call: c, selected, onOpen }: { call: DeckCall; selected: boolean; onOpen: (id: string, el: HTMLElement) => void }) {
  const audio = c.raw.listen?.audio ?? c.raw.listen?.page;
  const any = c.hasAiSummary || (c.hasDeck && c.deckUrl) || audio;
  return (
    <div className={"pl660-call" + (selected ? " is-sel" : "")}>
      <button type="button" className="pl660-name" data-call={c.id} aria-label={`${c.company}, ${CALL_TYPES[c.type].label}, ${dayLabel(c.date)}. Open the call.`} onClick={(e) => onOpen(c.id, e.currentTarget)}>
        <b>{c.company}</b>
        <small>{callLine(c)}{c.mine ? ` · In your ${c.mine}` : ""}</small>
      </button>
      {any ? <div className="pl660-bt">
        {c.hasAiSummary && <button type="button" className="pl660-b" aria-label={`AI summary of the ${c.company} call`} onClick={(e) => onOpen(c.id, e.currentTarget)}>Summary</button>}
        {c.hasDeck && c.deckUrl && <a className="pl660-b" href={c.deckUrl} target="_blank" rel="noopener noreferrer" aria-label={`Investor presentation of ${c.company}, PDF`}>Deck<ExtMark /></a>}
        {audio && <a className="pl660-b" href={audio} target="_blank" rel="noopener noreferrer" aria-label={`Recording of the ${c.company} call`}>Audio<ExtMark /></a>}
      </div> : <small className="pl660-none">Nothing to open yet: tap the name for the reason</small>}
    </div>);
}
