// Task #224 (A1): a table heading that sorts. The heading text is a button (Enter and Space work), with a two-way arrow at rest and a down / up arrow in a
// filled blue box while it sorts (task #542, item 29: icons from the site's set, no longer the typed ↕ ▲ ▼); the heading carries aria-sort. Anything after the label (an i button) stays outside the button,
// in one row with it (.ts-w, task #542 R4): a narrow heading wraps its words, never the i away from its word. Styles: styles/tablesort.css.
import type { ReactNode } from "react";
import type { SortState } from "../lib/tableSort";
import { Icon } from "../lib/icons";
import "../styles/tablesort.css";

export function SortTh({ k, label, sort, onSort, className, after, colSpan, rowSpan }: { k: string; label: ReactNode; sort: SortState; onSort: (k: string) => void; className?: string; after?: ReactNode; colSpan?: number; rowSpan?: number }) {
  const on = sort?.key === k ? sort.dir : null;
  const button = (
    <button type="button" className="ts-b" onClick={() => onSort(k)} title={on ? "Sorted; click to change" : "Click to sort"}>
      <span className="ts-l">{label}</span><span className="ts-i" aria-hidden="true"><Icon name={on === "desc" ? "sortDown" : on === "asc" ? "sortUp" : "sort"} inline /></span>
    </button>);
  return (
    <th scope="col" className={(className ? className + " " : "") + "ts-th" + (on ? " ts-on" : "")} aria-sort={on === "desc" ? "descending" : on === "asc" ? "ascending" : "none"} colSpan={colSpan} rowSpan={rowSpan}>
      {after ? <span className="ts-w">{button}{after}</span> : button}
    </th>
  );
}
