// FinLit AI's drawn answer (docs/finlit-ai/ANSWER-PRESENTATION.md sections 5.6 and 6; the look of docs/finlit-ai/answer-look-sample.html in FinLit's
// own tokens): one component per block of the closed list, in the document's order, from a document lib/answerDoc.checkDoc has already checked.
// The follow-up questions are drawn by the panel's own chips.
import { useLayoutEffect, useRef, useState } from "react";
import type { AnswerDoc, Block } from "../../lib/answerDoc";
import { AnswerBars } from "./AnswerBars";
import { AnswerTable } from "./AnswerTable";
import { Bridge } from "./Bridge";
import { Definition } from "./Definition";
import { HowToRead } from "./HowToRead";
import { KeyFigures } from "./KeyFigures";
import { NotHold } from "./NotHold";
import { Plan } from "./Plan";
import { Points } from "./Points";
import { Quote } from "./Quote";
import { Scope } from "./Scope";
import { SourceFoot } from "./SourceFoot";
import { Timeline } from "./Timeline";
import { TwoSides } from "./TwoSides";
import { Verdict } from "./Verdict";
import { Watch } from "./Watch";
import { DepthCtx, DocCtx, NarrowCtx } from "./Words";
import "../../styles/answer.css";

function One({ b }: { b: Block }) {
  switch (b.kind) {
    case "verdict": return <Verdict b={b} />;
    case "scope": return <Scope b={b} />;
    case "nothold": return <NotHold b={b} />;
    case "keyfigures": return <KeyFigures b={b} />;
    case "bridge": return <Bridge b={b} />;
    case "table": return <AnswerTable b={b} />;
    case "chart": return <AnswerBars b={b} />;
    case "points": return <Points b={b} />;
    case "twosides": return <TwoSides b={b} />;
    case "definition": return <Definition b={b} />;
    case "timeline": return <Timeline b={b} />;
    case "quote": return <Quote b={b} />;
    case "howtoread": return <HowToRead b={b} />;
    case "watch": return <Watch b={b} />;
    case "sources": return <SourceFoot b={b} />;
    case "plan": return <Plan b={b} />;
    default: return null;
  }
}

/** A narrow answer (a phone, or the side panel: 620 px and under, as the styles' container queries), measured before it is painted. */
function useNarrow(): [React.RefObject<HTMLDivElement | null>, boolean] {
  const ref = useRef<HTMLDivElement | null>(null);
  const [narrow, setNarrow] = useState(false);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => { const w = el.getBoundingClientRect().width; if (w > 0) setNarrow(w <= 620); };
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, narrow];
}

/** The blocks in the order they are drawn. Results on a narrow answer: why comes first (the coordinator, 27 Dec 2026): line one, the cards,
 *  what moved the profit, what went well and what did not, and only then the table; a wide answer keeps the document's order. */
export function drawnOrder(doc: AnswerDoc, narrow: boolean, detailed = true): Block[] {
  // a block for "Detailed" only (a definition marked `detail`, a table whose every row is `detail`) is left out of the short answer
  // and a narrow results answer on Auto keeps "How to read a quarter" for Detailed: a method, not the answer (the coordinator, 27 Dec 2026)
  const later = (b: Block) => !detailed && ((b.kind === "definition" && !!b.detail) || (b.kind === "table" && b.rows.every((r) => r.detail))
    || (b.kind === "points" && b.items.every((i) => i.detail))                     // a points block all of whose points wait for Detailed
    || (narrow && doc.type === "results" && b.kind === "howtoread"));
  const all = doc.blocks.filter((b) => b.kind !== "followups" && !later(b));
  if (!narrow) return all;
  // a narrow answer of any kind: line one, then the cards, then the rest (one order: an overview's "What to know first" after its cards too)
  const isLead = (b: Block) => b.kind === "verdict" || b.kind === "scope" || b.kind === "nothold";
  const at = all.findIndex((b) => b.kind === "keyfigures");
  const blocks = at < 0 ? all : [...all.slice(0, at).filter(isLead), all[at], ...all.filter((b, k) => k !== at && !(k < at && isLead(b)))];
  if (doc.type !== "results") return blocks;
  const tables = blocks.filter((b) => b.kind === "table"), rest = blocks.filter((b) => b.kind !== "table");
  const after = Math.max(rest.findIndex((b) => b.kind === "twosides"), rest.findIndex((b) => b.kind === "bridge"), rest.findIndex((b) => b.kind === "keyfigures"));
  if (after < 0) return blocks;
  return [...rest.slice(0, after + 1), ...tables, ...rest.slice(after + 1)];
}

export function AnswerDocView({ doc, detailed = true, onDetailed }: { doc: AnswerDoc; detailed?: boolean; onDetailed?: () => void }) {
  const [ref, narrow] = useNarrow();
  return <DocCtx.Provider value={doc}><DepthCtx.Provider value={{ detailed, onDetailed }}><NarrowCtx.Provider value={narrow}>
    <div ref={ref} className="ans-doc" data-type={doc.type}>{drawnOrder(doc, narrow, detailed).map((b) => <div key={doc.blocks.indexOf(b)} className={"ans-b ans-b-" + b.kind}><One b={b} /></div>)}</div>
  </NarrowCtx.Provider></DepthCtx.Provider></DocCtx.Provider>;
}

export const docFollowups = (doc: AnswerDoc): string[] => doc.blocks.flatMap((b) => (b.kind === "followups" ? b.items : []));
