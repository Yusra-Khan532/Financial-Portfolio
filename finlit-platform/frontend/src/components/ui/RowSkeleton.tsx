// Task #542 (the team's dev pack 5.4.2, M9b and M25): a page that is still loading shows grey rows in the shape of what is coming, with the
// message inside the box, never an empty box, a blank tile or a zero. One shared piece; styles in src/styles/ui.css.
import type { CSSProperties } from "react";
import { cx } from "./cx";

export type RowSkeletonProps = {
  /** What is loading, in words ("Loading the companies…"): read out to screen readers and shown at the top of the box. */
  label: string;
  rows?: number;
  /** Height of one row in px (a table row is about 40). */
  rowHeight?: number;
  /** "tiles": the rows sit side by side as stat tiles (wraps on a phone). */
  layout?: "rows" | "tiles";
  className?: string;
  style?: CSSProperties;
};
export function RowSkeleton({ label, rows = 6, rowHeight = 40, layout = "rows", className, style }: RowSkeletonProps) {
  return (
    <div className={cx("ui-rows", layout === "tiles" && "ui-rows--tiles", className)} role="status" aria-live="polite" aria-busy="true" style={style}>
      <p className="ui-rows-msg">{label}</p>
      <div className="ui-rows-body" aria-hidden="true">
        {Array.from({ length: rows }, (_, i) => <span key={i} className="skeleton ui-rows-row" style={{ height: rowHeight }} />)}
      </div>
    </div>
  );
}
