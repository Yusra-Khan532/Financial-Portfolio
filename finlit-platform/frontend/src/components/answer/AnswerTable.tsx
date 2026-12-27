// A table of the answer (section 3, `table`; the coordinator's phone rule of 27 Dec 2026). Wide: every column. Narrow (a phone, or the side panel):
// it STAYS a table: the row's name and its figure columns kept by priority (three where the cells carry their short form under a unit in the
// column's head, as "44,464" under "₹ crore"; two with full displays), and "What it means" in its own full-width row under the row. A table of
// words only stacks. It is a real table at every width, so its columns line up by themselves; words inside a long figure ("loss wider by ₹434
// crore") may wrap, a number never parts from its unit. Never a sideways scroll, never a cut word.
import { Fragment } from "react";
import { phoneColumns, wordsOnly, type Column, type TCell, type Table } from "../../lib/answerDoc";
import { Cites, Fig, Words, useDoc } from "./Words";

export function AnswerTable({ b }: { b: Table }) {
  const doc = useDoc();
  const figCols = b.columns.filter((c, j) => j > 0 && c.type !== "text");
  const usesShort = (c: Column) => !!c.unit && b.rows.every((r) => { const x = r.cells[c.key]; return !x || !("cell" in x) || !!doc.cells[x.cell].short; });
  const allShort = figCols.length > 0 && figCols.every(usesShort);
  const { keep, under } = phoneColumns(b, allShort ? 3 : 2);
  const money = figCols.filter((c) => c.type === "money");
  const shared = allShort && money.length && new Set(money.map((c) => c.unit)).size === 1 ? money[0].unit : undefined;
  const words = wordsOnly(b);
  const srcs = b.rows.flatMap((r) => Object.values(r.cells).flatMap((x) => ("cell" in x ? [doc.cells[x.cell].source] : [])));
  const cls = (c: Column) => [c.type !== "text" ? "n" : "", !words && under.includes(c) ? "m" : "", !keep.includes(c) && !under.includes(c) ? "wide-only" : ""].filter(Boolean).join(" ") || undefined;
  const cell = (c: Column, x: TCell | undefined) => (!x ? "" : "cell" in x ? <Fig k={x.cell} short={usesShort(c)} /> : "text" in x ? x.text : <span className="ans-blank">{x.blank}</span>);
  return <figure className="ans-tblw">
    {b.title && <figcaption className="ans-h">{b.title}<Cites ids={srcs} /></figcaption>}
    <table className={"ans-tbl" + (words ? " txt" : "")}>
      <thead><tr>{b.columns.map((c, j) => <th key={c.key} scope="col" className={cls(c)}>{j === 0 && shared ? shared : c.label}</th>)}</tr></thead>
      <tbody>{b.rows.map((r, i) => {
        const means = !words ? under.map((c) => r.cells[c.key]).filter(Boolean) : [];
        return <Fragment key={i}>
          <tr className={means.length ? "has-m" : undefined}>{b.columns.map((c, j) => j === 0
            ? <th key={c.key} scope="row">{cell(c, r.cells[c.key])}</th>
            : <td key={c.key} className={cls(c)} data-l={c.label}>{cell(c, r.cells[c.key])}</td>)}</tr>
          {means.length > 0 && <tr className="ans-mrow" aria-hidden="false"><td colSpan={keep.length}>{under.map((c) => <Fragment key={c.key}>{cell(c, r.cells[c.key])}</Fragment>)}</td></tr>}
        </Fragment>;
      })}</tbody>
    </table>
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
