// Task #547 (team, 6 Dec 2026, /funds/screener with a red box on the notes under the funds table): "hide the red box give it a drop down. Check
// throughout the website where ever you find such content give a drop down as per better user interface".
// One drop-down for the long reading notes printed under a table (what the colours mean, which plan a figure is for, what a total leaves out). It is
// closed every time the page opens, like task #533's "Result at a glance": a title, one line saying what is inside, and a Show / Hide button with a
// chevron and aria-expanded. The notes stay in the page while closed (the hidden attribute), so screen readers skip them and tests and search tools
// still find them. Never use it for figures, results or a disclaimer: those stay in view. Styles: styles/notefold547.css (class prefix nf547).
import { useId, useState, type ReactNode } from "react";
import { Icon } from "../lib/icons";
import "../styles/notefold547.css";

export function NoteFold({ title = "How to read this table", hint, children, className = "" }: {
  title?: string; /** one line saying what Show opens, shown while it is closed */ hint: string; children: ReactNode; className?: string;
}) {
  const [open, setOpen] = useState(false);
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const bodyId = `nf547-b-${uid}`, hintId = `nf547-s-${uid}`;
  return (
    <div className={("nf547 " + className).trim()} data-open={open || undefined}>
      <div className="nf547-h">
        <div className="nf547-t"><b>{title}</b>{!open && <span className="nf547-hint" id={hintId}>{hint}</span>}</div>
        <button type="button" className="ui-btn ui-btn--secondary ui-btn--sm nf547-btn" aria-expanded={open} aria-controls={bodyId}
          aria-label={`${open ? "Hide" : "Show"} ${title.charAt(0).toLowerCase() + title.slice(1)}`}
          aria-describedby={open ? undefined : hintId} onClick={() => setOpen(!open)}>
          {open ? "Hide" : "Show"}<Icon name="chevronDown" className="nf547-chev" />
        </button>
      </div>
      <div className="nf547-body" id={bodyId} hidden={!open}>{children}</div>
    </div>
  );
}
