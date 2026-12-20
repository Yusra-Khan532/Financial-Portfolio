// Task #795 (FinLit AI plan D12, "from reader to analyst"): the helpers that turn a Learn doc into something a beginner can study, all read from
// the doc itself (no model, nothing sent anywhere):
//   termsOf       the doc's own terms (its "The terms used here" list, a <dl>), in the order written
//   readTable     a table as columns: the label column, each number column with its unit, the highest and lowest row (a total row is never one)
//   explainTable  that reading in plain sentences: what the table shows, what each column measures (the doc's own term where it defines it)
//   selfCheck     3 to 5 questions from the doc's terms and tables, each with the right answer, where to read it, and why
// Every figure in an explanation or a question is a cell of the table as printed; nothing is worked out beyond picking the largest and smallest.
import type { DocPayload } from "./learnApi";

export type Term = { term: string; meaning: string };
const parse = (html: string): Document => new DOMParser().parseFromString(html, "text/html");
const text = (n: Element | null | undefined): string => (n?.textContent ?? "").replace(/\s+/g, " ").trim();

/** The doc's terms: every <dt>/<dd> pair of its unlocked sections (the deep report's "The terms used here", and any other list of terms). */
export function termsOf(doc: Pick<DocPayload, "sections">): Term[] {
  const out: Term[] = [];
  for (const s of doc.sections) {
    if (s.locked || !s.body_html || !s.body_html.includes("<dt")) continue;
    const dts = Array.from(parse(s.body_html).querySelectorAll("dl dt"));
    for (const dt of dts) {
      const dd = dt.nextElementSibling?.tagName === "DD" ? dt.nextElementSibling : null;
      const term = text(dt), meaning = text(dd);
      if (term && meaning && !out.some((t) => t.term.toLowerCase() === term.toLowerCase())) out.push({ term, meaning });
    }
  }
  return out;
}

/** A printed figure as a number: "40,11,509", "65.1%", "13.2×", "₹1,234 Cr", "−3.2", "(3.2)". Null for a dash, a word or an empty cell. */
export function cellNumber(raw: string): number | null {
  const t = raw.replace(/\s+/g, "").replace(/[₹×x%]|Cr|crore|bps|pp|pts/gi, "").replace(/[−–]/g, "-");
  const m = /^\(?(-?[\d,]+(?:\.\d+)?)\)?$/.exec(t);
  if (!m || !/\d/.test(m[1])) return null;
  const v = Number(m[1].replace(/,/g, ""));
  return Number.isFinite(v) ? (raw.trim().startsWith("(") ? -v : v) : null;
}

/** The unit a printed figure carries: %, ×, crore, rupees, or none. */
export const unitOf = (raw: string): string => (/%/.test(raw) ? "%" : /×|\dx\b/i.test(raw) ? "x" : /\bcr\b|crore/i.test(raw) ? "cr" : /₹/.test(raw) ? "rs" : /bps|pp\b/i.test(raw) ? "pts" : "");

export type Column = { name: string; numeric: boolean; meaning?: string; high?: { row: string; value: string }; low?: { row: string; value: string } };
export type TableReading = { caption: string; rows: number; label: string; columns: Column[] };
const TOTAL = /^(?:all\b|total\b|overall\b|industry\b|sum\b|median\b|average\b)/i;

