// Task #621, pack 05 (What this number assumes): the panel on Profit and revenue forecasting and Reverse valuation (Stress Lab draws the same panel
// from p1/assume/assume.ts inside its own page). Open by default, folds; its link takes the reader to the tool's own full Assumptions section and lights
// it for a moment. Behind the p1_assume switch: the pages draw it only while useFeature("p1_assume") is on.
import { Fragment, useState } from "react";
import { FOOT, LINK, TITLE, flash, type Row, type Tool } from "./assume";
import "../p1.css";
import "./assume.css";
import { NewTag } from "../../components/NewTag";

/** `target`: finds the tool's Assumptions section; `before` runs first (to open a folded section). */
export function AssumePanel({ rows, tool, target, before }: { rows: Row[]; tool: Tool; target: () => Element | null; before?: () => void }) {
  const [open, setOpen] = useState(true);
  const go = () => {
    before?.();
    window.setTimeout(() => {   // after a folded section has opened, so the scroll lands on its real height
      const el = target();
      if (!el) return;
      const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({ behavior: reduce ? "auto" : "smooth", block: "start" });
      flash(el);
    }, 0);
  };
  return <div className="p1-root" data-p1="assume">
    <details className="p1-as" open={open} onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
      <summary><span>{TITLE}</span><NewTag of="assumptions" className="p1-new" /><span className="p1-ash" aria-hidden="true"><span className="p1m-h">Hide ▴</span><span className="p1m-s">Show ▾</span></span></summary>
      <dl>{rows.map((r) => <Fragment key={r.label}><dt>{r.label}</dt><dd>{r.value}</dd></Fragment>)}</dl>
      <div className="p1-asf"><span>{FOOT}</span><button type="button" className="p1-asgo" onClick={go}>{LINK[tool]}</button></div>
    </details>
  </div>;
}
