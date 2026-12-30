// FinLit AI's answer document on the page (docs/finlit-ai/ANSWER-PRESENTATION.md; the contract is docs/finlit-ai/answer-doc/schema.json, owned by the
// answer-format session). The server fills every figure as a cell with its final `display` (Indian grouping, sign, "loss of"); words refer to a
// cell as "{np.now}". This file checks the document again so nothing invalid is drawn: a block of a kind it doesn't know is skipped, a block that
// breaks its limits or names a cell the document lacks is left out, and a document without its verdict first is not drawn at all (the answer's
// plain text stays, as before). It never formats a cell: `display` is final; a chart's `value` is only placed, and named in its labels. Pure.

export const DOC_VERSION = 1;
export type Unit = "inr_cr" | "inr" | "pct" | "pct2" | "pp" | "pp2" | "pts2" | "inr0" | "num" | "pctn" | "ppn" | "x" | "x2" | "count" | "days" | "text";
export type Derived = { formula: string; op: string; inputs: string[] };
export type Cell = { value: number | string; unit: Unit; period: string; basis: string | null; source: string; display: string; short?: string;
  derived?: Derived; signed?: boolean; loss?: boolean };
export type Source = { id: string; n: number; name: string; date?: string; page?: number; link?: string };

/** A line of words with its cells in place: text runs, and cells (drawn as their display). */
export type Run = { t: string } | { cell: string };
export type Line = Run[];

export type TCell = { cell: string } | { text: Line } | { blank: string };
export type Column = { key: string; label: string; type: "text" | "money" | "percent" | "multiple" | "number" | "date"; unit?: string; priority: number; /** the figure column this one is the change of */ changeOf?: string };

export type Verdict = { kind: "verdict"; sources?: string[]; text: Line };
export type Scope = { kind: "scope"; sources?: string[]; text: Line };
export type NotHold = { kind: "nothold"; sources?: string[]; text: Line };
export type HowToRead = { kind: "howtoread"; sources?: string[]; title?: string; text: Line; source?: string };
export type Good = "up" | "down" | "none";
export type KeyFigures = { kind: "keyfigures"; sources?: string[]; items: { name: string; cell: string; change?: string; says?: Line; good?: Good }[] };
export type Bridge = { kind: "bridge"; sources?: string[]; title: string; items: { name: string; cell: string }[]; total: { name: string; cell: string }; note?: Line };
/** `best`: the column of a comparison row to mark, named by the server only where the row can be ranked (one industry, up or down good, values differ). */
export type Row = { cells: Record<string, TCell>; group?: string; good?: Good; best?: string; /** shown only on "Detailed" */ detail?: boolean;
  /** the only row of its group: no group heading over it; `when` ("last 12 months") stands beside its name */ solo?: boolean; when?: string };
export type Table = { kind: "table"; sources?: string[]; title?: string; note?: Line; columns: Column[]; rows: Row[] };
export type Chart = { kind: "chart"; sources?: string[]; title: string; form: "bar" | "line"; unit: Unit; x: string[]; series: { name: string; values: (number | null)[]; loss?: boolean }[];
  source: string; note?: Line; marks?: number[]; /** each point's place on the time axis, in years from the first */ at?: number[]; /** a bar's series stand on each other */ stacked?: boolean };
export type Points = { kind: "points"; sources?: string[]; title: string; items: { claim: Line; meaning?: Line; source?: string; detail?: boolean; plain?: boolean }[] };   // `plain`: nothing drawn bold
export type Side = { title: string; points: Line[]; emptyWhy?: Line };
/** `claims`: true, every point opens with a short claim (bold); false, none is bold; unset, the page decides as one form for the whole block */
export type TwoSides = { kind: "twosides"; sources?: string[]; title?: string; left: Side; right: Side; claims?: boolean };
export type Definition = { kind: "definition"; sources?: string[]; term?: string; text: Line; formula?: Line; example?: Line; source?: string; /** "Detailed" only */ detail?: boolean };
/** One line saying a part of the answer is on a plan ("… is part of the Gold and Platinum plans"); no figure in it, just before the sources. */
export type Plan = { kind: "plan"; sources?: string[]; plan: "silver" | "gold" | "platinum"; text: Line };
export type Timeline = { kind: "timeline"; sources?: string[]; title?: string; items: { date: string; what: Line; why?: Line; source: string }[] };
export type Quote = { kind: "quote"; sources?: string[]; items: { text: string; speaker: string; source: string }[] };
export type Watch = { kind: "watch"; sources?: string[]; title?: string; items: { measure: Line; why?: Line; date?: string }[] };
export type Sources = { kind: "sources"; items: Source[] };
export type Followups = { kind: "followups"; items: string[] };
/** `sources`: the ids of all the sources a block rests on, in the list's order (none: FinLit's own explanation). */
export type Block = (Verdict | Scope | NotHold | HowToRead | KeyFigures | Bridge | Table | Chart | Points | TwoSides | Definition | Timeline | Quote | Watch | Sources | Followups | Plan) & { sources?: string[] };
export type AnswerDoc = { v: number; type: string; subject: { kind: string; id?: string; name?: string }; cells: Record<string, Cell>; sources: Map<string, Source>; blocks: Block[];
  /** names that lead to a FinLit page where they appear in a table cell or a sentence ("Oil India" → /stocks/OIL) */ links: Map<string, string> };
