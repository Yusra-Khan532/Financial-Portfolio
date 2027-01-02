// Task #716: the FAQ and the source card, the pack's src/components/HelpSection.jsx. The source card also says where the bulk & block deals and the
// anchor lock-ins went (the pack takes them off this page: "They will be a separate section"), so nobody loses them.
import { useState } from "react";
import { Link } from "react-router";
import { DISCLAIMER, FAQ, GMP_SOURCE_URL } from "./content";
import { DEALS_PAGE } from "../lib/deals";

export function HelpSection({ updatedLabel, fromProvider, deals = false }: { updatedLabel: string | null; fromProvider: boolean; deals?: boolean }) {
  const [open, setOpen] = useState<number | null>(null);
  const [disc, setDisc] = useState(false);
  return (
    <section className="ipd-lf ipd-help" aria-label="Help and source">
      <div className="ipd-card ipd-pad24">
        <h2 className="ipd-h2 ipd-mb8">Questions about this page</h2>
        {FAQ.map(([q, a], n) => (
          <div key={q} className="ipd-faq">
            <button type="button" className="ipd-acc" aria-expanded={open === n} aria-controls={`ipd-faq-${n}`} onClick={() => setOpen(open === n ? null : n)}>{q}<span aria-hidden="true">{open === n ? "−" : "+"}</span></button>
            {open === n && <p id={`ipd-faq-${n}`}>{a}</p>}
          </div>
        ))}
      </div>
      <div className="ipd-card ipd-pad24 ipd-source">
        <h2 className="ipd-h2 ipd-mb8">Where this comes from</h2>
        Exchange data and the offer documents{fromProvider ? " (issue facts from the data provider)" : ""}, read {updatedLabel ?? "at a time the source did not record"}. GMP:{" "}
        <a className="ipd-lnk ipd-lnk--body" href={GMP_SOURCE_URL} target="_blank" rel="noopener noreferrer">InvestorGain</a> (unofficial). FinLit does not take IPO applications. Information only, not investment advice.{" "}
        <button type="button" className="ipd-lnk" aria-expanded={disc} onClick={() => setDisc(!disc)}>{disc ? "Less" : "Source & disclaimer"}</button>
        {disc && <span className="ipd-disc">{DISCLAIMER}</span>}
        {deals ? <span className="ipd-moved">The deals are NSE's bulk, block and short-selling files; each trade NSE lists in two files is counted once. <Link className="ipd-lnk ipd-lnk--body" to="/ipo">← IPO dashboard</Link></span>
          : <span className="ipd-moved">Bulk &amp; block deals and anchor lock-ins are in Markets: <Link className="ipd-lnk ipd-lnk--body" to={DEALS_PAGE}>Block and Bulk Deals →</Link></span>}{/* task #751 E1: their own Markets page */}
      </div>
    </section>
  );
}
