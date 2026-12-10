// FinLit AI's answers, drawn for reading (task #201: "short, precise answers in bullet points rather than lengthy paragraphs; highlight important numbers,
// percentages, financial figures, CAGR, growth rates, margins and valuation multiples in bold; compact tables or charts wherever they improve understanding;
// include relevant sources"). Every answer is plain text: each line becomes a bullet, figures with a unit (₹, %, ×, crore) are bold, the source and the
// disclaimer sit apart under the points, and a line that is a series of years or quarters ("FY22 ₹7.22 L Cr, FY23 ₹8.93 L Cr, …") also gets a small bar
// chart. Nothing is read as HTML: the text is split and drawn as React text. Styles: styles/ask-ai.css (aif-a-).
// Task #290 (the team, 21 Nov 2026: "all ans to be presented in a specific format"): an answer written as numbered sections ("1. Business growth" and
// its "- " points) is drawn as one block per section, the heading above its points; a point's source in square brackets at its end ("[results
// filing, 17 Oct 2026, p.26]") is drawn small and muted after it. An answer without numbered headings is drawn as before.
// Task #538 (the team's question bank: a comparison "on the same measures, same period and same currency, ideally in a table"): lines written as a
// small table ("| measure | A | B |", its "|---|" line) are drawn as a compact table that scrolls on its own on a phone; nothing else changes.
// Task #601 (owner, 7 Dec 2026: "whatever the comparing things, that should be shown into table format"): a comparison is a table right after the
// lead line, then at most two sections. Every table in the answer is drawn where it stands: in the lead, or inside a numbered section, beside the
// sections (they were dropped when a table came first). Text cells wrap and read left to right, figure columns stay right-aligned on one line, and each
// table has a "Copy table" button (tab-separated, so it pastes into a spreadsheet as cells).
// Task #574: LaTeX math in an answer ("\((\text{FY26 EPS} ÷ \text{FY24 EPS} − 1) × 100\)") is turned into plain text first (lib/plainMath).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { plainMath } from "../lib/plainMath";
import { LINK, linkLabel, plainLinks, safeHref } from "../lib/answerLinks";

const MINUS = "−";
/** A figure worth bold: money, a percentage, a multiple or a crore/lakh amount (a bare year or count is left plain). */
const FIG = /((?:[+−-])?₹\s?[\d,]+(?:\.\d+)?(?:\s?(?:L Cr|Cr|lakh crore|crore|lakh))?|(?:[+−-])?\d[\d,]*(?:\.\d+)?\s?(?:%|×|x\b|L Cr\b|Cr\b|crore\b|lakh crore\b|bps\b))/g;
const SOURCE = /^\s*(Source|Sources|Data|From)\s*:/i;
const DISCLAIMER = /not a recommendation|not investment advice|Information only|Past returns do not guarantee/i;
/** Task #349: the server's marker on an answer cut by its length or time ("(cut short; ask for the rest)") or stopped by a refusal ("(stopped
 *  early: …)"): drawn as a plain note under the points, never as one of them. */
export const CUT = /^\((?:cut short|stopped early)\b[^)]*\)$/i;

/** A section heading: "1. Business growth", "**2. Asset quality**" or "## 3. Margins" (a numbered line that is not itself a point). */
const HEAD = /^(?:#{1,4}\s*)?\**\s*(\d{1,2})[.)]\s+(.{2,80}?)\s*\**\s*:?\s*$/;
/** A point's source at its end, in square brackets. */
const CITE = /\s*\[([^\]\n]{3,120})\]\s*\.?\s*$/;