/** What a column measures, from the doc's own terms: a term named in the column's heading ("Net interest margin (NIM)" in "NIM %"). */
export function meaningOf(heading: string, terms: Term[]): string | undefined {
  const h = heading.toLowerCase();
  for (const t of terms) {
    const full = t.term.toLowerCase(), short = /\(([^)]+)\)/.exec(t.term)?.[1]?.toLowerCase(), bare = full.replace(/\s*\([^)]*\)\s*/g, "").trim();
    if ((short && new RegExp(`\\b${short.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(h)) || (bare.length > 2 && h.includes(bare))) return t.meaning;
  }
  return undefined;
}

export function readTable(table: HTMLTableElement, terms: Term[] = []): TableReading {
  const heads = Array.from(table.querySelectorAll("thead tr:last-child th, thead tr:last-child td")).map(text);
  const body = Array.from(table.querySelectorAll("tbody tr")).map((tr) => Array.from(tr.children).map((c) => ({ t: text(c), bold: !!c.querySelector("b, strong") })));
  const width = Math.max(heads.length, ...body.map((r) => r.length), 0);
  const names = Array.from({ length: width }, (_, i) => heads[i] || `Column ${i + 1}`);
  const rows = body.filter((r) => r.length && !(r[0].bold || TOTAL.test(r[0].t)));
  const columns: Column[] = names.map((name, i) => {
    const vals = rows.map((r) => ({ row: r[0]?.t ?? "", raw: r[i]?.t ?? "", v: cellNumber(r[i]?.t ?? "") })).filter((x) => x.v != null);
    // one measure per column: all its figures in one unit (a table laid out the other way, a company per column and a measure per row, mixes
    // crore, % and × in a column, and its highest and lowest would compare unlike things)
    const numeric = i > 0 && vals.length >= 2 && vals.length >= rows.length / 2 && new Set(vals.map((x) => unitOf(x.raw))).size === 1;
    const col: Column = { name, numeric, ...(meaningOf(name, terms) ? { meaning: meaningOf(name, terms) } : {}) };
    if (numeric) {
      const hi = vals.reduce((a, b) => (b.v! > a.v! ? b : a)), lo = vals.reduce((a, b) => (b.v! < a.v! ? b : a));
      if (hi.v !== lo.v) { col.high = { row: hi.row, value: hi.raw }; col.low = { row: lo.row, value: lo.raw }; }
    }
    return col;
  });
  return { caption: text(table.querySelector("caption")), rows: body.length, label: names[0] ?? "", columns };
}

/** The reading in plain sentences, for the "Explain this table" panel. */
export function explainTable(r: TableReading): string[] {
  const lines: string[] = [];
  const num = r.columns.filter((c) => c.numeric);
  lines.push(`${r.caption ? `“${r.caption}”: ` : ""}${r.rows} row${r.rows === 1 ? "" : "s"}, one per ${r.label ? r.label.toLowerCase() : "item"}${num.length ? `, with ${num.length} figure${num.length === 1 ? "" : "s"} for each` : ""}.`);
  for (const c of r.columns.slice(1)) {
    const parts = [`${c.name}:`];
    if (c.meaning) parts.push(c.meaning);
    if (c.high && c.low) parts.push(`Highest ${c.high.row} (${c.high.value}), lowest ${c.low.row} (${c.low.value}).`);
    if (parts.length > 1) lines.push(parts.join(" "));
  }
  lines.push("Read across a row for one item, down a column to compare items. A total or median row sums up the rows above it; a dash means the figure is not available. The figures are as printed in this report, on its date.");
  return lines;
}

export type Check = { id: string; q: string; options: string[]; answer: number; why: string; where: { key: string; title: string } };

/** A small, fixed shuffle from a seed (the same doc always gets the same questions in the same order). */
function rng(seed: string) {
  let h = 2166136261;
  for (const ch of seed) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); }
  return () => { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; return ((h >>> 0) % 10_000) / 10_000; };
}
const shuffle = <T,>(xs: T[], r: () => number): T[] => { const a = [...xs]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const cut = (s: string, n = 140) => (s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s);

/** 3 to 5 questions from the doc's own terms and tables (unlocked sections only); [] when the doc has too little to ask from. */
export function selfCheck(doc: Pick<DocPayload, "doc_id" | "sections">, terms: Term[] = termsOf(doc), max = 5): Check[] {
  const r = rng(doc.doc_id);
  const gloss = doc.sections.find((s) => !s.locked && s.body_html?.includes("<dt"));
  const out: Check[] = [];
  // tables first: reading a table is the analyst's skill
  for (const s of doc.sections) {
    if (s.locked || !s.body_html?.includes("<table")) continue;
    for (const [ti, t] of Array.from(parse(s.body_html).querySelectorAll("table")).entries()) {
      const rd = readTable(t as HTMLTableElement, terms);
      const rowsAll = Array.from(t.querySelectorAll("tbody tr")).map((tr) => ({ t: text(tr.children[0]), bold: !!tr.children[0]?.querySelector("b, strong") }))
        .filter((x) => x.t && !x.bold && !TOTAL.test(x.t)).map((x) => x.t);
      const col = shuffle(rd.columns.filter((c) => c.numeric && c.high), r)[0];
      const rows = [...new Set(rowsAll)];
      if (!col?.high || rows.length < 3) continue;
      const others = shuffle(rows.filter((x) => x !== col.high!.row), r).slice(0, 3);
      const options = shuffle([col.high.row, ...others], r);
      out.push({ id: `${s.key}-t${ti}`, q: `In the table ${rd.caption ? `“${cut(rd.caption, 90)}”` : `of “${s.title}”`}, which ${rd.label ? rd.label.toLowerCase() : "row"} has the highest “${col.name}”?`,
        options, answer: options.indexOf(col.high.row), why: `${col.high.row}: ${col.high.value}${col.low ? `; the lowest is ${col.low.row} (${col.low.value})` : ""}.`,
        where: { key: s.key, title: s.title } });
      break;                              // one question per section
    }
    if (out.length >= Math.ceil(max / 2)) break;
  }
  // then the terms: what does it mean?
  if (gloss && terms.length >= 4) {
    for (const t of shuffle(terms, r)) {
      if (out.length >= max) break;
      const wrong = shuffle(terms.filter((x) => x.term !== t.term), r).slice(0, 3).map((x) => cut(x.meaning));
      const options = shuffle([cut(t.meaning), ...wrong], r);
      out.push({ id: `term-${t.term}`, q: `What does “${t.term}” mean?`, options, answer: options.indexOf(cut(t.meaning)), why: `${t.term}: ${t.meaning}`, where: { key: gloss.key, title: gloss.title } });
    }
  }
  return out.length >= 3 ? out.slice(0, max) : [];
}
