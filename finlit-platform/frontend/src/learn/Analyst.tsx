// Task #795 (FinLit AI plan D12, "from reader to analyst"): three study aids on every Learn doc, read from the doc itself (learn/analyst.ts):
//   TermsPanel       "The terms in this report": every term the doc defines, open from the top of the doc
//   TableExplainers  "Explain this table" on every table of a section: what the table shows, what each column measures (the doc's own term),
//                    the highest and lowest row of each figure, and how to read it; "Ask FinLit AI about this table" where the plan has it
//   SelfCheck        "Check what you read": 3 to 5 questions from the doc's tables and terms, answered in place, each with where to read it
// Styles: styles/learn-analyst.css (scoped la- classes, tokens only).
import { useEffect, useMemo, useState, type RefObject } from "react";
import { createPortal } from "react-dom";
import { explainTable, readTable, selfCheck, type Term } from "./analyst";
import { askAi, type DocPayload } from "./learnApi";
import { Icon } from "../lib/icons";
import "../styles/learn-analyst.css";

export function TermsPanel({ terms }: { terms: Term[] }) {
  if (!terms.length) return null;
  return (
    <details className="la-terms">
      <summary>The terms in this report ({terms.length})</summary>
      <dl>{terms.map((t) => <div key={t.term}><dt>{t.term}</dt><dd>{t.meaning}</dd></div>)}</dl>
    </details>
  );
}

function Explainer({ table, terms, docTitle, aiOn }: { table: HTMLTableElement; terms: Term[]; docTitle: string; aiOn: boolean }) {
  const [open, setOpen] = useState(false);
  const lines = useMemo(() => (open ? explainTable(readTable(table, terms)) : []), [open, table, terms]);
  const caption = (table.querySelector("caption")?.textContent ?? "").replace(/\s+/g, " ").trim();
  return (
    <div className="la-x">
      <button type="button" className="la-xbtn" aria-expanded={open} onClick={() => setOpen((o) => !o)}><Icon name="info" size={16} inline />{open ? "Hide the explanation" : "Explain this table"}</button>
      {open && (
        <div className="la-xbox" role="region" aria-label={`How to read: ${caption || "this table"}`}>
          <ul>{lines.map((l, i) => <li key={i}>{l}</li>)}</ul>
          {aiOn && <button type="button" className="la-xask" onClick={() => askAi(`Explain the table "${caption || "in this section"}" in the ${docTitle} report in plain words: what it shows and what stands out`)}>
            <Icon name="sparkle" size={16} inline />Ask FinLit AI about this table</button>}
        </div>)}
    </div>
  );
}

/** "Explain this table" above every table inside `box` (a section's body: its text and its blocks). The tables are the section's own HTML, so the
 *  button is placed beside each one in the page and drawn there with a portal; it is placed again whenever the section's HTML changes. */
export function TableExplainers({ box, html, terms, docTitle, aiOn }: { box: RefObject<HTMLElement | null>; html: string; terms: Term[]; docTitle: string; aiOn: boolean }) {
  const [spots, setSpots] = useState<{ table: HTMLTableElement; host: HTMLElement }[]>([]);
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const made: { table: HTMLTableElement; host: HTMLElement }[] = [];
    for (const table of Array.from(el.querySelectorAll("table"))) {
      if (table.closest(".la-x") || !table.querySelector("tbody tr")) continue;
      const anchor = (table.closest(".kd-tw") as HTMLElement | null) ?? table;
      if (anchor.previousElementSibling?.classList.contains("la-host")) { made.push({ table, host: anchor.previousElementSibling as HTMLElement }); continue; }
      const host = document.createElement("div");
      host.className = "la-host";
      anchor.parentElement?.insertBefore(host, anchor);
      made.push({ table, host });
    }
    setSpots(made);
    return () => { for (const s of made) s.host.remove(); };
  }, [box, html]);
  return <>{spots.map((s, i) => createPortal(<Explainer table={s.table} terms={terms} docTitle={docTitle} aiOn={aiOn} />, s.host, `la-${i}`))}</>;
}

const KEY = (id: string) => `finlit-learn-check:${id}`;
export function SelfCheck({ doc, terms }: { doc: DocPayload; terms: Term[] }) {
  const qs = useMemo(() => selfCheck(doc, terms), [doc, terms]);
  const [picked, setPicked] = useState<Record<string, number>>({});
  const [best, setBest] = useState<number | null>(() => { try { const v = localStorage.getItem(KEY(doc.doc_id)); return v ? Number(v) : null; } catch { return null; } });
  if (qs.length < 3) return null;
  const done = qs.filter((q) => picked[q.id] !== undefined).length;
  const right = qs.filter((q) => picked[q.id] === q.answer).length;
  const pick = (id: string, i: number) => {
    if (picked[id] !== undefined) return;
    const next = { ...picked, [id]: i };
    setPicked(next);
    if (Object.keys(next).length === qs.length) {
      const score = qs.filter((q) => next[q.id] === q.answer).length;
      if (best === null || score > best) { setBest(score); try { localStorage.setItem(KEY(doc.doc_id), String(score)); } catch { /* a private window */ } }
    }
  };
  return (
    <section className="la-check" aria-labelledby="la-check-h">
      <h2 id="la-check-h">Check what you read</h2>
      <p className="la-sm">{qs.length} quick questions from this report's own tables and terms. Pick an answer to see if it is right and where to read it.
        {best !== null ? ` Your best: ${best} of ${qs.length}.` : ""}</p>
      <ol className="la-qs">{qs.map((q, n) => {
        const p = picked[q.id];
        return (
          <li key={q.id}>
            <fieldset>
              <legend><span className="la-n">{n + 1}.</span> {q.q}</legend>
              <div className="la-opts">{q.options.map((o, i) => (
                <button key={i} type="button" className={"la-opt" + (p !== undefined && i === q.answer ? " is-right" : "") + (p === i && i !== q.answer ? " is-wrong" : "")}
                  aria-pressed={p === i} disabled={p !== undefined} onClick={() => pick(q.id, i)}>{o}</button>))}</div>
            </fieldset>
            {p !== undefined && <p className="la-why" role="status"><b>{p === q.answer ? "Right." : "Not quite."}</b> {q.why} <a href={`#${q.where.key}`}>Read it in “{q.where.title}”</a></p>}
          </li>);
      })}</ol>
      {done === qs.length && <p className="la-score" role="status">{right} of {qs.length} right. <button type="button" className="la-again" onClick={() => setPicked({})}>Try again</button></p>}
    </section>
  );
}
