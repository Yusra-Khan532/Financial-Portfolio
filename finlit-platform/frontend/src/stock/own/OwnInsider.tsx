// Company report, section 12 Ownership, tab "Insider & SAST trades" (task #842, FinLit AI A10): the company's insider trades (SEBI Form C) and
// large-holding changes (Regulation 29) as filed with the exchange, read by FinLit from the filings and kept only when the form's own sum agrees
// (held before plus or minus traded equals held after). Who and what as filed; describes what was disclosed, never a signal.
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "../../lib/api";
import { MINUS, nf } from "../../lib/format";
import { dayIn } from "../../lib/deals";
import "../../styles/ipo-all.css";   // the .ia-t table (its cells' second line, sticky heads), as on the IPO page
import "../../styles/deals.css";

export type InsiderRow = { id: number; form: "pit_form_c" | "sast_29_1" | "sast_29_2"; formName: string; person: string | null; category: string | null;
  promoter: boolean | null; direction: "acquired" | "disposed"; how: string | null; mode: string | null; shares: number; valueRs: number | null;
  beforePct: number | null; afterPct: number | null; tradeFrom: string | null; tradeTo: string | null; filed: string; link: string | null };
export type InsiderResp = { symbol: string; rows: InsiderRow[]; total: number; since: string | null; note: string };

export const CATEGORY: Record<string, string> = { promoter: "Promoter", promoter_group: "Promoter group", director: "Director", kmp: "Key managerial person",
  designated_person: "Designated person", employee: "Employee", immediate_relative: "Immediate relative", other: "Other" };
export const HOW: Record<string, string> = { purchase: "Purchase", sale: "Sale", gift: "Gift", esop: "ESOP", allotment: "Allotment", conversion: "Warrant conversion",
  pledge: "Pledge", pledge_release: "Pledge released", invocation: "Pledge invoked", transfer: "Transfer", other: "Other" };

const pct = (v: number | null) => (v == null ? MINUS : nf(v, 2) + "%");

export function OwnInsider({ symbol, name = symbol }: { symbol: string; name?: string }) {
  const q = useQuery<InsiderResp>({ queryKey: ["insider", symbol], queryFn: () => apiGet(`/api/insider/${encodeURIComponent(symbol)}?limit=50`),
    staleTime: 10 * 60_000, retry: 1 });
  if (q.isLoading) return <div className="skeleton" style={{ height: 200 }} role="status" aria-label="Loading the insider trades" />;
  if (q.isError || !q.data) return <p className="faint">The insider and SAST trades could not be loaded. Please try again shortly.</p>;
  const d = q.data, rows = d.rows;
  return (
    <div className="bbd bbd-own ow-card">
      <p className="bbd-ol">{rows.length
        ? <><b>{nf(d.total, 0)}</b> insider and SAST {d.total === 1 ? "trade" : "trades"} disclosed for {name}{d.since ? ` since ${dayIn(d.since)}` : ""}; the latest {Math.min(rows.length, 20)} below.</>
        : <>FinLit has read no insider-trading or substantial-acquisition disclosure for {name} yet.</>}</p>
      {rows.length > 0 && <div className="bbd-cpt"><table className="ia-t"><caption className="sr-only">The latest insider and SAST trades in {symbol}</caption>
        <thead><tr><th scope="col">Date</th><th scope="col">Who</th><th scope="col">Action</th><th scope="col" className="r">Shares</th>
          <th scope="col" className="r">Holding</th><th scope="col">Filing</th></tr></thead>
        <tbody>{rows.slice(0, 20).map((r) => <tr key={r.id}>
          <td>{dayIn(r.tradeFrom || r.filed)}<small>{r.form === "pit_form_c" ? "Form C" : "Reg. 29"}</small></td>
          <td className="bbd-ct">{r.person || MINUS}<small>{r.category ? CATEGORY[r.category] || r.category : ""}</small></td>
          <td><span className={"bbd-b " + (r.direction === "acquired" ? "buy" : "sell")}>{r.direction === "acquired" ? "Acquired" : "Disposed"}</span>
            <small>{[r.how ? HOW[r.how] || r.how : null, r.mode].filter((x, i, a): x is string => !!x && a.findIndex((y) => (y || "").toLowerCase() === x.toLowerCase()) === i).join(" · ")}</small></td>
          <td className="r">{nf(r.shares, 0)}{r.valueRs != null && <small>₹{nf(r.valueRs, 0)} as filed</small>}</td>
          <td className="r">{pct(r.beforePct)} → {pct(r.afterPct)}</td>
          <td>{r.link ? <a href={r.link} target="_blank" rel="noopener noreferrer">{dayIn(r.filed)}</a> : dayIn(r.filed)}</td></tr>)}</tbody></table></div>}
      <p className="faint bbd-ol">Source: the insider trading (SEBI Form C) and substantial acquisition (Regulation 29) disclosures filed with the exchange,
        read by FinLit; each row is checked by the form's own sum. They describe what was disclosed; not a recommendation. Information only, not investment advice.</p>
    </div>
  );
}
