// Task #748 P7 (the Dashboard developer pack of 16 Dec 2026, 01 "FAQ and footer", answers in 02 "FAQ (9)"): nine questions in two columns (one on a
// phone), rows at least 44 px, "+" to open; several can be open. The words are the pack's; the two that name a live fact take it from the data: the
// NAV date of the member's funds (answer 1), and which global figure is greyed out (answer 8: Brent's own question while its feed is stale, a general
// one otherwise, since Brent now reads from the front-month futures, data fix D-03). The site footer (task #725) stays under the page.
import { useId, useState } from "react";
import { useGlobalMarkets } from "../GlobalMarkets";
import { dm, isStale } from "../../../lib/fdGlobal";
import { istDay } from "../../../lib/fdBrief";

export type QA = { q: string; a: string };

/** The nine questions and answers. `navOn`: the NAV date of the member's funds; `stale`: a greyed-out global figure ({ label, on }) or null. */
export function faqItems(navOn: string | null, stale: { label: string; on: string } | null): QA[] {
  return [
    { q: "Why is “Your money today” different from my broker app?",
      a: `FinLit uses live exchange prices for shares and ETFs and the latest NAV${navOn ? ` (${dm(navOn)})` : ""} for mutual funds. Brokers may show yesterday’s close until they refresh.` },
    // the owner's decision of 18 Dec 2026 (task #748): the five Prism words of the site, not the pack's four ("Weak (below 50)"); the edges to one decimal,
    // as the Dashboard shows Prism (79.6 reads Healthy)
    { q: "What is the fundamental score?",
      a: "The Prism Fundamental score, out of 100, reads a company’s reported fundamentals: Strong (80+), Healthy (65–79.9), Average (50–64.9), Weak (35–49.9) or Poor (below 35). It describes; it does not recommend." },
    { q: "How do I see only one portfolio?",
      a: "Use the “All portfolios” picker just above the table in Your money. The summary, table and movers switch to that portfolio." },
    { q: "What do Short-term and Long-term trend mean?",
      a: "They read the price trend over days–weeks (short) and months (long): Strong uptrend, Uptrend, Sideways, Downtrend or Strong downtrend." },
    { q: "What is a peer label?",
      a: "Leader, In line or Laggard: how a stock’s 12-month price move compares with companies in the same peer group. It describes the past only." },
    { q: "Can I fold or hide a section?",
      a: "Yes. Tap a section title to fold it, or open Customise to hide sections and choose which start folded. Long lists show the top few; See all opens the full list with search." },
    { q: "Where do index and breadth figures come from?",
      a: "NSE and BSE feeds through FinLit’s data platform, live during market hours. Each figure shows its time." },
    stale
      ? { q: `Why is ${stale.label} greyed out?`, a: `Its feed last updated on ${dm(stale.on)}. FinLit greys out any figure older than its normal update time instead of showing it as today’s.` }
      : { q: "Why would a figure be greyed out?", a: "When its feed has not updated within its normal time. FinLit greys out any figure older than its normal update time instead of showing it as today’s." },
    { q: "Is anything here a buy or sell call?",
      a: "No. FinLit is not a SEBI-registered research analyst. Everything on this page is information, not investment advice." },
  ];
}

export function FdFaq({ navOn }: { navOn: string | null }) {
  const gm = useGlobalMarkets(), today = istDay();
  const row = (gm.data?.rows ?? []).find((r) => r.key === "brent" && isStale(r, today)) ?? (gm.data?.rows ?? []).find((r) => isStale(r, today));
  const when = row ? (row.as_of ?? row.asOf) : null;
  const items = faqItems(navOn, row && when ? { label: row.label.charAt(0).toUpperCase() + row.label.slice(1), on: when } : null);
  const [open, setOpen] = useState<Set<number>>(() => new Set());
  const uid = useId();
  const flip = (i: number) => setOpen((s) => { const n = new Set(s); if (n.has(i)) n.delete(i); else n.add(i); return n; });
  return (
    <section className="fd-faq" aria-labelledby={`${uid}-h`}>
      <h2 id={`${uid}-h`} className="fd-faq-h">Questions about this page</h2>
      <div className="fd-faq-g">
        {items.map((it, i) => {
          const on = open.has(i), id = `${uid}-a${i}`;
          return (
            <div key={i} className={"fd-faq-r" + (on ? " on" : "")}>
              <h3><button type="button" aria-expanded={on} aria-controls={id} onClick={() => flip(i)}>
                <span>{it.q}</span><i aria-hidden="true">{on ? "−" : "+"}</i></button></h3>
              <p id={id} hidden={!on}>{it.a}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
