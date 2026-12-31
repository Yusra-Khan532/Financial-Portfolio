import { useIndices } from "../lib/indices";
import { nf, MINUS, dateIN, fmtTime } from "../lib/format";
import { capFirst } from "../lib/dots";

/** Task #960: the day's closing levels are known only after the closing auction (3:30 to 3:40 pm IST since 7 Dec 2026), from 3:50 pm (backend finlit/indices.py
 *  FINAL_FROM). True while `asOf` is today and that moment has not come: the levels are the last prices, not the close. */
export function beforeClose(asOf: string | null | undefined, now = new Date()): boolean {
  const ist = new Date(now.getTime() + 330 * 60_000).toISOString();
  return asOf?.slice(0, 10) === ist.slice(0, 10) && ist.slice(11, 16) < "15:50";
}

/** The strip's status word (task #631 D3/M3). Live levels: "LIVE · 3:59 pm IST". Market shut: "Close · 8 Dec". Market open but no live level yet (Dhan's
 *  reading missing or older than 3 minutes): "Open · 8 Dec close", so it agrees with "Market open" elsewhere and still says the levels are that close.
 *  Trading over but the close not known yet (`early`): "Last prices · 8 Dec, 3:38 pm IST", the words of the Indices page. */
export function tapeLabel(live: boolean, marketOpen: boolean, asOf: string | null | undefined, hhmm: string | null, early = false): { text: string; title: string } {
  if (live) return { text: `LIVE${hhmm ? " · " + hhmm : ""}`, title: "Levels are live during the market session" };
  const day = asOf ? capFirst(dateIN(asOf, { day: "numeric", month: "short" })) : null;
  if (marketOpen) return { text: day ? `Open · ${day} close` : "Open · last close", title: `The market is open. Live levels have not come in yet, so these are the closing levels${day ? ` of ${day}` : ""}.` };
  if (early && day) return { text: `Last prices · ${day}${hhmm ? ", " + hhmm : ""}`, title: "Trading has ended; the day's closing levels follow the closing auction" };
  return { text: day ? `Close · ${day}${hhmm ? ", " + hhmm : ""}` : "Last close", title: "Last close; live levels return when the market opens" };
}

/** Market strip at the top of every page: the key indices (NIFTY 50, SENSEX, Bank, Midcap, Smallcap, IT, VIX) from /api/indices,
 *  refreshed every minute. Hidden until the levels arrive. */
export function Tape() {
  const idx = useIndices();
  const items = (idx.data?.key || []).map((c) => idx.data?.items.find((r) => r.code === c)).filter((r) => r && r.close != null)
    .map((r) => ({ name: r!.name.replace(/^nifty/i, "NIFTY").replace(/^bse /i, ""), price: r!.close as number, c: r!.changePct }));
  if (!items.length) return null;
  const row = [...items, ...items];
  const live = !!idx.data?.live && !!idx.data?.marketOpen, asOf = idx.data?.asOf;
  const at = idx.data?.items.find((r) => (idx.data?.key || []).includes(r.code) && r.source === "dhan" && r.time)?.time;   // when Dhan last updated the levels
  const hhmm = at ? fmtTime(at) || null : null;   // "3:59 pm IST" (task #542: one time form)
  const label = tapeLabel(live, !!idx.data?.marketOpen, asOf, hhmm, beforeClose(asOf));
  return (
    <div className="tape" aria-label="Market snapshot">
      <span className={"tape-st" + (live ? " live" : "")} title={label.title}>{label.text}</span>
      <div className="tape-track">
        {row.map((i, k) => (
          <span key={k} aria-hidden={k >= items.length || undefined}><b>{i.name}</b>{nf(i.price)}{" "}
            {i.c == null ? <span title="Today's move is not known">{MINUS}</span>
              : <span className={i.c > 0 ? "u" : i.c < 0 ? "d" : ""}>{i.c > 0 ? "▲ +" : i.c < 0 ? "▼ " + MINUS : ""}{nf(Math.abs(i.c))}%</span>}</span>
        ))}
      </div>
    </div>
  );
}
