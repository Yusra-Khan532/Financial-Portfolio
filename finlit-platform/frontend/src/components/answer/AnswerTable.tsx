// A table of typed columns (section 3, `table`): figures right-aligned with the same decimals down a column, a loss says "loss", a change carries
// its sign and is coloured only where its column says which way is good. On a phone a table of 3 or fewer columns stays a table; a wider one
// turns each row into a small card with its first column as the title (answer.css, by the width of the answer, not of the screen). Never a
// sideways scroll, never a cut word.
import { cellText, colDecimals, numericCol, tone, type Table } from "../../lib/answerDoc";
import { Cite } from "./Cite";

export function AnswerTable({ b }: { b: Table }) {
  const d = colDecimals(b);
  const wide = b.cols.length > 3;
  return <figure className="ans-tblw">
    {b.title && <figcaption className="ans-h">{b.title}<Cite src={b.src} /></figcaption>}
    <table className={"ans-tbl" + (wide ? " wide" : "")}>
      <thead><tr>{b.cols.map((c, j) => <th key={j} scope="col" className={(numericCol(c) ? "num" : "") + (c.priority && c.priority > 1 ? " lo" : "")}>{c.head}</th>)}</tr></thead>
      <tbody>{b.rows.map((r, i) => <tr key={i}>{r.map((cell, j) => {
        const c = b.cols[j];
        const cls = [numericCol(c) ? "num" : "", c.priority && c.priority > 1 ? "lo" : "", c.type === "change" ? tone(cell.v, c.good) : "",
          (cell.loss ?? c.loss) && typeof cell.v === "number" && cell.v < 0 ? "loss" : ""].filter(Boolean).join(" ");
        const body = <>{cellText(b, i, j, d)}<Cite src={cell.src} /></>;
        return j === 0 ? <th key={j} scope="row" className={cls || undefined}>{body}</th>
          : <td key={j} className={cls || undefined} data-label={c.head}>{body}</td>;
      })}</tr>)}</tbody>
    </table>
    {!b.title && <Cite src={b.src} />}
  </figure>;
}
