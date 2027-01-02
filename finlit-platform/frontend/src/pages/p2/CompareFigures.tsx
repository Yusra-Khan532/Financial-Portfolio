// Phase 2 pack 04 (switch p2_compare): "Compare two figures" in Query builder. A row that writes a figure-against-figure line (ROCE > ROE) for the
// member, six example chips, and the small pieces the page adds while the switch is on: the NEW tag in "Browse all ratios", the FY under a symbol in
// the results, the compared lines in code style beside the count, and the "Compare two figures" questions. Comparing one figure with another already
// works when typed: nothing here changes how a query is read or run (the server reads the 11 new names only while the switch is on).
import { useId, useMemo, useRef, useState } from "react";
import type { FaqGroup } from "../../lib/p2FaqGroups";
import type { Ratio } from "../../lib/query";
import { InfoButton } from "../../components/InfoButton";
import { useInfoPop } from "../../components/Info";
import "../../styles/p2-compare.css";
import { NewTag as DatedTag, tagShows } from "../../components/NewTag";

type Kind = "cr" | "pct" | "inr" | "xpe" | "xde" | "f" | "m" | "z";
/** The two menus: [group title, [key, the name written into the line]]. Every name is one the query language reads (tests/test_p2_compare.py). */
export const MENU: [string, [string, string][]][] = [
  ["Valuation and size", [["market_cap", "Market cap"], ["pe", "P/E"], ["price", "Price"]]],
  ["Returns and growth", [["roce", "ROCE"], ["roe", "ROE"], ["sales_cagr_3y", "Sales growth 3Y"], ["profit_cagr_3y", "Profit growth 3Y"], ["ret_1y", "1-year return"]]],
  ["Debt", [["debt_to_equity", "Debt to equity"]]],
  ["Yearly figures · new", [["sales_fy", "Sales FY"], ["sales_fy1", "Sales FY-1"], ["sales_fy2", "Sales FY-2"], ["profit_fy", "Net profit FY"], ["profit_fy1", "Net profit FY-1"], ["profit_fy2", "Net profit FY-2"]]],
  ["Price averages · new", [["avg50", "50-day average"], ["avg200", "200-day average"]]],
  ["Accounting checks · new", [["piotroski_f", "Piotroski F"], ["beneish_m", "Beneish M"], ["altman_z", "Altman Z"]]],
];
/** What kind each figure is. Only figures of one kind can be compared; P/E and Debt to equity are both multiples of different things, and each
 *  accounting score is its own index, so those are compared with a value instead. */
export const KIND: Record<string, Kind> = {
  market_cap: "cr", pe: "xpe", price: "inr", roce: "pct", roe: "pct", sales_cagr_3y: "pct", profit_cagr_3y: "pct", ret_1y: "pct", debt_to_equity: "xde",
  sales_fy: "cr", sales_fy1: "cr", sales_fy2: "cr", profit_fy: "cr", profit_fy1: "cr", profit_fy2: "cr", avg50: "inr", avg200: "inr", piotroski_f: "f", beneish_m: "m", altman_z: "z",
};
const KIND_NAME: Record<Kind, string> = { cr: "an amount in ₹ Cr", pct: "a percentage", inr: "a price in ₹", xpe: "a multiple", xde: "a multiple", f: "a score out of 9", m: "an index", z: "an index" };
const NEW_KEYS = new Set(MENU.slice(3).flatMap(([, items]) => items.map(([k]) => k)));  // gitleaks:allow
export const CMP_OPS: [string, string][] = [[">", "is greater than"], [">=", "is at least"], ["<", "is less than"], ["<=", "is at most"]];
/** The six example chips: each fills the box and runs. */
export const COMPARE_EXAMPLES: [string, string][] = [
  ["Sales rose two years running", "Sales FY > Sales FY-1\nSales FY-1 > Sales FY-2"],
  ["Price above its 200-day average", "Price > 200-day average"],
  ["50-day average above 200-day", "50-day average > 200-day average"],
  ["ROCE above ROE", "ROCE > ROE"],
  ["Profit up by a quarter or more", "Net profit FY >= 1.25 * Net profit FY-1"],
  ["F-score 7 or more, little debt", "Piotroski F >= 7\nDebt to equity < 0.5"],
];
/** #660 10-if: the i opens the site's explanation popover (hover, focus or tap; a tap keeps it until a tap outside), as the page's other i's do,
 *  with a short spoken name; the text no longer sits in the button's name or a hover-only title. */
