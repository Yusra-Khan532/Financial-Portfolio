// Task #786 (search plan Phase 5): on a ratio or metric term's own page, "Example from listed companies": the term's formula worked through on two
// listed companies' stored figures, each figure with its year (and the price day for price-based ones), the source and a link to the company.
// The words come from GET /api/glossary/{term}/examples (backend/finlit/glossary_examples.py), the same answer the crawler page prints
// (seo.term_examples), so people and search engines read the same text. Nothing is drawn while it loads, on an error, or when the term has no
// example (a missing figure means no example, never a guess). Describes only: no word here judges a figure.
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { apiGet } from "../../lib/api";
import "../p1.css";
import "./gloss.css";

export type GlossInput = { label: string; value: string };
export type GlossExample = { symbol: string; name: string; sector: string; inputs: GlossInput[]; working: string; result: string; sentence: string; source: string };
export type GlossAnswer = { term: string; title: string; rule: string; note: string; asOf: string | null; examples: GlossExample[] };

/** The terms that have an example (the backend's glossary_examples.RECIPES; a backend test keeps the two lists equal), so no other term page asks. */
export const EXAMPLE_TERMS: ReadonlySet<string> = new Set([
  "return-on-equity-roe", "return-on-capital-employed-roce", "return-on-assets-roa", "debt-to-equity-ratio-d-e",
  "current-ratio", "quick-ratio-acid-test", "operating-margin-opm", "net-margin-profit-margin",
  "earnings-per-share-eps", "price-to-earnings-ratio-p-e", "earnings-yield", "price-to-book-ratio-p-b",
  "book-value-per-share", "interest-coverage-ratio", "asset-turnover", "free-cash-flow-fcf",
  "net-debt", "enterprise-value-ev", "cash-conversion-cfo-to-profit", "working-capital",
  "ebit-and-ebit-margin", "cagr-compound-annual-growth-rate",
]);

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2026-12-18" -> "18 Dec 2026", as the crawler page says it (seo.say_day). */
export const sayDay = (iso: string | null) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || "");
  return m ? `${Number(m[3])} ${MONTHS[Number(m[2]) - 1]} ${m[1]}` : "";
};

export function GlossExamples({ id }: { id: string }) {
  const q = useQuery<GlossAnswer>({
    queryKey: ["glossary-examples", id],
    queryFn: () => apiGet<GlossAnswer>(`/api/glossary/${encodeURIComponent(id)}/examples`),
    staleTime: 3_600_000, retry: false,
  });
  const data = q.data;
  if (!data || !data.examples?.length) return null;
  const day = sayDay(data.asOf);
  return (
    <div className="p1-root" data-p1="gloss">
      <section className="p1-gp p1-gx" aria-label={data.title}>
        <span className="p1-gk">{data.title}</span>
        <p className="p1-gnote">{day ? `Worked out on ${day} from figures FinLit stores. ` : "Worked out from figures FinLit stores. "}{data.rule}</p>
        {data.examples.map((x) => (
          <article key={x.symbol} className="p1-gxc" aria-label={`${x.name} (${x.symbol})`}>
            <h3 className="p1-gxh">{x.name} ({x.symbol}), {x.sector}</h3>
            <ul>{x.inputs.map((i) => <li key={i.label}>{i.label}: <b>{i.value}</b></li>)}</ul>
            <p className="p1-gxw">Working: {x.working}</p>
            <p className="p1-gxs">{x.sentence} Source: {x.source}{" "}
              <Link className="p1-gl" to={`/stocks/${encodeURIComponent(x.symbol)}`}>{x.name} share price, financials and results<span aria-hidden="true"> →</span></Link></p>
          </article>
        ))}
        <p className="p1-gnote">{data.note}</p>
      </section>
    </div>
  );
}
