// Task #890 (FinLit AI A14, UPGRADE-PLAN.md L4, step c): every figure in a report linked to the document it came from. The writers wrap a figure
// with its source (backend finlit/learn/sources.py; the contract is docs/finlit-ai/SOURCES.md): <a class="fsrc" href="<pdf>#page=5" title="<label>">
// when the facts hold the document, <span class="fsrc" title="<label>"> when they hold only the source and date. This numbers each marked figure
// and lists the sources under its section as text (label, date, page, and the link), so a phone reader, who has no hover, and a screen reader
// both get them. Styles: styles/learn890c.css (lkf-).
import { useEffect, type RefObject } from "react";
import "../styles/learn890c.css";

export type FigureSource = { label: string; href: string | null };

/** The section's sources in the order their figures appear, each once; `at[i]` is the number of the i-th marked figure. */
export function collect(html: string): { list: FigureSource[]; at: number[] } {
  const list: FigureSource[] = [], at: number[] = [];
  if (!html || typeof DOMParser === "undefined") return { list, at };
  const doc = new DOMParser().parseFromString(`<div>${html}</div>`, "text/html");
  doc.querySelectorAll<HTMLElement>(".fsrc[title]").forEach((el) => {
    const label = (el.getAttribute("title") || "").trim();
    if (!label) { at.push(0); return; }
    const href = el.tagName === "A" ? el.getAttribute("href") : null;
    let n = list.findIndex((s) => s.label === label && s.href === href);
    if (n < 0) { list.push({ label, href }); n = list.length - 1; }
    at.push(n + 1);
  });
  return { list, at };
}

/** Puts each marked figure's number after it, linking to its line in the list (drawn HTML: the section's own text). */
export function useFigureNumbers(box: RefObject<HTMLElement | null>, html: string, id: string) {
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const { at } = collect(html);
    const marks = Array.from(el.querySelectorAll<HTMLElement>(".fsrc[title]"));
    const added: HTMLElement[] = [];
    marks.forEach((m, i) => {
      const n = at[i];
      if (!n || m.nextElementSibling?.classList.contains("lkf-n")) return;
      const sup = document.createElement("sup");
      sup.className = "lkf-n";
      const a = document.createElement("a");
      a.href = `#${id}-${n}`;
      a.textContent = String(n);
      a.setAttribute("aria-label", `Source ${n}: ${m.getAttribute("title")}`);
      sup.appendChild(a);
      m.insertAdjacentElement("afterend", sup);
      added.push(sup);
    });
    return () => added.forEach((s) => s.remove());
  }, [box, html, id]);
}

export function FigureSources({ html, id }: { html: string; id: string }) {
  const { list } = collect(html);
  if (!list.length) return null;
  return (
    <div className="lkf">
      <p className="lkf-h">Where these figures come from</p>
      <ol className="lkf-list">
        {list.map((s, i) => (
          <li key={i} id={`${id}-${i + 1}`}>
            {s.label}
            {s.href && <> · <a href={s.href} target="_blank" rel="noopener noreferrer">{/#page=\d+$/.test(s.href) ? "open that page" : "open the document"}</a></>}
          </li>))}
      </ol>
    </div>
  );
}