export type Checked = { doc: AnswerDoc | null; dropped: string[] };

// ---- words ----------------------------------------------------------------------------------------------------------------------------------
const WEB = /\b(?:https?:\/\/|www\.)\S+|\b(?:[a-z0-9-]+\.)+(?:com|in|org|net|gov\.in|co\.in)(?:\/\S*)?/gi;
const KEY = /^[a-z][a-z0-9_.]*$/;
const PH = /\{([a-z][a-z0-9_.]*)\}/g;
const str = (x: unknown, max = 1200): string => (typeof x === "string" ? x : "").slice(0, max);
const ISO = /\b((?:19|20)\d\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])\b/g;
// a figure kept with its unit at a line end; a date written "2026-09-25" read as "25 Sep 2026" (a date, not a figure: the audit's F5)
// and a date kept whole: "1 Feb 2026" never breaks between its parts (the coordinator, 27 Dec 2026)
const keepUnit = (t: string) => t.replace(/(\d) (crore|Cr|lakh|pp|bn|percentage)\b/g, "$1\u00a0$2").replace(ISO, (m) => dateText(m))
  .replace(/\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) ((?:19|20)\d{2})\b/g, "$1\u00a0$2\u00a0$3");
/** Words as drawn: one line, no web address (section 6), a figure kept with its unit at a line end. */
export const tidy = (t: string): string => keepUnit(t.replace(WEB, "").replace(/\(\s*\)/g, "").replace(/\s+([,.;:])/g, "$1").replace(/\s+/g, " ").trim());
export const wordCount = (t: string): number => (t.trim() ? t.trim().split(/\s+/).length : 0);

/** Text past its limit: whole sentences only, never a cut word or a sentence without its end; and never silently (the check records it). */
let onCut: ((s: string) => void) | null = null;
export function whole(x: unknown, max: number): string {
  const s = typeof x === "string" ? x : "";
  if (s.length <= max) return s;
  const head = s.slice(0, max + 1);
  const end = Math.max(...[...head.matchAll(/[.!?](?=\s|$)/g)].map((m) => m.index!));
  const kept = end > 0 ? s.slice(0, end + 1) : "";
  onCut?.(`text past its ${max} characters, kept to whole sentences: "…${s.slice(Math.max(0, max - 30), max)}…"`);
  return kept;
}
/** A string of the document as a line: "{np.now}" becomes a cell run. Null when it names a cell the document doesn't hold, or holds no words. */
export function lineOf(x: unknown, cells: Record<string, Cell>, max = 1200): Line | null {
  const s = whole(x, max);
  if (!s.trim()) return null;
  const out: Line = [];
  let at = 0;
  const text = (t: string) => { const v = keepUnit(t.replace(WEB, "").replace(/\s+/g, " ")); if (v) out.push({ t: v }); };
  for (const m of s.matchAll(PH)) {
    if (!cells[m[1]]) return null;                                   // a figure the document doesn't hold: never drawn as "{np.now}"
    text(s.slice(at, m.index));
    out.push({ cell: m[1] });
    at = m.index! + m[0].length;
  }
  text(s.slice(at));
  if (out.length && "t" in out[0]) out[0] = { t: out[0].t.trimStart() };
  if (out.length && "t" in out[out.length - 1]) out[out.length - 1] = { t: (out[out.length - 1] as { t: string }).t.trimEnd() };
  const kept = out.filter((r) => !("t" in r) || r.t);
  return kept.length ? kept : null;
}
/** A title or name of the document as text: "{op.low}" becomes that cell's display; null when it names a cell the document doesn't hold. */
export function textOf(x: unknown, cells: Record<string, Cell>, max = 200): string | null {
  const s = whole(x, max);
  let bad = false;
  const out = s.replace(PH, (_m, k: string) => { if (!cells[k]) { bad = true; return ""; } return cells[k].display; });
  return bad ? null : tidy(out);
}
/** The line as plain text, every cell as its display. */
export const lineText = (l: Line | undefined, cells: Record<string, Cell>): string =>
  tidy((l ?? []).map((r) => ("t" in r ? r.t : cells[r.cell]?.display ?? "")).join(""));
