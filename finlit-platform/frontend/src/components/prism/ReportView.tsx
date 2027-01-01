// One FinLit Prism report: the score with its four parts, every factor with its reading, the technical view, financial history with the key
// ratios, valuation against the benchmark, the notes and one boxed disclaimer. The method (weights, points, cut-offs, rules) stays on the server.
// NOT RATED never shows category scores. Layout lives in styles/prism-report.css (pzr-*).
import { Icon } from "../../lib/icons";
import { PRISM_NAME, PRISM_NOTE, reportIncomeNote, incomeWord, notRatedReason, prismReview } from "../../lib/prism";
import { istTime, LabelChip, StatusChip, type ReportActions } from "./pzr/Hero";
import { CardTop, Viewer } from "./pzr/CardTop";
export { reportRef } from "./pzr/CardTop";
import { FactorExplorer } from "./pzr/Factors";
import { PRISM_DISCLAIMER, PzHead } from "./pzr/Shell";
import { TabGroup } from "../TabGroup";
import { Notes, Peers } from "./pzr/Health";
import { HistoryCharts, HistoryTables } from "./pzr/History";
import { Technical } from "./pzr/Technical";
import "../../styles/prism-technical.css";
import "../../styles/prism726.css";   // task #726 (Prism report pack of 14 Dec 2026): the 20 fixes, scoped to this report (.pzr-rep, .ph-prism)
import "../../styles/prism660x.css";   // task #660 part X (13 Dec v2 pack, 14-ph2 and 14-ph4), scoped to this report (.pzr-rep)
import "../../styles/prism-dec25.css";   // 25 Dec 2026: white space and spacing, scoped to this report
import type { PrismReport } from "../../lib/prism";
import { DiscDrop } from "../DiscDrop";

export { istTime, LabelChip, StatusChip };
export type { ReportActions };

/** Placeholder with the report's own proportions, shown while the stored report loads. */
export function ReportSkeleton() {
  return (
    <div className="pzr-rep pzr-skel" aria-busy="true" aria-label="Loading the stored rating">
      <div className="skeleton pzr-sk-hero" /><div className="pzr-sk-parts">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton" />)}</div><div className="skeleton pzr-sk-wf" /><div className="skeleton pzr-sk-fx" />
    </div>
  );
}

/** The disclaimer (task #220: also at the top as a drop-down; it ends with the proprietary sentence). */
export { PRISM_DISCLAIMER };

export function PrismReportView({ report, actions = {}, example = false }: { report: PrismReport; actions?: ReportActions; example?: boolean }) {
  const review = prismReview(report), legacy = "legacy" in review && review.legacy;
  const income = incomeWord(report.rating.group);
  return (
    <article className={"pzr-rep" + (example ? " pzr-example" : "")} aria-label={`${PRISM_NAME} report for ${report.company.name}`}>
      {example && <p className="pzr-example-b" role="note"><b>Example</b> A fictional company, to show the layout. Not a real rating.</p>}
      <CardTop report={report} actions={actions} example={example} />
      {report.rating.dataIntegrityStatus === "REVIEW REQUIRED" && (
        <div className="pzr-caution" role="note"><Icon name="alert" /><span><b>Data check: review required.</b> {notRatedReason(report.rating) ?? "Some inputs could not be fully verified"} (see the <a className="pzc-link" href="#notes">review notes below</a>). The caution does not change the score; read the result with it in mind.</span></div>
      )}
      {legacy && (
        <div className="pzr-caution" role="note"><Icon name="info" /><span>This stored report predates the reader commentary. {actions.onRecalculate && <><button type="button" className="pzr-link pzr-noprint" onClick={actions.onRecalculate}>Recalculate</button> for the full review.</>}</span></div>
      )}
      <FactorExplorer report={report} review={review} />
      <Technical report={report} onRecalculate={actions.onRecalculate} />
      <section className="pzr-sec pzs" id="history" aria-labelledby="pzr-h-hist">
        <PzHead no="03" id="pzr-h-hist" title="Financial history" desc="From the company's filings, on the same statement basis as the score." />
        {/* task #220 (README 3.3): four tabs; Charts keeps its Annual | Quarterly switch and tools */}
        {report.financialHistory ? (
          <TabGroup label="Financial history" sticky views={[
            { key: "charts", label: "Charts", content: <HistoryCharts report={report} /> },
            { key: "quarterly", label: "Quarterly results", content: <HistoryTables part="quarterly" history={report.financialHistory} income={income} note={reportIncomeNote(report.rating)} benchmark={report.benchmark} /> },
            { key: "annual", label: "Yearly results", content: <HistoryTables part="annual" history={report.financialHistory} income={income} note={reportIncomeNote(report.rating)} benchmark={report.benchmark} /> },
            { key: "ratios", label: "Key financial ratios", content: <HistoryTables part="ratios" history={report.financialHistory} income={income} note={reportIncomeNote(report.rating)} benchmark={report.benchmark} /> },
          ]} />
        ) : <HistoryCharts report={report} />}
      </section>
      <Peers report={report} />
      <Notes report={report} notes={review.notes} />
      <footer className="pzr-foot">
        {/* tasks #593 / #627: the Disclaimer drop-down of every page (it was an open box); the text is unchanged, and printing opens it */}
        <DiscDrop className="pzr-disc" tag="h4" lead="Information only, not investment advice.">
          <p>{PRISM_DISCLAIMER}</p><p className="pzr-disc-n">{PRISM_NOTE} Information only, not investment advice.</p></DiscDrop>
      </footer>
      {/* task #726 (change 8): the "Prepared for" stamp at the end of the report, as small print, without the member's name or role */}
      {!example && <Viewer report={report} />}
    </article>
  );
}
