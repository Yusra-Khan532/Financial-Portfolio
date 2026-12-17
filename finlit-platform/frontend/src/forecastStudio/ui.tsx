// Task #722: the pack's shared bits (components/ui.jsx): tooltip, labelled 38px select, line icons. Classes under .fcs only.
import type { ReactNode } from "react";

export function Tip({ text, right, short, className = "", children, focusable }: { text: ReactNode; right?: boolean; short?: boolean; className?: string; children: ReactNode; focusable?: boolean }) {
  return (
    <span className={`fcs-tip ${className}`} tabIndex={focusable ? 0 : undefined}>
      {children}
      <span className={["fcs-tb", right && "rt", short && "tl1"].filter(Boolean).join(" ")} role="tooltip">{text}</span>
    </span>
  );
}

/** Labelled 38px select. `options` = [[value, label], ...]. */
export function Select({ label, value, onChange, options, minWidth, full, id }: { label: string; value: string; onChange: (v: string) => void; options: [string, string][]; minWidth?: number; full?: boolean; id?: string }) {
  return (
    <label className="fcs-fl">
      <span className="fcs-lbl">{label}</span>
      <select id={id} className="fcs-sel" style={{ minWidth, width: full ? "100%" : undefined }} value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  );
}

export const Icon = ({ d, size = 16, className }: { d: string; size?: number; className?: string }) => (
  <svg width={size} height={size} fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" viewBox="0 0 24 24" aria-hidden="true" className={className}><path d={d} /></svg>
);
export const I = {
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-3.5-3.5",
  chev: "m6 9 6 6 6-6", swap: "M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7",
};
