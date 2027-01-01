// Task #660 (X4, the preview approved on 29 Dec 2026): on a phone the deals are a list, not a table that slides sideways (the client, the side and the
// value were off the screen). Each deal says the company in full with the value, who bought or sold, and whether it is a block or a bulk deal, on which
// exchange and on which day. A tap opens the rest: the price, the quantity, the share of the company, the move since, and the client as filed.
// The company's name is the site's own list's (GET /api/stocks/search-index, by symbol): the deals file cuts names ("Dixon Techno (India)").
import { useMemo, useState } from "react";
import { Link } from "react-router";
import { useSearchIndex } from "../lib/api";
import { withoutLtd } from "../lib/companyNames";
import { ABBREV } from "../lib/displayName";
import { dayIn, type Deal } from "../lib/deals";
import { cr2 } from "./model";
import "../styles/phoneLists660.css";

const nf = (n: number) => n.toLocaleString("en-IN");
/** Words of client names that are written in capitals, beside the site's own list. */
const CAPS = /^(LLP|LP|RB|RRB|QE|BNP|HN|II|III|IV|VI|VII|MF|FPI|ODI|VCC|PCC|AIF|HUF|NK|BC|GVL)$/;

/** "NK SECURITIES RESEARCH PRIVATE LIMITED" → "NK Securities Research"; "GRAVITON RESEARCH CAPITAL LLP" → "Graviton Research Capital LLP". A name the filing
 *  wrote with small letters is kept as it is, without its ending. Pure. */
export function clientName(filed: string): string {
  const n = withoutLtd(filed.replace(/\s+/g, " ").trim()).replace(/\s+PTE\.?$/i, "").replace(/\bL P$/, "LP");
  if (/[a-z]/.test(n)) return n;
  return n.split(" ").map((w) => (CAPS.test(w) || ABBREV.has(w.replace(/[(),.]/g, "")) ? w : w.toLowerCase().replace(/(^|[-(&./])(\p{L})/gu, (_, p: string, c: string) => p + c.toUpperCase()))).join(" ").replace(/ (Of|And|The) /g, (x) => x.toLowerCase());
}
/** The value as the list says it: whole crores from 100, one decimal below. */
export const dealValue = (v: number | null): string => (v == null ? "Value not given" : "₹" + v.toLocaleString("en-IN", v >= 100 ? { maximumFractionDigits: 0 } : { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " Cr");
const move = (v: number) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(2) + "%";

export function PhoneDeals({ rows, onSymbol, onClient }: { rows: Deal[]; onSymbol: (symbol: string) => void; onClient: (key: string) => void }) {
  const idx = useSearchIndex(true).data;
  const names = useMemo(() => new Map((idx?.rows ?? []).map((r) => [String(r[0]), String(r[1])])), [idx]);
  const [open, setOpen] = useState<ReadonlySet<number>>(new Set());
  const toggle = (id: number) => setOpen((o) => { const n = new Set(o); if (!n.delete(id)) n.add(id); return n; });
  return (
    <ul className="pl660" aria-label="Deals matching the filters">
      {rows.map((d) => {
        const on = open.has(d.id), name = names.get(d.symbol) ?? d.name ?? d.symbol;
        return (
          <li key={d.id} className="pl660-it">
            <button type="button" className="pl660-row" aria-expanded={on} onClick={() => toggle(d.id)}>
              <span className="pl660-l"><b>{name}</b><b className="pl660-n">{dealValue(d.valueCr)}</b></span>
              <span className="pl660-l pl660-s"><span>{d.side && <b className={d.side === "buy" ? "pl660-buy" : "pl660-sell"}>{d.side === "buy" ? "Bought" : "Sold"}</b>} {d.client ? clientName(d.client) : "Client not published"}</span></span>
              <span className="pl660-l pl660-s"><span><span className="pl660-tag">{d.kind === "block" ? "Block" : "Bulk"}</span> {d.exchange}</span><span className="pl660-n">{dayIn(d.day)}</span></span>
            </button>
            {on && <div className="pl660-det">
              <dl>
                <dt>Price</dt><dd>{d.price != null ? "₹" + cr2(d.price) : "NSE published no price"}</dd>
                <dt>Quantity</dt><dd>{nf(d.qty)} shares</dd>
                <dt>Share of the company</dt><dd>{d.pctEquity != null ? d.pctEquity.toFixed(2) + "%" : "Its share count is not held"}</dd>
                <dt>Price now</dt><dd>{d.closeNow == null ? "No latest close held" : <>₹{cr2(d.closeNow)}{d.sinceDealPct != null ? `, ${move(d.sinceDealPct)} since the deal` : d.sinceNote?.startsWith("a split") ? ", split or bonus since" : ", not compared"}</>}</dd>
                {(d.alsoBulk || d.alsoBlock) && <><dt>Counted once</dt><dd>Also in the {d.alsoBulk ? "bulk" : "block"} list</dd></>}
                <dt>Client as filed</dt><dd>{d.client ?? "Not published"}</dd>
              </dl>
              <div className="pl660-bt">
                <Link className="pl660-b" to={`/stocks/${encodeURIComponent(d.symbol)}`}>Company report</Link>
                <button type="button" className="pl660-b" onClick={() => onSymbol(d.symbol)}>Only {d.symbol}</button>
                {d.client && d.clientKey && <button type="button" className="pl660-b" onClick={() => onClient(d.clientKey!)}>All deals by this client</button>}
              </div>
            </div>}
          </li>);
      })}
    </ul>);
}