export type Section = { n: string; title: string; points: string[] };
/** Split the answer's points into a lead (lines before the first heading) and numbered sections; null when there are fewer than two headings. */
/** Task #613: the unnumbered summary heading a Detailed answer opens with ("Key takeaways"), drawn as its own highlighted section. */
const KEY_HEAD = /^(?:#{1,4}\s*)?\**\s*(key takeaways|key points|takeaways|at a glance|in short|bottom line)\s*\**\s*:?\s*$/i;
export function sectionsOf(lines: string[], min = 2): { lead: string[]; sections: Section[] } | null {
  const lead: string[] = [], sections: Section[] = [];
  for (const l of lines) {
    const k = l.match(KEY_HEAD);
    if (k) { sections.push({ n: "", title: k[1][0].toUpperCase() + k[1].slice(1).toLowerCase(), points: [] }); continue; }
    const h = l.match(HEAD);
    if (h && !/^[•\-*]\s/.test(l)) { sections.push({ n: h[1], title: h[2].replace(/\*\*/g, "").trim(), points: [] }); continue; }
    if (sections.length) sections[sections.length - 1].points.push(l); else lead.push(l);
  }
  return sections.filter((x) => x.n).length >= min || (sections.length >= min && sections.some((x) => x.n)) ? { lead, sections } : null;
}

/** One point: its text, its source (if bracketed at the end) small after it, and a small chart for a series of periods. */
function Point({ line, k }: { line: string; k: string }) {
  const body = line.replace(/^[•\-*]\s+/, ""), cite = body.match(CITE), text = cite ? body.slice(0, cite.index) : body, s = seriesOf(text);
  return <li>{inline(text, k)}{cite && <span className="aif-a-cite"> {cite[1]}</span>}{s && <Bars points={s.points} unit={s.unit} />}</li>;
}

/** Task #349 fix F (the founder's Gold QA): a source label in square brackets anywhere in a line ("[FinLit portfolio page, 24 Nov 2026]"), not only at
 *  the end of a point, nor only in a point (a lead line too): it showed as plain text. A bracket is a source when it holds a date or a source's name;
 *  a Markdown link "[text](url)" is not one. */
const CITE_ANY = /(\s*\[[^\]\n]{3,120}\](?!\())/g;
const CITE_LIKE = /\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* \d{4}|\b(?:19|20)\d{2}\b|\b(?:FinLit|page|filing|report|card|disclosure|transcript|presentation|call|NSE|BSE|RBI|MoSPI|AMFI|SEBI|Sector Pulse|Sector Rotation|Prism|Moneycontrol|source)\b/i;
export const isCite = (bracketed: string): boolean => CITE_LIKE.test(bracketed);

/** Task #610: a web source written as a link ("[federalreserve.gov](https://...)", in brackets or not) or a bare address is drawn as a small source
 *  label, the source's name ("Federal Reserve"), that opens the page in a new tab; never raw Markdown, an address or a domain. */
function inline(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0, n = 0;
  for (const m of text.matchAll(LINK)) {
    const href = safeHref(m[2] || m[0].trim()), at = m.index ?? 0;
    if (!href) continue;                                                         // not a web page: left as it is, plain text
    out.push(...cited(text.slice(last, at).replace(/\s+$/, ""), `${key}x${n}`));   // the label keeps its own small gap
    out.push(<a key={`${key}l${n}`} className="aif-a-cite aif-a-link" href={href} target="_blank" rel="noopener noreferrer nofollow" title={href}>{linkLabel(m[1], href)}</a>);
    last = at + m[0].length; n++;
  }
  out.push(...cited(text.slice(last), `${key}x${n}`));
  return out;
}

/** **bold** marked by the answer itself, then the figures; a source in square brackets is drawn small and muted, wherever it sits. */
function cited(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  text.split(CITE_ANY).forEach((seg, c) => {
    const inner = c % 2 ? seg.trim().slice(1, -1) : "";
    if (c % 2 && isCite(inner)) { out.push(<span key={`${key}c${c}`} className="aif-a-cite"> {inner}</span>); return; }
    out.push(...bolded(seg, `${key}.${c}`));
  });
  return out;
}

function bolded(text: string, key: string): ReactNode[] {
  const out: ReactNode[] = [];
  text.split(/(\*\*[^*\n]+\*\*)/g).forEach((part, i) => {
    if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) { out.push(<b key={`${key}b${i}`}>{part.slice(2, -2)}</b>); return; }
    part.split(FIG).forEach((bit, j) => { if (!bit) return; out.push(j % 2 ? <b key={`${key}f${i}.${j}`} className="aif-a-n">{bit}</b> : bit); });
  });
  return out;
}

