// Task #890 (FinLit AI A14, UPGRADE-PLAN.md L4, step b): the Key highlights box at the top of a deep report. The server builds it by code from the
// night's figures and facts (backend finlit/learn/highlights.py): five to seven figures (eight in a bank box, with its net interest income; three or more for a group of 1 to 4 companies), each with its period and source; nothing here computes a
// figure. A list of terms and values, so a screen reader reads each figure with its label and period. Styles: styles/learn890b.css (lkh-).
import { day } from "./learnApi";
import "../styles/learn890b.css";

export type Highlight = { key: string; label: string; value: string; period: string; source: string };
export type Highlights = { items: Highlight[]; as_of: string | null };

export function HighlightsBox({ box }: { box?: Highlights | null }) {
  if (!box || box.items.length === 0) return null;
  const sources = [...new Set(box.items.map((i) => i.source))];
  return (
    <section className="lkh" aria-labelledby="lkh-h">
      <h2 id="lkh-h" className="lkh-h">Key highlights in figures{box.as_of ? <span className="lkh-on"> · prices of {day(box.as_of)}</span> : null}</h2>
      <dl className="lkh-grid">
        {box.items.map((i) => (
          <div key={i.key} className="lkh-item" data-key={i.key}>
            <dt>{i.label}</dt>
            <dd className="lkh-v">{i.value}</dd>
            <dd className="lkh-p">{i.period}</dd>
          </div>))}
      </dl>
      <p className="lkh-src">Worked out by FinLit's code from its own data; no figure is written by a model. Sources: {sources.join("; ")}.</p>
    </section>
  );
}
