// Task #714 (the pack's components/HelpSection.jsx): the questions about this page and the source / disclaimer card. The source and the disclaimer are
// the server's own words (GET /api/concalls: source, disclaimer); the disclaimer is always on screen, the full source line opens below it.
import { useState } from "react";
import { FAQ } from "./content";

export function HelpSection({ readAt, source, disclaimer }: { readAt: string | null; source: string | null; disclaimer: string | null }) {
  const [open, setOpen] = useState<number | null>(null);
  const [disc, setDisc] = useState(false);
  const disclaim = disclaimer || "Describes what the company said on its call, from its own filings; not a recommendation. Information only, not investment advice.";
  return (
    <section className="cdw-help" aria-label="Help and source">
      <div className="cdw-card">
        <h2 className="cdw-h2 cdw-help__h">Questions about this page</h2>
        {FAQ.map(([q, a], i) => (
          <div key={q} className="cdw-faq">
            <button type="button" className="cdw-acc" aria-expanded={open === i} aria-controls={`cdw-faq-${i}`} onClick={() => setOpen(open === i ? null : i)}>
              {q}<span aria-hidden="true">{open === i ? "−" : "+"}</span>
            </button>
            {open === i && <p id={`cdw-faq-${i}`}>{a}</p>}
          </div>
        ))}
      </div>
      <div className="cdw-card cdw-source">
        <h2 className="cdw-h2 cdw-help__h cdw-source__h">Where this comes from</h2>
        Companies’ own filings with NSE{readAt ? `, read ${readAt}` : ""}. {disclaim}{" "}
        <button type="button" className="cdw-link" aria-expanded={disc} onClick={() => setDisc(!disc)}>{disc ? "Less" : "Source & disclaimer"}</button>
        {disc && (
          <span className="cdw-source__full">
            Source: {source || "the companies’ own filings with NSE"}. Dates and times are as the companies’ letters state them (IST). {disclaim}
          </span>
        )}
      </div>
    </section>
  );
}
