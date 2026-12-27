// A table of the answer (section 3, `table`; the coordinator's phone rule of 27 Dec 2026). Wide: every column. Narrow (a phone, or the side panel):
// it STAYS a table: the row's name and its figure columns kept by priority (three where the cells carry their short form under the column's unit,
// "44,464" under "₹ crore"; two with full displays), and "What it means" in its own full-width row under the row. A comparison of three or more
// companies turns each measure into a small heading with the companies' values side by side under it. A table of words only stacks. Rows of a
// group sit under its heading. A change is coloured only where its row says which way is good, and only with its sign; in a comparison the best
// value is marked by weight and a word, only where the table says the companies may be ranked. Never a sideways scroll, never a cut word.
import { Fragment, useLayoutEffect, useRef } from "react";
import { bestOf, phoneColumns, toneOf, wordsOnly, type Cell, type Column, type Row, type TCell, type Table } from "../../lib/answerDoc";
import { Cites, Fig, Words, useDoc } from "./Words";

export function AnswerTable({ b }: { b: Table }) {
  const doc = useDoc();
  const figCols = b.columns.filter((c, j) => j > 0 && c.type !== "text");
  // a column draws its cells' short form when it carries a unit and every ₹ crore cell in it has one (a percent's display is already short)
  const usesShort = (c: Column) => !!c.unit && b.rows.every((r) => { const x = r.cells[c.key]; if (!x || !("cell" in x)) return true; const cl = doc.cells[x.cell]; return cl.unit !== "inr_cr" || !!cl.short; });
  const allShort = figCols.length > 0 && figCols.every((c) => !c.unit || usesShort(c));
  const { keep, under } = phoneColumns(b, allShort ? 3 : 2);
  // the third figure column on a phone ("the earlier period too when it fits", the coordinator): shown only while the row fits; measured here
  const optional = allShort ? keep.slice(1).filter((c) => c.type !== "text").sort((a, c) => c.priority - a.priority)[0]?.key : undefined;
  const tbl = useRef<HTMLTableElement | null>(null);
  // a narrow answer whose row names wrap to three lines or more takes the label-above drawing (the measure on its own line, its values under it)
  const alt = !wordsOnly(b) && figCols.length >= 1;
  useLayoutEffect(() => {
    const t = tbl.current, wrap = t?.parentElement;
    if (!t || !wrap || (!optional && !alt)) return;
    const fit = () => {
      wrap.classList.remove("use-measures"); t.classList.remove("tight");
      if (optional && t.scrollWidth > wrap.clientWidth + 1) t.classList.add("tight");
      // only then, with the earlier period dropped if it had to go: a name on three lines or more, or a row that still doesn't fit
      if (alt && wrap.clientWidth <= 620 && getComputedStyle(t).display !== "none") {
        const lines = (th: Element) => { const cs = getComputedStyle(th), lh = parseFloat(cs.lineHeight) || 20;
          return Math.round((th.getBoundingClientRect().height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)) / lh); };
        if ([...t.querySelectorAll("tbody th[scope=row]")].some((th) => lines(th) >= 3) || t.scrollWidth > wrap.clientWidth + 1) wrap.classList.add("use-measures");
      }
    };
    fit();
    let live = true;
    void document.fonts?.ready.then(() => { if (live) fit(); });              // measured again once the house font has loaded
    if (typeof ResizeObserver === "undefined") return () => { live = false; };
    const ro = new ResizeObserver(fit);
    ro.observe(wrap);
    return () => { live = false; ro.disconnect(); };
  }, [optional, alt]);
  const money = figCols.filter((c) => c.unit);
  const shared = allShort && money.length && new Set(money.map((c) => c.unit)).size === 1 ? money[0].unit : undefined;
  const words = wordsOnly(b);
  // in a table of words, a column holding only short figures ("+56.0%") goes on the row's first line at the right on a phone; its other words
  // columns stand as plain lines, without their labels, where the words explain themselves (the coordinator, 27 Dec 2026)
  const figInWords = (c: Column) => words && b.rows.every((r) => { const x = r.cells[c.key]; return !x || "cell" in x || "blank" in x; }) && b.rows.some((r) => r.cells[c.key] && "cell" in r.cells[c.key]);
  const measures = doc.type === "comparison" && figCols.length >= 2;          // a comparison: on a phone, each measure a full-width heading, its values under it
  const isChange = (c: Column) => c.key === "chg" || /^change\b/i.test(c.label);
  const srcs = b.rows.flatMap((r) => Object.values(r.cells).flatMap((x) => ("cell" in x ? [doc.cells[x.cell].source] : [])));
  const cls = (c: Column) => [c.type !== "text" || figInWords(c) ? "n" : "", figInWords(c) ? "txt-fig" : "", !words && under.includes(c) ? "m" : "", !measures && !keep.includes(c) && !under.includes(c) ? "wide-only" : "",
    c.key === optional ? "fit-optional" : ""].filter(Boolean).join(" ") || undefined;
  const cellOf = (r: Row, c: Column, best?: string) => {
    const x: TCell | undefined = r.cells[c.key];
    if (!x) return { body: "" as React.ReactNode, tone: "" };
    const mark = best === c.key ? <span className="ans-best" title={r.good === "down" ? "lower" : "higher"}><span aria-hidden="true">{r.good === "down" ? "↓" : "↑"}</span><span className="ans-sr">{r.good === "down" ? "lower" : "higher"}, </span> </span> : null;
    if ("text" in x) return { body: <>{mark}<Words l={x.text} /></>, tone: "" };
    if ("blank" in x) return { body: <span className="ans-blank">{x.blank}</span>, tone: "" };
    const cl: Cell = doc.cells[x.cell];
    const tone = isChange(c) ? toneOf(cl, r.good) : "";
    // the best value: bold, with an arrow and its word for a screen reader before it, on the figure's line ("↑ 17.6%")
    return { body: <>{mark}<Fig k={x.cell} short={usesShort(c)} /></>, tone };
  };
  const td = (r: Row, c: Column, best?: string, extra = "") => {
    const { body, tone } = cellOf(r, c, best);
    const k = [cls(c), tone, best === c.key ? "is-best" : "", extra].filter(Boolean).join(" ") || undefined;
    return <td key={c.key} className={k} data-l={c.label}>{body}</td>;
  };
  let lastGroup: string | undefined;
  const groupRow = (r: Row, span: number) => {
    if (!r.group || r.group === lastGroup) return null;
    lastGroup = r.group;
    return <tr className="ans-grp"><th colSpan={span} scope="colgroup">{r.group}</th></tr>;
  };
  const main = <table ref={tbl} className={"ans-tbl" + (words ? " txt" : "") + (measures ? " has-measures" : "")}>
    <thead><tr>{b.columns.map((c, j) => <th key={c.key} scope="col" className={cls(c)}>{j === 0 && shared ? shared : c.label}</th>)}</tr></thead>
    <tbody>{b.rows.map((r, i) => {
      const means = !words ? under.map((c) => r.cells[c.key]).filter(Boolean) : [];
      const best = bestOf(r);
      return <Fragment key={i}>
        {groupRow(r, b.columns.length)}
        <tr className={means.length ? "has-m" : undefined}>{b.columns.map((c, j) => j === 0
          ? <th key={c.key} scope="row">{cellOf(r, c).body}</th> : td(r, c, best))}</tr>
        {means.length > 0 && <tr className="ans-mrow"><td colSpan={keep.length}>{under.map((c) => r.cells[c.key] ? <div key={c.key} className="ans-under">{cellOf(r, c).body}</div> : null)}</td></tr>}
      </Fragment>;
    })}</tbody>
  </table>;
  lastGroup = undefined;
  // the phone drawing of a comparison of three or more: the companies once at the top, each measure a small heading, its values under it
  const cols = figCols;
  const narrow = measures || alt ? <table className="ans-tbl ans-measures">
    <thead><tr>{cols.map((c) => <th key={c.key} scope="col" className="n">{c.label}</th>)}</tr></thead>
    <tbody>{b.rows.map((r, i) => {
      const best = bestOf(r);
      const means = under.map((c) => r.cells[c.key]).filter(Boolean);
      return <Fragment key={i}>
        {groupRow(r, cols.length)}
        <tr className="ans-nrow"><th colSpan={cols.length} scope="colgroup">{cellOf(r, b.columns[0]).body}</th></tr>
        <tr className={means.length ? "has-m" : undefined}>{cols.map((c) => td(r, c, best))}</tr>
        {means.length > 0 && <tr className="ans-mrow2"><td colSpan={cols.length}>{under.map((c) => r.cells[c.key] ? <div key={c.key} className="ans-under">{cellOf(r, c).body}</div> : null)}</td></tr>}
      </Fragment>;
    })}</tbody>
  </table> : null;
  return <figure className="ans-tblw">
    {b.title && <figcaption className="ans-h">{b.title}<Cites ids={srcs} /></figcaption>}
    {main}{narrow}
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