/** The sources a line's cells come from, once each, in order. */
export const lineSources = (l: Line | undefined, cells: Record<string, Cell>): string[] =>
  [...new Set((l ?? []).flatMap((r) => ("cell" in r && cells[r.cell] ? [cells[r.cell].source] : [])))];

/** A link FinLit may open: one of its own pages, or an https address (a filing); drawn as the source's name, never as the address. */
export function safeLink(x: unknown): string | undefined {
  if (typeof x !== "string") return undefined;
  const s = x.trim();
  if (/^\/[a-z0-9][\w\-./?=&#%~]*$/i.test(s) && !s.startsWith("//") && s.length <= 300) return s;
  try { const u = new URL(s); return u.protocol === "https:" && s.length <= 500 ? u.href : undefined; } catch { return undefined; }
}
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2027-01-16" as "16 Jan 2027" (a date, not a figure); anything else as written. */
export const dateText = (s: string): string => {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s.trim());
  return m && +m[2] >= 1 && +m[2] <= 12 ? `${+m[3]} ${MONTHS[+m[2] - 1]} ${m[1]}` : s.trim();
};

// ---- chart labels (the one place the page writes a figure: a chart's own value, for its marks and tooltip) ------------------------------------
const grp = (a: number, d: number) => new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }).format(a);
/** As written: as many decimals as the value has, up to two ("12", "8.5", "8.04"). */
const asIs = (a: number) => new Intl.NumberFormat("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 2 }).format(a);
/** A chart value in its unit, short ("20,700" under a "₹ crore" caption) or whole ("₹20,700 crore"), "loss of" below zero on a loss series. */
export function chartValue(v: number | null, unit: Unit, loss = false, whole = false): string {
  if (v == null) return "not held";
  const a = Math.abs(v);
  const n = unit === "inr_cr" ? grp(a, a < 100 ? 1 : 0) : unit === "inr" ? grp(a, 2) : unit === "pct" || unit === "pp" || unit === "x" ? grp(a, 1)
    : unit === "pct2" || unit === "pp2" || unit === "pts2" || unit === "x2" ? grp(a, 2) : unit === "num" || unit === "pctn" || unit === "ppn" ? asIs(a) : grp(a, 0);
  const body = unit === "inr_cr" ? (whole ? `₹${n}\u00a0crore` : n) : unit === "inr" || unit === "inr0" ? `₹${n}`
    : n + (unit === "pct" || unit === "pct2" || unit === "pctn" ? "%" : unit === "pp" || unit === "pp2" || unit === "ppn" ? "\u00a0pp" : unit === "x" || unit === "x2" ? "\u00a0times" : unit === "days" ? "\u00a0days" : "");
  return v < 0 ? (loss ? `loss of ${body}` : `−${body}`) : body;
}
export const UNIT_CAPTION: Record<Unit, string> = { inr_cr: "₹ crore", inr: "", pct: "%", pct2: "%", pp: "percentage points", pp2: "percentage points", pts2: "points", inr0: "", num: "", pctn: "%", ppn: "percentage points", x: "", x2: "", count: "", days: "days", text: "" };

// ---- the check ----------------------------------------------------------------------------------------------------------------------------
const UNITS: Unit[] = ["inr_cr", "inr", "pct", "pct2", "pp", "pp2", "pts2", "inr0", "num", "pctn", "ppn", "x", "x2", "count", "days", "text"];
const arr = (x: unknown): unknown[] => (Array.isArray(x) ? x : []);
const goodOf = (x: unknown): Good | undefined => (x === "up" || x === "down" || x === "none" ? x : undefined);
const rec = (x: unknown): Record<string, unknown> => (x && typeof x === "object" && !Array.isArray(x) ? x as Record<string, unknown> : {});

function checkCells(raw: unknown, sources: Map<string, Source>, why: (s: string) => void): Record<string, Cell> {
  const out: Record<string, Cell> = {};
  for (const [k, v] of Object.entries(rec(raw))) {
    const c = rec(v);
    const display = whole(c.display, 80).trim(), source = str(c.source, 40), period = str(c.period, 60).trim();
    if (!KEY.test(k) || !display || !period || !sources.has(source) || !UNITS.includes(c.unit as Unit) || !(typeof c.value === "number" || typeof c.value === "string")) {
      why(`cell ${k}: no display, period or source the list holds`);
      continue;                                                       // never a figure without its period and source
    }
    const d = rec(c.derived);
    out[k] = { value: c.value as number | string, unit: c.unit as Unit, period, basis: typeof c.basis === "string" ? c.basis : null, source, display,
      ...(whole(c.short, 60).trim() ? { short: whole(c.short, 60).trim() } : {}), ...(c.signed === true ? { signed: true } : {}), ...(c.loss === true ? { loss: true } : {}),
      ...(whole(d.formula, 200).trim() ? { derived: { formula: whole(d.formula, 200).trim(), op: str(d.op, 20), inputs: arr(d.inputs).map((i) => str(i, 60)).filter((i) => KEY.test(i)) } } : {}) };
  }
  return out;
}

function checkBlock(raw: unknown, cells: Record<string, Cell>, sources: Map<string, Source>, why: (s: string) => void): Block | null | undefined {
  const b = rec(raw), kind = str(b.kind, 20);
  const no = (s: string): null => { why(`${kind}: ${s}`); return null; };
  const L = (x: unknown, max?: number) => lineOf(x, cells, max);
  const opt = (x: unknown, max?: number) => (x == null ? undefined : L(x, max) ?? undefined);
  const src = (x: unknown) => (sources.has(str(x, 40)) ? str(x, 40) : undefined);
  // a title or name may hold a figure too ("between {op.low} and {op.high}"); one naming a cell the document lacks leaves the block out
  let badName = false;
  const TT = (x: unknown, max = 160): string => { if (x == null || x === "") return ""; const t = textOf(x, cells, max); if (t == null) { badName = true; return ""; } return t; };
  const res = ((): Block | null | undefined => {
    switch (kind) {
      case "verdict": {
        const text = L(b.text, 600);
        if (!text) return no("no words, or a figure the document doesn't hold");
        return wordCount(lineText(text, cells)) > 45 ? no("over 45 words") : { kind, text };
      }
      case "scope": case "nothold": { const text = L(b.text, 400); return text ? { kind, text } : no("no words"); }
      case "howtoread": {
        const text = L(b.text, 900);
        return text ? { kind, title: TT(b.title, 120) || undefined, text, source: src(b.source) } : no("no words");
      }
      case "keyfigures": {
        const items = arr(b.items).map((i) => {
          const r = rec(i), cell = str(r.cell, 60), change = str(r.change, 60), name = TT(r.name, 80);
          return name && cells[cell] ? { name, cell, change: cells[change] ? change : undefined, says: opt(r.says, 200), good: goodOf(r.good) } : null;
        }).filter((i): i is NonNullable<typeof i> => !!i);
        if (items.length < arr(b.items).length) why(`keyfigures: ${arr(b.items).length - items.length} figure(s) left out`);
      return items.length >= 2 && items.length <= 4 ? { kind, items } : no("2 to 4 figures, each a cell the document holds");
      }
      case "table": {
        const columns = arr(b.columns).map((c): Column | null => {
          const r = rec(c), type = str(r.type, 10) as Column["type"];
          return str(r.key, 40) && whole(r.label, 60).trim() && ["text", "money", "percent", "multiple", "number", "date"].includes(type) && Number.isInteger(r.priority)
            ? { key: str(r.key, 40), label: TT(r.label, 80) || whole(r.label, 60).trim(), type, unit: str(r.unit, 30).trim() || undefined, priority: r.priority as number,
            ...(str(r.changeOf, 40) ? { changeOf: str(r.changeOf, 40) } : {}) } : null;
        }).filter((c): c is Column => !!c);
        if (columns.length !== arr(b.columns).length || columns.length < 2 || columns.length > 5) return no("2 to 5 columns, each with a key, label, type and priority");
        const rows: Row[] = [];
        for (const r of arr(b.rows)) {
          const cs = rec(rec(r).cells), out: Record<string, TCell> = {};
          for (const col of columns) {
            const c = rec(cs[col.key]);
            if (str(c.cell, 60)) { if (!cells[str(c.cell, 60)]) return no(`a row names cell ${str(c.cell, 60)}, which the document doesn't hold`); out[col.key] = { cell: str(c.cell, 60) }; }
            else if (str(c.text, 400).trim()) { const t = L(c.text, 400); if (!t) return no("a cell's words name a figure the document doesn't hold"); out[col.key] = { text: t }; }
            else if (whole(c.blank, 40).trim()) out[col.key] = { blank: whole(c.blank, 40).trim() };
          }
          const first = out[columns[0].key];
          if (!first || "blank" in first) return no("a row with no name");
          const rr = rec(r);
          const best = str(rr.best, 40);
          rows.push({ cells: out, ...(str(rr.group, 80).trim() ? { group: TT(rr.group, 120) } : {}), ...(goodOf(rr.good) ? { good: goodOf(rr.good) } : {}),
            ...(best && columns.some((c, j) => j > 0 && c.key === best) && out[best] && !("blank" in out[best]) ? { best } : {}), ...(rr.detail === true ? { detail: true } : {}),
            ...(rr.solo === true ? { solo: true } : {}), ...(TT(rr.when, 60) ? { when: TT(rr.when, 60) } : {}) });
        }
        if (rows.length < 2 || rows.length > 10) return no("2 to 10 rows");
        if (badName) return no("a title or name names a figure the document doesn't hold");
        return { kind, title: TT(b.title, 140) || undefined, note: opt(b.note, 500), columns, rows };
      }
      case "bridge": {
        const part = (x: unknown) => { const r = rec(x), name = TT(r.name, 100), cell = str(r.cell, 60); return name && cells[cell] && typeof cells[cell].value === "number" ? { name, cell } : null; };
        const items = arr(b.items).map(part).filter((i): i is NonNullable<typeof i> => !!i), total = part(b.total), title = TT(b.title, 160);
        if (!title || !total || items.length < 2 || items.length > 9 || items.length !== arr(b.items).length) return no("a title, 2 to 9 parts and a total, each a figure the document holds");
        return { kind, title, items, total, note: opt(b.note, 500) };
      }
      case "chart": {
        const x = arr(b.x).map((p) => whole(p, 60).trim());
        const series = arr(b.series).slice(0, 3).map((s) => {
          const r = rec(s);
          return { name: TT(r.name, 80), values: arr(r.values).map((v) => (typeof v === "number" && Number.isFinite(v) ? v : null)), ...(r.loss === true ? { loss: true } : {}) };
        }).filter((s) => s.name && s.values.length === x.length && s.values.some((v) => v != null));
        const title = TT(b.title, 160), source = src(b.source);
        if (x.length < 3 || x.some((p) => !p)) return no("fewer than 3 points");
        if (!series.length || !title || !source || !UNITS.includes(b.unit as Unit)) return no("no series, title, unit or source the list holds");
        const marks = arr(b.marks).filter((i): i is number => Number.isInteger(i) && (i as number) >= 0 && (i as number) < x.length);
        // `at`: each point's place in years from the first, rising; otherwise the points stand evenly
        const at = arr(b.at).filter((v): v is number => typeof v === "number" && Number.isFinite(v) && v >= 0);
        const atOk = at.length === x.length && at.every((v, i) => i === 0 || v > at[i - 1]);
        return { kind, title, form: b.form === "line" ? "line" : "bar", unit: b.unit as Unit, x, series, source, note: opt(b.note, 500), ...(marks.length ? { marks } : {}),
          ...(atOk ? { at } : {}), ...(b.stacked === true && b.form !== "line" ? { stacked: true } : {}) };
      }
      case "points": {
        const items = arr(b.items).map((i) => { const r = rec(i), claim = L(r.claim, 300); return claim ? { claim, meaning: opt(r.meaning, 300), source: src(r.source), ...(r.detail === true ? { detail: true } : {}), ...(r.plain === true ? { plain: true } : {}) } : null; })
        .filter((i): i is NonNullable<typeof i> => !!i);
      if (items.length < arr(b.items).length) why(`points: ${arr(b.items).length - items.length} point(s) left out`);
        const title = TT(b.title, 160);
        return title && items.length >= 2 && items.length <= 5 ? { kind, title, items } : no("a title and 2 to 5 points");
      }
      case "twosides": {
        const side = (x: unknown): Side | null => {
          const r = rec(x), title = TT(r.title, 80);
          const points = arr(r.points).map((p) => L(p, 400)).filter((p): p is Line => !!p);
          const emptyWhy = opt(r.emptyWhy, 300);
          if (!title || points.length > 4 || points.length !== arr(r.points).length) return null;
          return points.length >= 1 || emptyWhy ? { title, points, emptyWhy } : null;      // a side with points, or an empty side that says why (the contract: one point is enough)
        };
        const left = side(b.left), right = side(b.right);
        return left && right && !badName ? { kind, title: TT(b.title, 140) || undefined, left, right, ...(typeof b.claims === "boolean" ? { claims: b.claims } : {}) } : no("each side needs 1 to 4 points, or says why it has none");
      }
      case "definition": {
        const text = L(b.text, 900);
        if (!text) return no("no words");
        const d: Definition = { kind, term: TT(b.term, 80) || undefined, text, formula: opt(b.formula, 200), example: opt(b.example, 600), source: src(b.source),
          ...(b.detail === true ? { detail: true } : {}) };
        return wordCount([d.text, d.formula, d.example].map((l) => lineText(l, cells)).join(" ")) > 120 ? no("over 120 words") : d;
      }
      case "timeline": {
        const items = arr(b.items).map((i) => {
          const r = rec(i), what = L(r.what, 300), source = src(r.source), date = TT(r.date, 40);
          return what && source && date ? { date: dateText(date), what, why: opt(r.why, 300), source } : null;
        }).filter((i): i is NonNullable<typeof i> => !!i);
        if (items.length < arr(b.items).length) why(`timeline: ${arr(b.items).length - items.length} event(s) left out`);
        return items.length >= 2 && items.length <= 6 ? { kind, title: TT(b.title, 140) || undefined, items } : no("2 to 6 dated events, each with its source");
      }
      case "quote": {
        const items = arr(b.items).map((i) => { const r = rec(i), source = src(r.source), text = TT(r.text, 600), speaker = TT(r.speaker, 120); return text && speaker && source
          ? { text, speaker, source } : null; }).filter((i): i is NonNullable<typeof i> => !!i);
        if (items.length < arr(b.items).length) why(`quote: ${arr(b.items).length - items.length} quote(s) left out`);
        return items.length >= 1 && items.length <= 3 ? { kind, items } : no("a quote needs its words, speaker and source");
      }
      case "watch": {
        const items = arr(b.items).map((i) => { const r = rec(i), measure = L(r.measure, 300); return measure ? { measure, why: opt(r.why, 300), date: whole(r.date, 30).trim() ? dateText(whole(r.date, 30)) : undefined } : null; })
          .filter((i): i is NonNullable<typeof i> => !!i)
        .filter((i) => { const bad = priceLevel(lineText(i.measure, cells) + " " + lineText(i.why, cells)); if (bad) why(`watch: a price level left out ("${lineText(i.measure, cells).slice(0, 60)}")`); return !bad; });
        return items.length >= 1 && items.length <= 3 ? { kind, title: TT(b.title, 140) || undefined, items } : no("1 to 3 measures to watch");
      }
      case "sources": return sources.size ? { kind, items: [...sources.values()] } : no("no sources");
      case "followups": {
        const all = arr(b.items).map((i) => TT(rec(i).text, 200)).filter(Boolean);
      const items = [...new Set(all)].slice(0, 3);
      if (items.length < arr(b.items).length) why(`followups: ${arr(b.items).length - items.length} question(s) left out`);
        return items.length >= 2 ? { kind, items } : no("fewer than 2 questions");
      }
      case "plan": {
        const text = L(b.text, 300);
        if (!text || (b.plan !== "silver" && b.plan !== "gold" && b.plan !== "platinum")) return no("a plan line needs its plan and words");
        if (text.some((r) => "cell" in r)) return no("a plan line holds no figure");
        return { kind, plan: b.plan, text };
      }
      // a kind this page doesn't know: drawn as nothing, by the contract, but never silently (the guard test and the drawn check name it)
      default: why(`${kind || "a block"}: a kind this page doesn't draw`); return undefined;
    }
  })();
  if (res && badName) return no("a title or name names a figure the document doesn't hold");
  // the block's own list of sources, kept in the list's order (the contract: draw its small numbers from this)
  if (res && Array.isArray(b.sources)) { const ids = arr(b.sources).map((x) => str(x, 40)).filter((x) => sources.has(x)); return { ...res, sources: [...new Set(ids)] }; }
  return res;
}

/** The document as the page may draw it, or null (then the answer's text is drawn as before), with the reasons for each part left out. */
export function checkDoc(raw: unknown): Checked {
  const dropped: string[] = [];
  onCut = (t) => dropped.push(t);                                       // a text cut to whole sentences is told, never silent
  try { return checkAll(raw, dropped); } finally { onCut = null; }
}
function checkAll(raw: unknown, dropped: string[]): Checked {
  const why = (s: string) => dropped.push(s);
  const d = rec(raw);
  if (d.v !== DOC_VERSION || !Array.isArray(d.blocks)) return { doc: null, dropped: ["not a version-1 document"] };
  const srcBlock = rec(d.blocks.find((b) => rec(b).kind === "sources"));
  const sources = new Map<string, Source>();
  for (const s of arr(srcBlock.items)) {
    const r = rec(s), id = str(r.id, 40), name = tidy(whole(r.name, 200));
    if (!id || !name || sources.has(id)) { why("a source without its id or name"); continue; }
    const link = safeLink(r.link);
    if (!link) why(`source ${id}: no link FinLit may open`);
    sources.set(id, { id, n: sources.size + 1, name, date: whole(r.date, 30).trim() ? dateText(whole(r.date, 30)) : undefined, page: Number.isInteger(r.page) ? r.page as number : undefined, link });
  }
  const cells = checkCells(d.cells, sources, why);
  // every "{cell id}" anywhere in the blocks must name a cell the document holds; one that doesn't, and the document is not drawn at all
  const missing = [...new Set([...JSON.stringify(d.blocks).matchAll(PH)].map((m) => m[1]).filter((k) => !cells[k]))];
  if (missing.length) return { doc: null, dropped: [...dropped, `words name figures the document doesn't hold: ${missing.slice(0, 5).join(", ")}`] };
  for (const s of sources.values()) s.name = textOf(s.name, cells, 300) ?? s.name;
  const blocks: Block[] = [];
  for (const raw of d.blocks.slice(0, 24)) {
    const b = checkBlock(raw, cells, sources, why);
    if (!b) continue;
    if (["verdict", "scope", "sources", "keyfigures", "followups", "plan"].includes(b.kind) && blocks.some((x) => x.kind === b.kind)) { why(`${b.kind}: twice`); continue; }
    blocks.push(b);
  }
  if (blocks[0]?.kind !== "verdict") return { doc: null, dropped: [...dropped, "the verdict is not first"] };
  const subject = rec(d.subject);
  const links = new Map<string, string>();
  for (const [name, to] of Object.entries(rec(d.links))) { const l = safeLink(to); if (l?.startsWith("/") && name.trim().length >= 3) links.set(name.trim(), l); }
  return { doc: { v: DOC_VERSION, type: str(d.type, 20) || "answer", subject: { kind: str(subject.kind, 20), id: str(subject.id, 40) || undefined, name: str(subject.name, 80) || undefined },
    cells, sources, blocks, links }, dropped };
}

/** Which columns a narrow answer keeps: the name, then figure columns by priority (lowest number first) up to `figures`, and the text columns
 *  after the first ("What it means"), drawn full width under the row. */
export function phoneColumns(t: Table, figures: number): { keep: Column[]; under: Column[] } {
  const [name, ...rest] = t.columns;
  const figs = rest.filter((c) => c.type !== "text").sort((a, b) => a.priority - b.priority).slice(0, figures);
  return { keep: [name, ...rest.filter((c) => figs.includes(c))], under: rest.filter((c) => c.type === "text") };
}
/** A period's label ("FY24", "Q2 FY27", "Jul–Sep 2026", "Sep 2025", "2024-25", "H1 FY26", "TTM"): a row of a table over time. */
export const periodLabel = (t: string): boolean => periodRe.test(t.trim().replace(/\s(?:quarter|half|year)$/i, ""));
const periodRe =
  /^(?:(?:Q[1-4]|H[12]|9M)\s?)?FY\s?'?\d{2}(?:\d{2})?(?:[–-]\d{2,4})?$|^(?:(?:\d{1,2}\s)?[A-Z][a-z]{2,8}(?:[–-][A-Z][a-z]{2,8})?\s)?(?:19|20)\d{2}(?:[–-]\d{2,4})?$|^(?:TTM|LTM|last 12 months)$|^(?:year|month|quarter) \d{1,2}$/i;
/** A period's year, for order: "FY24" → 2024, "Sep 2025" → 2025.75; NaN when none is read. */
export const periodYear = (t: string): number => {
  const fy = /FY\s?'?(\d{2,4})/i.exec(t); if (fy) return (fy[1].length === 2 ? 2000 + Number(fy[1]) : Number(fy[1])) + (/^Q([1-4])/i.exec(t.trim()) ? Number(/^Q([1-4])/i.exec(t.trim())![1]) / 4 - 1 : 0);
  const y = /((?:19|20)\d{2})/.exec(t); if (!y) return NaN;
  const m = /\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*(?:\s(?:19|20)\d{2}|\s*$|\s(?:quarter|half|year))/i.exec(t) ?? /[–-](Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/i.exec(t);
  return Number(y[1]) + (m ? "janfebmaraprmayjunjulaugsepoctnovdec".indexOf(m[1].toLowerCase()) / 36 : 0);
};
/** The rows of a table over time: a table whose every row is named by a period. Such a table keeps up to eight periods on Auto (a missing year
 *  breaks the reading); others, six. `unit` says what "n earlier …" counts. */
export function periodRows(names: string[]): { cap: number; unit: string } {
  const all = names.length > 0 && names.every(periodLabel);
  if (!all) return { cap: 6, unit: "rows" };
  return { cap: 8, unit: names.every((n) => /^FY|^(?:19|20)\d{2}(?:[–-]\d{2,4})?$/i.test(n.trim())) ? "years" : names.every((n) => /^Q[1-4]|^[A-Z][a-z]{2,8}[–-]/.test(n.trim())) ? "quarters" : "periods" };
}
/** A table of words only (no figure column): it stacks on a phone. */
export const wordsOnly = (t: Table) => t.columns.every((c) => c.type === "text" || c.type === "date");

/** The document as plain text, for copy, share and history (the server's own text is what the graders read). */
export function docText(doc: AnswerDoc): string {
  const c = doc.cells, T = (l?: Line) => lineText(l, c);
  const cellT = (x: TCell | undefined) => (!x ? "" : "cell" in x ? c[x.cell].display : "text" in x ? T(x.text) : x.blank);
  const out: string[] = [];
  for (const b of doc.blocks) {
    switch (b.kind) {
      case "verdict": case "scope": case "nothold": out.push(T(b.text)); break;
      case "howtoread": out.push([b.title, T(b.text)].filter(Boolean).join("\n")); break;
      case "plan": out.push(T(b.text)); break;
      case "bridge": out.push([b.title, ...b.items.map((i) => `${i.name}: ${c[i.cell].display}`), `${b.total.name}: ${c[b.total.cell].display}`].join("\n")); break;
      case "keyfigures": out.push(b.items.map((i) => `${i.name}: ${c[i.cell].display}${i.change ? ` (${c[i.change].display})` : ""}${i.says ? `, ${T(i.says)}` : ""}`).join("\n")); break;
      case "table": out.push([b.title, b.columns.map((x) => x.label).join(" | "), ...b.rows.map((r) => b.columns.map((x) => cellT(r.cells[x.key])).join(" | ")), T(b.note)].filter(Boolean).join("\n")); break;
      case "chart": out.push([b.title, ...b.series.map((s) => `${s.name}: ${b.x.map((p, i) => `${p} ${chartValue(s.values[i], b.unit, s.loss, true)}`).join(", ")}`), T(b.note)].filter(Boolean).join("\n")); break;
      case "points": out.push([b.title, ...b.items.map((i) => `- ${T(i.claim)}${i.meaning ? ` ${T(i.meaning)}` : ""}`)].join("\n")); break;
      case "twosides": out.push([b.left, b.right].map((s) => [s.title, ...s.points.map((p) => `- ${T(p)}`), T(s.emptyWhy)].filter(Boolean).join("\n")).join("\n\n")); break;
      case "definition": out.push([b.term, T(b.text), T(b.formula), b.example && `Example: ${T(b.example)}`].filter(Boolean).join("\n")); break;
      case "timeline": out.push([b.title, ...b.items.map((i) => `${i.date}: ${T(i.what)}${i.why ? ` ${T(i.why)}` : ""}`)].filter(Boolean).join("\n")); break;
      case "quote": out.push(b.items.map((q) => `"${q.text}" (${q.speaker})`).join("\n")); break;
      case "watch": out.push([b.title || "What to watch", ...b.items.map((i) => `- ${T(i.measure)}${i.date ? ` (${i.date})` : ""}${i.why ? ` ${T(i.why)}` : ""}`)].join("\n")); break;
      case "sources": out.push(["Sources", ...b.items.map((s) => `${s.n}. ${s.name}${s.date ? `, ${s.date}` : ""}${s.page ? `, p.${s.page}` : ""}`)].join("\n")); break;
      default: break;
    }
  }
  return out.filter(Boolean).join("\n\n");
}

/** The colour a change wears: only where the row or tile says which way is good, and only for a change that carries its sign ("+6.2%",
 *  "−26.4%"); a change in words ("loss wider by ₹451 crore") and "none" stay plain. Colour is never the only carrier: the sign and words say it. */
export function toneOf(c: Cell | undefined, good: Good | undefined): "good" | "bad" | "" {
  if (!c || !good || good === "none") return "";
  const m = /^\s*([+−-])\s*[\d₹]/.exec(c.display);
  if (!m) return "";
  return (m[1] === "+") === (good === "up") ? "good" : "bad";
}

/** The column of a comparison row to mark as best: the server names it (`best`) only where the row can be ranked; the page computes nothing. */
export const bestOf = (row: Row): string | undefined => row.best;

/** A price level or target, which "what to watch" never names: a price target, a price level, or a rupee figure per share or beside a price word.
 *  An amount of money ("an order inflow of ₹1.48 lakh crore", "₹533 crore") is not one. */
export function priceLevel(t: string): boolean {
  if (/\b(?:target price|price target|price level|support level|resistance level)\b/i.test(t)) return true;
  for (const m of t.matchAll(/₹\s?[\d,]+(?:\.\d+)?(?!\s*(?:\u00a0|\s)?(?:crore|cr\b|lakh|bn|billion|million|thousand|k\b))/gi)) {
    const near = t.slice(Math.max(0, m.index! - 40), m.index! + m[0].length + 30);
    if (/\b(?:price|share|stock|trades?|level|per share|close[sd]?)\b/i.test(near)) return true;
  }
  return false;
}