export type SeriesPoint = { label: string; value: number; text: string };
const POINT = /(FY\d{2}|Q[1-4](?:\s?FY\d{2})?|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s\d{4})\s+([+−-]?₹?\s?[\d,]+(?:\.\d+)?)\s?(L Cr|Cr|%|×)?/g;
/** A line that lists a figure for three or more periods in one unit, as a series for a small chart; null otherwise. */
export function seriesOf(line: string): { points: SeriesPoint[]; unit: string } | null {
  const pts: SeriesPoint[] = [], units = new Set<string>();
  for (const m of line.matchAll(POINT)) {
    const v = Number(m[2].replace(/[₹,\s+]/g, "").replace(/^[−-]/, "-"));
    if (!Number.isFinite(v)) continue;
    // the figure as the answer wrote it (9.80 stays 9.80)
    pts.push({ label: m[1], value: v, text: m[2].replace(/[₹\s+]/g, "").replace(/^-/, MINUS) }); units.add((m[3] ?? "") + (m[2].includes("₹") ? "₹" : ""));
  }
  return pts.length >= 3 && units.size === 1 ? { points: pts, unit: [...units][0] } : null;
}

function Bars({ points, unit }: { points: SeriesPoint[]; unit: string }) {
  // drawn at its real width, so the 11px labels stay 11px on a phone; when a bar is too narrow for its figures, every other one is labelled (the latest always is)
  const ref = useRef<SVGSVGElement>(null), [W, setW] = useState(440);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => { const w = Math.round(el.getBoundingClientRect().width); if (w > 0) setW(w); });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const H = 112, top = 20, bottom = 20, max = Math.max(...points.map((p) => p.value), 0), min = Math.min(...points.map((p) => p.value), 0), span = max - min || 1;
  const bw = W / points.length, zero = top + (max / span) * (H - top - bottom);
  // about 6.6px a character at 11px: the widest label or figure, with a little air, against the width of one bar
  const need = Math.max(...points.map((p) => Math.max(p.text.length, p.label.replace(/^([A-Z][a-z]{2})\w*\s\d{2}(\d{2})$/, "$1 ’$2").length))) * 6.6 + 6;
  const step = need > W / points.length ? 2 : 1, shown = (i: number) => (points.length - 1 - i) % step === 0;
  const short = (l: string) => l.replace(/^([A-Z][a-z]{2})\w*\s(\d{2})(\d{2})$/, "$1 ’$3");   // "Dec 2024" -> "Dec ’24", so eight quarters fit
  return (
    <svg ref={ref} className="aif-a-bars" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={points.map((p) => `${p.label} ${p.text}${unit.replace("₹", "")}`).join(", ")}>
      <line x1="0" x2={W} y1={zero} y2={zero} className="aif-a-axis" />
      {points.map((p, i) => {
        const y = top + ((max - Math.max(p.value, 0)) / span) * (H - top - bottom), h = Math.max(1, (Math.abs(p.value) / span) * (H - top - bottom));
        const last = i === points.length - 1;
        // on a narrow chart the end labels are pinned inside its edges, so "Sep ’26" is never cut off
        const tight = need > bw, cx = i * bw + bw / 2, ax = tight && last ? W - 1 : tight && i === 0 ? 1 : cx, anchor = tight && last ? "end" : tight && i === 0 ? "start" : "middle";
        return (<g key={p.label + i}>
          <rect x={i * bw + bw * 0.18} y={p.value >= 0 ? y : zero} width={bw * 0.64} height={h} rx="2" className={"aif-a-bar" + (last ? " on" : "") + (p.value < 0 ? " neg" : "")} />
          {shown(i) && <text x={cx} y={p.value >= 0 ? y - 4 : zero + h + 12} textAnchor="middle" className="aif-a-v">{p.text}</text>}
          {shown(i) && <text x={ax} y={H - 4} textAnchor={anchor} className="aif-a-l">{short(p.label)}</text>}
        </g>);
      })}
    </svg>);
}

/** Task #538: the first table in the answer ("| a | b |" lines, at least a header and one row; the "|---|" line is dropped), or null. */
export type Table = { start: number; end: number; head: string[]; rows: string[][] };
const ROW = /^\|.*\|$/, RULE = /^\|(?:\s*:?-{2,}:?\s*\|)+$/;
export function tableOf(lines: string[]): Table | null {
  const start = lines.findIndex((l) => ROW.test(l) && !RULE.test(l));
  if (start < 0) return null;
  let end = start;
  while (end < lines.length && ROW.test(lines[end])) end++;
  const cells = (l: string) => l.slice(1, -1).split("|").map((c) => c.trim());
  const body = lines.slice(start, end).filter((l) => !RULE.test(l)).map(cells);
  if (body.length < 2) return null;
  const width = body[0].length;
  return { start, end, head: body[0], rows: body.slice(1).map((r) => (r.length >= width ? r.slice(0, width) : [...r, ...Array(width - r.length).fill("")])) };
}

