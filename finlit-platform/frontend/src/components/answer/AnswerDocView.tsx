// FinLit AI's drawn answer (docs/finlit-ai/ANSWER-PRESENTATION.md sections 5.6 and 6): one component per block of the closed list, in the
// document's order, from a document lib/answerDoc.checkDoc has already checked. The follow-up questions are drawn by the panel's own chips.
import { useMemo } from "react";
import type { AnswerDoc, Block, Source } from "../../lib/answerDoc";
import { AnswerChartBlock } from "./AnswerChartBlock";
import { AnswerTable } from "./AnswerTable";
import { SourcesCtx } from "./Cite";
import { Definition } from "./Definition";
import { HowToRead } from "./HowToRead";
import { KeyFigures } from "./KeyFigures";
import { NotHold } from "./NotHold";
import { Points } from "./Points";
import { Quote } from "./Quote";
import { Scope } from "./Scope";
import { SourceList } from "./SourceList";
import { Steps } from "./Steps";
import { Timeline } from "./Timeline";
import { TwoSides } from "./TwoSides";
import { Verdict } from "./Verdict";
import { Watch } from "./Watch";
import "../../styles/answer.css";

function One({ b, onLeave }: { b: Block; onLeave?: () => void }) {
  switch (b.kind) {
    case "verdict": return <Verdict b={b} />;
    case "scope": return <Scope b={b} />;
    case "keyfigures": return <KeyFigures b={b} />;
    case "table": return <AnswerTable b={b} />;
    case "chart": return <AnswerChartBlock b={b} />;
    case "points": return <Points b={b} />;
    case "twosides": return <TwoSides b={b} />;
    case "definition": return <Definition b={b} />;
    case "timeline": return <Timeline b={b} />;
    case "quote": return <Quote b={b} />;
    case "howtoread": return <HowToRead b={b} />;
    case "watch": return <Watch b={b} />;
    case "nothold": return <NotHold b={b} />;
    case "sources": return <SourceList b={b} />;
    case "steps": return <Steps b={b} onLeave={onLeave} />;
    default: return null;           // followups: the panel's chips
  }
}

export function AnswerDocView({ doc, onLeave }: { doc: AnswerDoc; onLeave?: () => void }) {
  const sources = useMemo(() => new Map<number, Source>(doc.blocks.flatMap((b) => (b.kind === "sources" ? b.items.map((s) => [s.n, s] as const) : []))), [doc]);
  return <SourcesCtx.Provider value={sources}>
    <div className="ans-doc" data-type={doc.type}>{doc.blocks.filter((b) => b.kind !== "followups").map((b, i) => <div key={i} className={"ans-b ans-b-" + b.kind}><One b={b} onLeave={onLeave} /></div>)}</div>
  </SourcesCtx.Provider>;
}

export const docFollowups = (doc: AnswerDoc): string[] => doc.blocks.flatMap((b) => (b.kind === "followups" ? b.items : []));
