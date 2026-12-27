// A series over time or a ranking, titled with its finding: drawn by the chart FinLit AI already has (AskChart), from the block's own figures.
import { useContext } from "react";
import { AskChart } from "../AskChart";
import type { ChartBlock, Unit } from "../../lib/answerDoc";
import { SourcesCtx } from "./Cite";

const UNIT: Record<Unit, string> = { inr_cr: "₹ Cr", inr: "₹", pct: "%", pp: "pp", x: "x", num: "" };

export function AnswerChartBlock({ b }: { b: ChartBlock }) {
  const all = useContext(SourcesCtx);
  const source = b.src.map((n) => all.get(n)?.name).filter(Boolean).join("; ") || "FinLit's data";
  return <div className="ans-chart"><AskChart chart={{ id: b.title, kind: b.type, title: b.title, unit: UNIT[b.unit], x: b.x, series: b.series, source, asOf: null, link: null }}
    drawn="Drawn from the figures in this answer." /></div>;
}