const TIP_G = { key: "p2-compare", label: "Compare two figures", what: "" };
function CompareInfo() {
  const show = useInfoPop(), touch = useRef(false), g = { ...TIP_G, what: TIP };
  return <InfoButton className="p2-i" label="About Compare two figures" onPointerDown={(e) => { touch.current = e.pointerType === "touch"; }}
    onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)} onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)}
    onClick={(e) => { e.stopPropagation(); show(g, e.currentTarget, touch.current); }} />;
}
const TIP = "Builds a figure-against-figure line for you. Only figures of the same kind can be compared, so the others are greyed out. Times lets you ask for, say, 1.25 times the other figure.";

/** "1.25" -> "1.25 * "; empty or 1 -> "" (the line then compares the figures as they are). */
const times = (k: string) => (k.trim() && +k.trim() !== 1 ? `${k.trim()} * ` : "");
export const timesOk = (k: string) => k.trim() === "" || (/^\d*\.?\d+$/.test(k.trim()) && +k.trim() > 0);
export const lineOf = (a: string, op: string, k: string, b: string) => `${a} ${op} ${times(k)}${b}`;

export function NewTag() {
  return tagShows("compareFigures") ? <span className="p2-root" data-p2="compare-new"><DatedTag of="compareFigures" className="p2-new" /></span> : null;
}

export function CompareFigures({ ratios, onAdd, onExample }: { ratios: Ratio[]; onAdd: (line: string) => void; onExample: (query: string) => void }) {
  const uid = useId();
  const have = useMemo(() => new Set(ratios.map((r) => r.key)), [ratios]);
  const menu = useMemo(() => MENU.map(([g, items]) => [g, items.filter(([k]) => have.has(k))] as [string, [string, string][]]).filter(([, items]) => items.length), [have]);
  const flat = useMemo(() => menu.flatMap(([, items]) => items), [menu]);
  const name = (k: string) => flat.find(([x]) => x === k)?.[1] ?? k;
  const [a, setA] = useState("roe"), [op, setOp] = useState(">"), [k, setK] = useState(""), [b0, setB] = useState("roce");
  // the second figure follows the first: another figure of the same kind (the first of the list when the current one is the wrong kind)
  const partner = (x: string) => flat.find(([y]) => y !== a && KIND[y] === KIND[a])?.[0] ?? x;
  const b = b0 !== a && KIND[b0] === KIND[a] ? b0 : partner(b0);
  const alone = !flat.some(([y]) => y !== a && KIND[y] === KIND[a]);
  const okTimes = timesOk(k);
  const line = lineOf(name(a), op, k, name(b));
  const usesNew = NEW_KEYS.has(a) || NEW_KEYS.has(b);
  const can = !alone && okTimes && have.has(a) && have.has(b);
  if (!flat.length) return null;
  const options = menu.map(([g, items]) => <optgroup key={g} label={g}>{items.map(([key, label]) => <option key={key} value={key}>{label}</option>)}</optgroup>);
  const options2 = menu.map(([g, items]) => <optgroup key={g} label={g}>{items.map(([key, label]) => <option key={key} value={key} disabled={key === a || KIND[key] !== KIND[a]}>{label}</option>)}</optgroup>);
  return (
    <div className="p2-root" data-p2="compare">
      <div className="p2-cmp" id="p2-cmp" role="group" aria-labelledby={`${uid}-t`}>
        <div className="p2-cmph"><b id={`${uid}-t`} className="p2-cmpt">Compare two figures</b><DatedTag of="compareFigures" className="p2-new" /><CompareInfo />
          <span className="p2-cmps">Builds a line such as ROCE &gt; ROE. Both figures must be the same kind: two percentages, two amounts, two prices.</span></div>
        <div className="p2-cmpr">
          <select className="p2-sel p2m-a" aria-label="First figure" value={a} onChange={(e) => setA(e.target.value)}>{options}</select>
          <select className="p2-sel p2m-op" aria-label="Comparison" value={op} onChange={(e) => setOp(e.target.value)}>{CMP_OPS.map(([o, say]) => <option key={o} value={o}>{say}</option>)}</select>
          <label className="p2-cmk"><input className="p2-sel p2m-k" inputMode="decimal" placeholder="1" aria-label="Times" aria-invalid={!okTimes} value={k} onChange={(e) => setK(e.target.value)} /><span aria-hidden="true">×</span></label>
          <select className="p2-sel p2m-b" aria-label="Second figure" value={b} onChange={(e) => setB(e.target.value)}>{options2}</select>
          <button type="button" className="p2-btn p2m-add" disabled={!can} onClick={() => can && onAdd(line)}>Add line</button>
        </div>
        <div className={"p2-cmsg" + (can ? "" : " p2m-err")} role="status">
          {alone ? `${name(a)} is ${KIND_NAME[KIND[a]]}; nothing else is the same kind, so compare it with a value instead.`
            : !okTimes ? "Times must be a number above 0, like 1.5."
            : <>Adds: <code className="p2-code">{line}</code>{usesNew && <span className="p2-mut"> · uses a new field</span>}</>}
        </div>
        <div className="p2-cmpx"><span className="p2-cmps">Examples that compare figures:</span>
          {COMPARE_EXAMPLES.map(([t, q]) => <button key={t} type="button" className="p2-chip" onClick={() => onExample(q)}>{t}</button>)}</div>
      </div>
    </div>
  );
}

