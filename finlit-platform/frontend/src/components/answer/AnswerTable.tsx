// A table of the answer (section 3, `table`; the coordinator's phone rules of 27 Dec 2026). Wide: every column. Narrow (a phone, or the side panel):
//   - it STAYS a table: the row's name on its figures' line, figure columns kept by priority (three with short forms under the column's unit,
//     "44,464" under "₹ crore"; two with full displays); a dropped column's value is written in the row's line below ("Sep 2025: 42,344"), and
//     "What it means" stands there too, full width; only when a row still doesn't fit, or a name runs to four lines, the measure stands on its own
//     line with its values under it (as for three companies that don't fit);
//   - a table whose cells are all short (a figure, or words of 14 characters or fewer) stays side by side, heads once at the top; a figure with its
//     own change column ("29.0%", "−0.77") stands with it on one line under the row's name ("Foreign investors  29.0%  −0.77");
//   - a table of words: the heads once at the top, then plain lines, the second words column set apart by colour, never a repeated label.
// Rows marked `detail` wait for "Detailed": on Auto a quiet line says how many more there are and switches to it. Rows of a group sit under its
// heading. A change is coloured only where its row says which way is good, and only with its sign; the best value of a comparison is the
// server's `best`. Never a sideways scroll, never a cut word.
import { Fragment, useLayoutEffect, useRef, type ReactNode } from "react";
import { bestOf, periodRows, periodYear, phoneColumns, toneOf, wordsOnly, type Cell, type Column, type Row, type TCell, type Table } from "../../lib/answerDoc";
import { Cites, Fig, Words, srcOf, useDepth, useDoc, useNarrow } from "./Words";

const SHORT = 14;

