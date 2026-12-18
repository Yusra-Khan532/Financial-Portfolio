// Task #762 (FinLit AI plan, step B4): every figure of an answer checked against the data FinLit read for that answer (backend ask/figcheck.py).
// Under the answer: "12 of 14 figures found in the data FinLit read for this answer", opening to each figure with where it was found (the FinLit
// page of that read) or that it was not found there (worked out from those figures, rounded another way, or from the web). Never called wrong:
// the line says only what was checked.
import { Link } from "react-router";

export type FigureItem = { text: string; found: boolean; source?: { label: string; to?: string } };
export type FigureCheck = { figures: number; found: number; line: string; items: FigureItem[] };

const NOT_FOUND = "not found in what FinLit read (worked out from those figures, rounded another way, or from the web)";

/** The done event's figureCheck, kept only when it is well formed: counts as whole numbers, at most 40 figures, plain site paths only. Pure: tested. */
export function safeFigureCheck(x: unknown): FigureCheck | undefined {
  if (!x || typeof x !== "object") return undefined;
  const o = x as Record<string, unknown>;
  const n = Number(o.figures), f = Number(o.found);
  if (!Number.isInteger(n) || !Number.isInteger(f) || n <= 0 || f < 0 || f > n || typeof o.line !== "string" || !o.line) return undefined;
  const items: FigureItem[] = (Array.isArray(o.items) ? o.items : []).slice(0, 40).flatMap((it): FigureItem[] => {
    if (!it || typeof it !== "object") return [];
    const i = it as Record<string, unknown>;
    if (typeof i.text !== "string" || !i.text || i.text.length > 40) return [];
    const s = i.source && typeof i.source === "object" ? (i.source as Record<string, unknown>) : null;
    const to = s && typeof s.to === "string" && /^\/[A-Za-z0-9/_&?=.%-]{0,199}$/.test(s.to) ? s.to : undefined;
    const source = s && typeof s.label === "string" && s.label ? { label: s.label.slice(0, 80), ...(to ? { to } : {}) } : undefined;
    return [{ text: i.text, found: i.found === true, ...(i.found === true && source ? { source } : {}) }];
  });
  return { figures: n, found: f, line: o.line.slice(0, 120), items };
}

export function AskFigureCheck({ check, onLeave }: { check: FigureCheck; onLeave?: () => void }) {
  const all = check.found === check.figures;
  return (
    <details className={"afc" + (all ? " afc-all" : "")}>
      <summary><span className="afc-mark" aria-hidden="true">{all ? "✓" : "◐"}</span>{check.line}</summary>
      {check.items.length > 0 && <ul className="afc-list" aria-label="Each figure of this answer">
        {check.items.map((it, i) => <li key={i} className={it.found ? "afc-ok" : "afc-no"}>
          <span className="afc-mark" aria-hidden="true">{it.found ? "✓" : "·"}</span>
          <b>{it.text}</b>{" "}
          {it.found
            ? <span>found in {it.source?.to ? <Link to={it.source.to} onClick={onLeave}>{it.source.label}</Link> : (it.source?.label ?? "FinLit's data")}</span>
            : <span className="afc-why">{NOT_FOUND}</span>}
        </li>)}
      </ul>}
    </details>
  );
}