/** A line in a query that compares a figure with another figure (its right side is not a plain value). */
export const comparesFigures = (line: string) => /(>=|<=|!=|<>|>|<|=)\s*(?![-+]?[\d.(₹]|rs\b|inr\b|yes\b|no\b|true\b|false\b|large\b|mid\b|small\b|micro\b)\S/i.test(line);

/** Beside the count after a run: the query's figure-against-figure lines, in code style. Nothing when the query has none. */
export function ComparedLines({ query }: { query: string }) {
  const lines = query.split(/\n|\bAND\b/i).map((s) => s.trim()).filter(Boolean);
  if (!lines.some(comparesFigures)) return null;
  return <span className="p2-root" data-p2="compare-count"> · {lines.map((l, i) => <span key={i}>{i > 0 && " and "}<code className="p2-code">{l}</code></span>)}</span>;
}

/** "FY26" under a company in the results, when the query uses a yearly figure. */
export function FyTag({ fy }: { fy?: string | null }) {
  return fy ? <span className="p2-root" data-p2="compare-fy"><span className="p2-fy">{fy}</span></span> : null;   // its own line under the name, so a long name never hides it
}

// ---- "Questions about this page": the Compare two figures group (FAQ.qb), registered by the page while the switch is on (lib/p2FaqGroups.ts)
export const COMPARE_FAQ: FaqGroup = {
  id: "query-builder-compare", title: "Compare two figures", items: [
    { q: "Can I compare two figures?", a: "Yes. Type a line like ROCE > ROE, or use Compare two figures to build it. Both figures must be the same kind." },
    { q: "Why can’t I compare P/E with ROE?", a: "P/E is a multiple and ROE is a percentage, so the comparison has no meaning. The query shows an error instead of guessing." },
    { q: "What are FY, FY-1 and FY-2?", a: "The latest full financial year and the two before it, from the reported statements." },
    { q: "Can I scale a figure?", a: "Yes: Net profit FY >= 1.25 * Net profit FY-1 lists companies whose profit grew by a quarter or more." },
  ],
};
