// Task #714 (the pack's components/ReadyToRead.jsx): the newest calls that have both a deck and an AI summary, in a row that scrolls sideways. Read
// from the server with has=ppt,summary, so the row is the real newest six whatever filters are on below.
import { dayShort, initials, type DeckCall } from "./calls";
import { Tile, TypeBadge } from "./parts";

export function ReadyToRead({ calls, onOpen }: { calls: DeckCall[]; onOpen: (id: string, el: HTMLElement) => void }) {
  const ready = calls.filter((c) => c.hasDeck && c.hasAiSummary).slice(0, 6);
  if (!ready.length) return null;
  return (
    <section aria-labelledby="cdw-ready-h">
      <div className="cdw-sechead">
        <h2 id="cdw-ready-h" className="cdw-h2">Ready to read</h2>
        <span className="cdw-hint">Latest calls with both a deck and an AI summary · scroll for more →</span>
      </div>
      <div className="cdw-spotrow">
        {ready.map((c) => (
          <button key={c.id} type="button" className="cdw-card cdw-spot" onClick={(e) => onOpen(c.id, e.currentTarget)}>
            <span className="cdw-spot__head">
              <Tile>{initials(c.company)}</Tile>
              <span className="cdw-spot__id">
                <span className="cdw-name">{c.company}</span>
                <span className="cdw-meta cdw-num">{c.symbol} · {dayShort(c.date)}</span>
              </span>
            </span>
            <span className="cdw-row">
              <TypeBadge type={c.type} />
              {c.time && <span className="cdw-tag cdw-num">{c.time} IST</span>}
              {c.quarter && <span className="cdw-tag">{c.quarter}</span>}
            </span>
            <span className="cdw-spot__inside">{c.intimationUrl ? "Deck · AI summary · NSE letter" : "Deck · AI summary"}</span>
            <span className="cdw-spot__go">Open deck &amp; summary <span aria-hidden="true">→</span></span>
          </button>
        ))}
      </div>
    </section>
  );
}
