// Task #621, pack 06 (Glossary parts): two parts on a term card, after "How FinLit measures it": Where to find it on FinLit (1 to 3 places,
// each with a link) and Worked example (3 to 5 numbered steps with made-up round numbers, ending with the result). The words live with each
// term in backend/finlit/normalize/glossary_data.json (fields `where` and `example`, checked on save by backend/finlit/normalize/glossary_parts.py).
// An empty field hides its part. Behind the p1_gloss switch (lib/features): off, the card is exactly as before.
import { Fragment, useSyncExternalStore } from "react";
import { Link } from "react-router";
import { useFeature } from "../../lib/features";
import { visits } from "../../lib/recentVisits";
import type { Term } from "../../lib/glossary";
import "../p1.css";
import "./gloss.css";
import "../../styles/glossary660ab.css";   // task #660 AB (SW-6): the glossary page's search input fills its bar (Glossary.tsx imports this module)
import { NewTag } from "../../components/NewTag";

export const EXAMPLE_NOTE = "Made-up round numbers, not a real company.";
const FALLBACK = { symbol: "TCS", name: "TCS" };

/** The company a "Company report" place opens: the one this reader opened last in this browser, else TCS (the pack's rule). */
export function lastCompany(list = visits.get()): { symbol: string; name: string } {
  const v = list.find((x) => x.k === "stock" && /^[A-Z0-9&.-]{1,20}$/i.test(x.id));
  return v ? { symbol: v.id.toUpperCase(), name: v.id.toUpperCase() } : FALLBACK;
}

/** "**x**" in a step marks a result, drawn bold. Everything else is plain text. */
function Step({ s }: { s: string }) {
  return <>{s.split(/(\*\*[^*]+\*\*)/).map((p, i) => (p.startsWith("**") && p.endsWith("**") && p.length > 4 ? <b key={i}>{p.slice(2, -2)}</b> : <Fragment key={i}>{p}</Fragment>))}</>;
}

const snap = () => JSON.stringify(lastCompany());

export function GlossParts({ t }: { t: Term }) {
  const on = useFeature("p1_gloss");
  const co = JSON.parse(useSyncExternalStore(visits.subscribe, snap, snap)) as { symbol: string; name: string };
  const where = t.where?.length ? t.where : null, example = t.example?.length ? t.example : null;
  if (!on || (!where && !example)) return null;
  return (
    <div className="p1-root" data-p1="gloss">
      {where && (
        <section className="p1-gp" aria-label="Where to find it on FinLit">
          <span className="p1-gk">Where to find it on FinLit<NewTag of="glossaryParts" className="p1-new" quiet /></span>
          <ul>{where.map((w) => {
            const report = w.href.includes("{company}");
            const to = w.href.replace("{company}", encodeURIComponent(co.symbol));
            return (
              <li key={w.label + w.href}><b>{w.label}:</b> {w.code ? <>type <code className="p1-gc">{w.code}</code> to </> : null}{w.code ? w.text.replace(/^type it to /, "") : w.text}{" "}
                <Link className="p1-gl" to={to}>{report ? `Open ${co.name}` : "Open"}<span aria-hidden="true"> →</span></Link></li>
            );
          })}</ul>
        </section>
      )}
      {example && (
        <section className="p1-gp" aria-label="Worked example">
          <span className="p1-gk">Worked example<NewTag of="glossaryParts" className="p1-new" quiet /></span>
          <ol>{example.map((s, i) => <li key={i}><Step s={s} /></li>)}</ol>
          <p className="p1-gnote">{EXAMPLE_NOTE}</p>
        </section>
      )}
    </div>
  );
}