/** Task #601: every table in the answer's lines, in order (each as tableOf would find it), or [] when there is none. */
export function tablesOf(lines: string[]): Table[] {
  const out: Table[] = [];
  let from = 0;
  while (from < lines.length) {
    const t = tableOf(lines.slice(from));
    if (!t) break;
    out.push({ ...t, start: t.start + from, end: t.end + from });
    from += t.end;
  }
  return out;
}

/** A column of figures (most of its cells are a number, a % or a ₹ amount): right-aligned on one line; any other column wraps and reads left to right. */
const NUMERIC = /^[\s(]*[+−-]?(?:₹\s?)?[\d,]+(?:\.\d+)?\s?(?:%|×|x|cr|crore|L Cr|lakh|bps|pts|days|years?)?\)?\s*$/i;
export function figureColumns(t: Table): boolean[] {
  return t.head.map((_, j) => j > 0 && t.rows.length > 0 && t.rows.filter((r) => NUMERIC.test(r[j].replace(/\*\*/g, "").replace(CITE, ""))).length * 2 > t.rows.length);
}

/** Task #601: the table as tab-separated lines, the way a spreadsheet pastes it (markdown bold and the source brackets left out). */
export function tableText(t: Table): string {
  const clean = (c: string) => plainLinks(c.replace(/\*\*/g, "")).replace(/\t/g, " ").trim();   // task #610: a link as "name (address)"
  return [t.head, ...t.rows].map((r) => r.map(clean).join("\t")).join("\n");
}

