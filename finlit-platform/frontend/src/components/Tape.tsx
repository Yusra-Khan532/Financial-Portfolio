import { olderDate, useIndices } from "../lib/indices";
import { dShort } from "../lib/marketEvents";
import { nf, MINUS, dateIN, fmtTime } from "../lib/format";
import { capFirst } from "../lib/dots";

/** The strip's status word (task #631 D3/M3). Live levels: "LIVE · 3:59 pm IST". Market shut: "Close · 8 Dec". Market open but no live level yet (Dhan's
 *  reading missing or older than 3 minutes): "Open · 8 Dec close", so it agrees with "Market open" elsewhere and still says the levels are that close. */
export function tapeLabel(live: boolean, marketOpen: boolean, asOf: string | null | undefined, hhmm: string | null): { text: string; title: string } {
  if (live) return { text: `LIVE${hhmm ? " · " + hhmm : ""}`, title: "Levels are live during the market session" };
  const day = asOf ? capFirst(dateIN(asOf, { day: "numeric", month: "short" })) : null;
  if (marketOpen) return { text: day ? `Open · ${day} close` : "Open · last close", title: `The market is open. Live levels have not come in yet, so these are the closing levels${day ? ` of ${day}` : ""}.` };
  return { text: day ? `Close · ${day}${hhmm ? ", " + hhmm : ""}` : "Last close", title: "Last close; live levels return when the market opens" };
}

/** Market strip at the top of every page: the key indices (NIFTY 50, SENSEX, Bank, Midcap, Smallcap, IT, VIX) from /api/indices,
 *  refreshed every minute. Hidden until the levels arrive. */
export function Tape() {
  const idx = useIndices();
  const items = (idx.data?.key || []).map((c) => idx.data?.items.find((r) => r.code === c)).filter((r) => r && r.close != null)
    .map((r) => ({ name: r!.name.replace(/^nifty/i, "NIFTY").replace(/^bse /i, ""), price: r!.close as number, c: r!.changePct ?? 0, d: olderDate(idx.data, r) }));
  if (!items.length) return null;
  const row = [...items, ...items];
  const live = !!idx.data?.live && !!idx.data?.marketOpen, asOf = idx.data?.asOf;
  const at = idx.data?.items.find((r) => (idx.data?.key || []).includes(r.code) && r.source === "dhan" && r.time)?.time;   // when Dhan last updated the levels
  const hhmm = at ? fmtTime(at) || null : null;   // "3:59 pm IST" (task #542: one time form)
  return (
    <div className="tape" aria-label="Market snapshot">
      <span className={"tape-st" + (live ? " live" : "")} title={tapeLabel(live, !!idx.data?.marketOpen, asOf, hhmm).title}>{tapeLabel(live, !!idx.data?.marketOpen, asOf, hhmm).text}</span>
      <div className="tape-track">
        {row.map((i, k) => (
          <span key={k} aria-hidden={k >= items.length || undefined}><b>{i.name}</b>{i.d && `${dShort(i.d)}: `}{nf(i.price)}{" "}
            <span className={i.c > 0 ? "u" : i.c < 0 ? "d" : ""}>{i.c > 0 ? "▲ +" : i.c < 0 ? "▼ " + MINUS : ""}{nf(Math.abs(i.c))}%</span></span>
        ))}
      </div>
    </div>
  );
}