export function AnswerTable({ b }: { b: Table }) {
  const doc = useDoc();
  const depth = useDepth();
  const rowsAll = b.rows;
  const textOfCell = (x: TCell | undefined, c?: Column): string => (!x ? "" : "cell" in x ? (c?.unit && doc.cells[x.cell].short) || doc.cells[x.cell].display
    : "text" in x ? x.text.map((r) => ("t" in r ? r.t : doc.cells[r.cell]?.display ?? "")).join("") : x.blank);
  // Auto: the rows not marked `detail`; a table over time keeps up to eight periods (a missing year breaks the reading), the newest ones, and
  // says how many earlier ones wait in "Detailed" (the coordinator, 27 Dec 2026)
  const per = periodRows(rowsAll.map((r) => textOfCell(r.cells[b.columns[0].key])));
  // a narrow results answer on Auto leaves out the rows its cards already give (net profit, net interest income, profit before tax): they
  // wait in "Detailed" (the coordinator, 27 Dec 2026)
  const narrow = useNarrow();
  const carded = new Set(doc.type === "results" ? doc.blocks.flatMap((x) => (x.kind === "keyfigures" ? x.items.map((i) => i.cell) : [])) : []);
  const inCards = (r: Row) => b.columns.slice(1).some((c) => { const x = r.cells[c.key]; return !!x && "cell" in x && carded.has(x.cell); });
  const shownAll = depth.detailed ? rowsAll : rowsAll.filter((r) => !r.detail && !(narrow && inCards(r)));
  const ys = shownAll.map((r) => periodYear(textOfCell(r.cells[b.columns[0].key])));
  const newestLast = !(ys[0] > ys[ys.length - 1]);
  const rows0 = depth.detailed || shownAll.length <= per.cap || per.cap === 6 ? shownAll : newestLast ? shownAll.slice(-per.cap) : shownAll.slice(0, per.cap);
  // a sector's companies on a narrow answer on Auto: the five largest, the rest in "Detailed" (the coordinator, 27 Dec 2026)
  const rows = narrow && !depth.detailed && doc.type === "sector" && per.cap === 6 ? rows0.slice(0, 5) : rows0;
  const hidden = rowsAll.length - rows.length;
  const earlier = !depth.detailed && per.cap === 8 && shownAll.length > per.cap;
  // short cells everywhere but the names: the table is one of figures, whatever its columns' declared type
  // (a column of figures may hold a few words where a figure can't be given, "not like for like": it stays a column of figures)
  const figLike = (c: Column) => { const xs = rows.map((r) => r.cells[c.key]).filter(Boolean);
    return xs.filter((x) => "cell" in x).length * 2 >= xs.length && xs.every((x) => !("text" in x) || textOfCell(x).length <= 30); };
  const compact = b.columns.slice(1).every((c) => figLike(c) || rows.every((r) => { const x = r.cells[c.key]; return !x || "cell" in x || "blank" in x || textOfCell(x).length <= SHORT; }));
  const words = wordsOnly(b) && !compact;
  // a column of dates ("24 Dec 2026"): never a figure column; on a phone it stands under the row's name, quieter, so a date never breaks
  const isDate = (t: string) => /^(?:\d{1,2}[ \u00a0])?[A-Z][a-z]{2,8}[ \u00a0](?:19|20)\d{2}$/.test(t.trim());
  const dateCols = b.columns.slice(1).filter((c) => rows.some((r) => r.cells[c.key]) && rows.every((r) => { const x = r.cells[c.key]; return !x || "blank" in x || ("text" in x && isDate(textOfCell(x))); }));
  const figCols = b.columns.filter((c, j) => j > 0 && (compact || c.type !== "text") && !dateCols.includes(c));
  const isChange = (c: Column) => c.key === "chg" || /^change\b/i.test(c.label) || !!c.changeOf;
  // a figure column and the change column that follows it (the contract's `changeOf`, or a head that says "change")
  const pairOf = new Map<string, string>();
  figCols.forEach((c, k) => { const nx = figCols[k + 1]; if (nx && (nx.changeOf === c.key || (!nx.changeOf && /\bchange\b/i.test(nx.label) && !isChange(c)))) pairOf.set(c.key, nx.key); });
  const pairs = compact && pairOf.size > 0 && figCols.length > 3;
  const usesShort = (c: Column) => !!c.unit && rows.every((r) => { const x = r.cells[c.key]; if (!x || !("cell" in x)) return true; const cl = doc.cells[x.cell]; return cl.unit !== "inr_cr" || !!cl.short; });
  const allShort = figCols.length > 0 && (compact || figCols.every((c) => !c.unit || usesShort(c)));
  const tbl: Table = compact ? { ...b, columns: b.columns.map((c, j) => (j > 0 && c.type === "text" && !dateCols.includes(c) ? { ...c, type: "number" as const } : c)) } : b;
  const ph = phoneColumns(tbl, allShort ? 3 : 2);
  // by key: `tbl` may hold copies of the columns (a short text column read as a figure)
  const keep = b.columns.filter((c) => ph.keep.some((k) => k.key === c.key)), under = b.columns.filter((c) => ph.under.some((k) => k.key === c.key));
  // one unit over the figures ("₹ crore"), written once in the first head, only when every figure column but the changes has it: a unit that
  // only some columns carry ("₹ crore" over percent columns) stays in those columns' own figures
  const money = figCols.filter((c) => c.unit), plain = figCols.filter((c) => !isChange(c));
  const shared = allShort && money.length && new Set(money.map((c) => c.unit)).size === 1 && plain.every((c) => c.unit === money[0].unit) ? money[0].unit : undefined;
  const shortIn = (c: Column) => !!shared && c.unit === shared && usesShort(c);
  // the column a phone may move to the row's line below (a results table's earlier period); a comparison's companies are never moved
  // (never the only figure column: a table of one figure keeps it beside the name)
  const keptFigs = keep.slice(1).filter((c) => figCols.includes(c));
  const optional = allShort && !pairs && doc.type !== "comparison" && keptFigs.length >= 2 ? keptFigs.sort((a, c) => c.priority - a.priority)[0]?.key : undefined;
  const optCol = b.columns.find((c) => c.key === optional);
  // the figure columns a phone has no room for: each written in the row's line below ("Borrowings: ₹458 crore"), so no figure goes missing
  const dropCols = doc.type === "comparison" || pairs ? [] : figCols.filter((c) => !keep.includes(c));
  // the label-above drawing, for a row of several figures that can't fit; one figure beside a long name stays beside it
  const alt = !words && figCols.length >= 2 && !pairs;
  const box = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    const wrap = box.current, t = wrap?.querySelector<HTMLTableElement>(":scope > table.ans-main");
    if (!t || !wrap || (!optional && !alt)) return;
    const fit = () => {
      wrap.classList.remove("use-measures", "use-list"); t.classList.remove("tight", "squeeze");
      if (optional && t.scrollWidth > wrap.clientWidth + 1) t.classList.add("tight");
      // the row names' room for two words a line gives way before the table changes its drawing
      if (t.scrollWidth > wrap.clientWidth + 1) t.classList.add("squeeze");
      // only then, with the earlier period moved to the line below: a name running to four lines, or a row that still doesn't fit
      if (alt && wrap.clientWidth <= 620 && getComputedStyle(t).display !== "none") {
        const lines = (th: Element) => { const cs = getComputedStyle(th), lh = parseFloat(cs.lineHeight) || 20;
          return Math.round((th.getBoundingClientRect().height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)) / lh); };
        // (or a name one word to a line: "Tata / Consultancy / Services")
        const cramped = (th: Element) => { const n = lines(th); return n >= 4 || (n >= 3 && n >= th.textContent!.trim().split(/\s+/).length); };
        if ([...t.querySelectorAll("tbody th[scope=row]")].some(cramped) || t.scrollWidth > wrap.clientWidth + 1) wrap.classList.add("use-measures");
        // a very narrow answer where even the measures' values can't stand side by side whole: each value on its own line, its column's name
        // beside it (no figure is ever broken to fit, no sideways scroll)
        const m = wrap.querySelector<HTMLTableElement>(":scope > table.ans-measures");
        if (m && wrap.classList.contains("use-measures") && m.scrollWidth > wrap.clientWidth + 1) wrap.classList.add("use-list");
      }
    };
    fit();
    let live = true;
    void document.fonts?.ready.then(() => { if (live) fit(); });              // measured again once the house font has loaded
    if (typeof ResizeObserver === "undefined") return () => { live = false; };
    const ro = new ResizeObserver(fit);
    ro.observe(wrap);
    return () => { live = false; ro.disconnect(); };
  }, [optional, alt, rows.length]);
  const srcs = srcOf(b, rows.flatMap((r) => Object.values(r.cells).flatMap((x) => ("cell" in x ? [doc.cells[x.cell].source] : []))));
  const cls = (c: Column) => [c.key !== b.columns[0].key && (compact || c.type !== "text") ? "n" : "", !words && under.includes(c) ? "m" : "",
    !keep.includes(c) && !under.includes(c) && !(doc.type === "comparison" && figCols.includes(c)) ? "wide-only" : "",
    c.key === optional ? "fit-optional" : ""].filter(Boolean).join(" ") || undefined;
  const clsIn = (c: Column) => (cls(c) ?? "").replace("wide-only", "").trim() || undefined;   // the phone's own drawings show every figure column
  const cellOf = (r: Row, c: Column, best?: string): { body: ReactNode; tone: string } => {
    const x: TCell | undefined = r.cells[c.key];
    if (!x) return { body: "", tone: "" };
    if ("blank" in x) return { body: <span className="ans-blank">{x.blank}</span>, tone: "" };
    const mark = best === c.key ? <span className="ans-best" title={r.good === "down" ? "lower" : "higher"}><span aria-hidden="true">{r.good === "down" ? "↓" : "↑"}</span><span className="ans-sr">{r.good === "down" ? "lower" : "higher"}, </span> </span> : null;
    if ("text" in x) return { body: <>{mark}{isDate(textOfCell(x)) ? <span className="nobr">{textOfCell(x)}</span> : <Words l={x.text} links />}</>, tone: "" };
    const cl: Cell = doc.cells[x.cell];
    const tone = isChange(c) ? toneOf(cl, r.good) : "";
    return { body: <>{mark}<Fig k={x.cell} short={shortIn(c)} abbr /></>, tone };
  };
  // a column's name as a small label of its own, where no head stands above the value (a phone's stacked row, a line under the row)
  const lab = (c: Column, text = c.label) => <span className="ans-lab" aria-hidden="true">{text}</span>;
  // a change beside its figure's line: "Foreign: change in points" beside "Foreign investors" reads "Change in points"
  const pairLabel = (fig: Column, ch: Column) => { const m = /^([^:]{2,30}):\s*(.+)$/.exec(ch.label);
    return m && fig.label.toLowerCase().startsWith(m[1].toLowerCase()) ? m[2].charAt(0).toUpperCase() + m[2].slice(1) : ch.label; };
  const td = (r: Row, c: Column, best?: string, inPhone = false, labelled: boolean | string = false) => {
    const { body, tone } = cellOf(r, c, best);
    const k = [inPhone ? clsIn(c) : cls(c), tone, best === c.key ? "is-best" : ""].filter(Boolean).join(" ") || undefined;
    // "list": the label is drawn only in the narrowest drawing, where the values stand one under another
    return <td key={c.key} className={k} data-l={c.label}>{labelled === "list" ? <span className="ans-lab ans-lab-list" aria-hidden="true">{c.label}</span>
      : (labelled || words) && lab(c, typeof labelled === "string" ? labelled : c.label)}{body}</td>;
  };
  // a row's name; a solo row's `when` ("last 12 months") beside it, quieter
  const nameOf = (r: Row) => <>{cellOf(r, b.columns[0]).body}{r.when && <span className="ans-when"> {r.when}</span>}</>;
  // group heads, once per run of rows (a group whose rows all wait for "Detailed" has no head)
  // (nor has a group with one row shown: a heading over a single row says nothing the row doesn't; a `solo` row has none either)
  const groupHeads = (span: number) => { let last: string | undefined; return (r: Row) => { if (!r.group || r.group === last) return null; last = r.group;
    if (r.solo || rows.filter((x) => x.group === r.group).length < 2) return null;
    return <tr className="ans-grp"><th colSpan={span} scope="colgroup">{r.group}</th></tr>; }; };
  const g1 = groupHeads(b.columns.length);
  const main = <table className={"ans-tbl ans-main" + (words ? " txt" : "")}>
    <thead><tr>{b.columns.map((c, j) => <th key={c.key} scope="col" className={[cls(c), c.label.length > 18 ? "long" : ""].filter(Boolean).join(" ") || undefined}>{j === 0 && shared ? shared : c.label}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => {
      const means = !words ? under.map((c) => r.cells[c.key]).filter(Boolean) : [];
      const opt = <>{optCol && r.cells[optCol.key] && <div className="ans-under ans-opt">{optCol.label}: {cellOf(r, optCol).body}</div>}
        {dropCols.map((c) => (r.cells[c.key] ? <div key={c.key} className="ans-under ans-drop">{c.label}: {cellOf(r, c).body}</div> : null))}</>;
      const hasOpt = (!!optCol && !!r.cells[optCol.key]) || dropCols.some((c) => r.cells[c.key]);
      const best = bestOf(r);
      return <Fragment key={i}>
        {g1(r)}
        <tr className={means.length ? "has-m" : hasOpt ? "has-o" : undefined}>{b.columns.map((c, j) => j === 0
          ? <th key={c.key} scope="row">{nameOf(r)}</th> : td(r, c, best))}</tr>
        {(means.length > 0 || hasOpt) && <tr className={"ans-mrow" + (means.length ? "" : dropCols.some((c) => r.cells[c.key]) ? " drop-only" : " opt-only")}><td colSpan={keep.length}>{opt}
          {under.map((c) => (r.cells[c.key] ? <div key={c.key} className="ans-under ans-expl">{cellOf(r, c).body}</div> : null))}</td></tr>}
      </Fragment>;
    })}</tbody>
  </table>;
  // the phone's label-above drawing: the measure on its own line, its values under it, the meaning under them
  const g2 = groupHeads(figCols.length);
  const measures = alt ? <table className="ans-tbl ans-measures">
    <thead><tr>{figCols.map((c) => <th key={c.key} scope="col" className="n">{c.label}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => {
      const best = bestOf(r);
      const means = under.map((c) => r.cells[c.key]).filter(Boolean);
      return <Fragment key={i}>
        {g2(r)}
        <tr className="ans-nrow"><th colSpan={figCols.length} scope="colgroup">{nameOf(r)}</th></tr>
        <tr className={means.length ? "has-m" : undefined}>{figCols.map((c) => td(r, c, best, true, "list"))}</tr>
        {means.length > 0 && <tr className="ans-mrow2"><td colSpan={figCols.length}>{under.map((c) => (r.cells[c.key] ? <div key={c.key} className="ans-under ans-expl">{cellOf(r, c).body}</div> : null))}</td></tr>}
      </Fragment>;
    })}</tbody>
  </table> : null;
  // the phone's drawing of a table of short figures in pairs: the row's name, then one line per figure with its change beside it
  const g3 = groupHeads(3);
  const firsts = figCols.filter((c) => ![...pairOf.values()].includes(c.key));
  // the changes' name, said once at the top when every pair's change says the same ("Change in points"); else each change carries its own
  const chLabels = firsts.map((c) => { const ch = b.columns.find((x) => x.key === pairOf.get(c.key)); return ch ? pairLabel(c, ch) : ""; });
  const chHead = chLabels.length && chLabels.every((l) => l && l === chLabels[0]) ? chLabels[0] : null;
  const paired = pairs ? <table className="ans-tbl ans-pairs">
    <thead className={chHead ? undefined : "ans-sr"}><tr><th scope="col"><span className="ans-sr">{b.columns[0].label}</span></th>
      <th scope="col" className="n"><span className="ans-sr">Figure</span></th><th scope="col" className="n">{chHead ?? "Change"}</th></tr></thead>
    <tbody>{rows.map((r, i) => <Fragment key={i}>
      {g3(r)}
      <tr className="ans-nrow"><th colSpan={3} scope="colgroup">{nameOf(r)}</th></tr>
      {firsts.map((c) => { const ch = b.columns.find((x) => x.key === pairOf.get(c.key));
        return <tr key={c.key} className="ans-pair"><th scope="row">{c.label}</th>{td(r, c, bestOf(r), true)}{ch ? td(r, ch, undefined, true, chHead ? false : pairLabel(c, ch)) : <td />}</tr>; })}
    </Fragment>)}</tbody>
  </table> : null;
  return <figure ref={box} className={"ans-tblw" + (pairs ? " has-pairs" : "")}>
    {b.title && <figcaption className="ans-h">{b.title}<Cites ids={srcs} /></figcaption>}
    {main}{measures}{paired}
    {hidden > 0 && depth.onDetailed && <p className="ans-more-rows"><button type="button" onClick={depth.onDetailed}>{earlier && hidden === shownAll.length - rows.length
      ? `${hidden} earlier ${hidden === 1 ? per.unit.replace(/s$/, "") : per.unit}` : `${hidden} more ${hidden === 1 ? "row" : "rows"}`} in Detailed</button></p>}
    {b.note && <p className="ans-cap"><Words l={b.note} /></p>}
  </figure>;
}