function TableView({ t }: { t: Table }) {
  const fig = figureColumns(t), [copied, setCopied] = useState(false);
  const copy = () => { void navigator.clipboard?.writeText(tableText(t)).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1600); }).catch(() => {}); };
  return (
    <div className="aif-a-tblw">
      <div className="aif-a-tw" role="region" aria-label="Comparison table" tabIndex={0}>
        <table className="aif-a-tbl">
          <thead><tr>{t.head.map((h, i) => <th key={i} scope="col" className={fig[i] ? "num" : undefined}>{inline(h.replace(/\*\*/g, ""), "h" + i)}</th>)}</tr></thead>
          <tbody>{t.rows.map((r, i) => <tr key={i}>{r.map((c, j) => j === 0 ? <th key={j} scope="row">{inline(c.replace(/\*\*/g, ""), `r${i}.${j}`)}</th>
            : <td key={j} className={fig[j] ? "num" : undefined}>{inline(c, `r${i}.${j}`)}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <button type="button" className="aif-a-tcopy" onClick={copy} aria-label="Copy table">{copied ? "Copied" : "Copy table"}</button>
    </div>);
}

/** Task #601: the answer's lines with each table replaced by one marker line, so a table can stand in the lead or inside a section. */
const MARK = "\u0000T";
function marked(lines: string[]): { lines: string[]; tables: Table[] } {
  const tables = tablesOf(lines);
  if (!tables.length) return { lines, tables };
  const out: string[] = [];
  let at = 0;
  tables.forEach((t, i) => { out.push(...lines.slice(at, t.start), MARK + i); at = t.end; });
  out.push(...lines.slice(at));
  return { lines: out, tables };
}

/** Task #270: the answer's closing stance ("**Stance: Mixed (positive on growth, negative on inflation).**") and the one line that sums it up. */
const STANCE = /^[•\-*\s]*\**\s*Stance\s*:\s*(.+?)\**\s*$/i;
export function stanceOf(lines: string[]): { at: number; word: string; why: string; sum: string | null } | null {
  for (let i = lines.length - 1; i >= 0; i--) {
    const m = lines[i].match(STANCE);
    if (!m) continue;
    const body = m[1].replace(/\*\*/g, "").replace(/\.$/, "").trim(), p = body.indexOf("(");
    const next = lines[i + 1], sum = next && !SOURCE.test(next) && !DISCLAIMER.test(next) && !STANCE.test(next) ? next.replace(/^[•\-*]\s+/, "") : null;
    return { at: i, word: (p > 0 ? body.slice(0, p) : body).trim(), why: p > 0 ? body.slice(p + 1).replace(/\)\s*$/, "").trim() : "", sum };
  }
  return null;
}

/** The answer, drawn: points, then the stance and its summary line (task #270), then the source and the disclaimer. */
export function AnswerText({ text: raw, plain = false }: { text: string; plain?: boolean }) {
  const text = plainMath(raw);   // task #574: a formula reads as plain text, never as LaTeX markup
  const lines0 = text.split("\n").map((l) => l.trim()).filter(Boolean), cut = lines0.filter((l) => CUT.test(l));
  // Task #404: the FinLit Prism card's AI summary is a 3-4 sentence stance, read as one short paragraph, never cut into points.
  if (plain) return <div className="aif-a"><div className="aif-a-lead">{lines0.map((l, i) => <p key={i}>{inline(l, "p" + i)}</p>)}</div></div>;
  const all = lines0.filter((l) => !CUT.test(l)), st = stanceOf(all);
  const lines = st ? all.filter((_, i) => i !== st.at && !(st.sum != null && i === st.at + 1)) : all;
  const points = lines.filter((l) => !SOURCE.test(l) && !DISCLAIMER.test(l)), sources = lines.filter((l) => SOURCE.test(l)), notes = lines.filter((l) => !SOURCE.test(l) && DISCLAIMER.test(l));
  const tone = st ? (/^negative/i.test(st.word) ? "neg" : /cautiously negative/i.test(st.word) ? "cneg" : /^positive/i.test(st.word) ? "pos" : /cautiously positive/i.test(st.word) ? "cpos" : "mix") : "";
  // task #601: a comparison is a table and then at most two sections, so beside a table one numbered section is drawn as a section too
  const mk = marked(points), secs = sectionsOf(mk.lines, mk.tables.length ? 1 : 2);
  const isMark = (l: string) => l.startsWith(MARK), tbl = (l: string, k: string) => <TableView key={k} t={mk.tables[Number(l.slice(MARK.length))]} />;
  // runs of points as one list each, a table between them where it stands (task #601)
  const items = (ls: string[], k: string) => {
    const out: ReactNode[] = [];
    let run: string[] = [];
    const flush = (i: number) => { if (run.length) out.push(<ul key={k + "u" + i} className="aif-a-pts">{run.map((l, j) => <Point key={j} line={l} k={`${k}${i}.${j}`} />)}</ul>); run = []; };
    ls.forEach((l, i) => { if (isMark(l)) { flush(i); out.push(tbl(l, k + "t" + i)); } else run.push(l); });
    flush(ls.length);
    return out;
  };
  // the lead: its lines before the first table as short paragraphs, then the table and whatever follows it
  const lead = (ls: string[]) => {
    const m = ls.findIndex(isMark), head = m < 0 ? ls : ls.slice(0, m);
    return <>
      {head.length > 0 && <div className="aif-a-lead">{head.map((l, i) => <p key={i}>{inline(l.replace(/^[•\-*]\s+/, ""), "l" + i)}</p>)}</div>}
      {m >= 0 && items(ls.slice(m), "lt")}
    </>;
  };
  return (
    <div className="aif-a">
      {secs ? <>
        {lead(secs.lead)}
        {secs.sections.map((sec, i) => (
          <section key={i} className={"aif-a-sec" + (sec.n ? "" : " aif-a-key")} aria-label={sec.n ? `${sec.n}. ${sec.title}` : sec.title}>
            <h4 className="aif-a-h">{sec.n ? `${sec.n}. ${sec.title}` : sec.title}</h4>
            {sec.points.length > 0 && items(sec.points, "s" + i + ".")}
          </section>))}
      </> : mk.tables.length ? lead(mk.lines) : points.length > 0 && <ul className="aif-a-pts">{points.map((l, i) => <Point key={i} line={l} k={String(i)} />)}</ul>}
      {st && <div className={"aif-a-st " + tone} role="note" aria-label="In short">
        <p className="aif-a-st-h"><b>Stance: {st.word}</b>{st.why && <span> ({st.why})</span>}</p>
        {st.sum && <p className="aif-a-st-s">{inline(st.sum, "st")}</p>}
      </div>}
      {cut.map((l, i) => <p key={"c" + i} className="aif-a-cut" role="note">{l[1].toUpperCase() + l.slice(2, -1)}</p>)}
      {sources.map((l, i) => <p key={"s" + i} className="aif-a-src">{inline(l, "s" + i)}</p>)}
      {notes.map((l, i) => <p key={"d" + i} className="aif-a-disc">{l}</p>)}
    </div>);
}
