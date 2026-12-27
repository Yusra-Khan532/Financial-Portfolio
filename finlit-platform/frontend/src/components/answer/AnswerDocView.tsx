// FinLit AI's drawn answer (docs/finlit-ai/ANSWER-PRESENTATION.md sections 5.6 and 6; the look of docs/finlit-ai/answer-look-sample.html in FinLit's
// own tokens): one component per block of the closed list, in the document's order, from a document lib/answerDoc.checkDoc has already checked.
// The follow-up questions are drawn by the panel's own chips.
import type { AnswerDoc, Block } from "../../lib/answerDoc";
import { AnswerBars } from "./AnswerBars";
import { AnswerTable } from "./AnswerTable";
import { Bridge } from "./Bridge";
import { Definition } from "./Definition";
import { HowToRead } from "./HowToRead";
import { KeyFigures } from "./KeyFigures";
import { NotHold } from "./NotHold";
import { Points } from "./Points";
import { Quote } from "./Quote";
import { Scope } from "./Scope";
import { SourceFoot } from "./SourceFoot";
import { Timeline } from "./Timeline";
import { TwoSides } from "./TwoSides";
import { Verdict } from "./Verdict";
import { Watch } from "./Watch";
import { DepthCtx, DocCtx } from "./Words";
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
    default: return null;
  }
}

export function AnswerDocView({ doc, detailed = true, onDetailed }: { doc: AnswerDoc; detailed?: boolean; onDetailed?: () => void }) {
  return <DocCtx.Provider value={doc}><DepthCtx.Provider value={{ detailed, onDetailed }}>
    <div className="ans-doc" data-type={doc.type}>{doc.blocks.filter((b) => b.kind !== "followups").map((b, i) => <div key={i} className={"ans-b ans-b-" + b.kind}><One b={b} /></div>)}</div>
  </DepthCtx.Provider></DocCtx.Provider>;
}

export const docFollowups = (doc: AnswerDoc): string[] => doc.blocks.flatMap((b) => (b.kind === "followups" ? b.items : []));
