// FinLit AI's answer presentation system (docs/finlit-ai/ANSWER-PRESENTATION.md, 27 Dec 2026): an answer is a document of typed blocks. The server
// fills every figure, table and chart from what FinLit read (ask/answerdoc.py); this file checks the same contract again on the page, so nothing
// invalid is drawn: a block that breaks its limits is left out, and a document without its verdict first is not drawn at all (the answer's
// plain text stays, as before). It also formats every figure the one way (section 6): Indian grouping, ₹ crore, one decimal for percentages,
// the same decimals down a column, a loss says "loss", and a change carries its sign whatever its colour. Pure: tested.

export const DOC_VERSION = 1;

export type Unit = "inr_cr" | "inr" | "pct" | "pp" | "x" | "num";
/** Which way is good for a measure: profit "up", costs and bad loans "down", most others "none" (never painted). */
export type Good = "up" | "down" | "none";
export type Fig = { v: number | null; unit: Unit; period: string; src: number[]; loss?: boolean };
export type Source = { n: number; name: string; date?: string; page?: string; link?: string };

export type ColType = "text" | "money" | "percent" | "multiple" | "number" | "change" | "date";
export type Col = { head: string; type: ColType; unit?: Unit; priority?: 1 | 2 | 3; good?: Good; loss?: boolean };
export type Cell = { t?: string; v?: number | null; src?: number[]; /** a row whose measure has its own unit ("EPS (₹)" in a ₹ crore column) */ unit?: Unit; /** a profit-type figure: below zero it reads "loss" */ loss?: boolean };

export type Verdict = { kind: "verdict"; text: string; src?: number[] };
export type Scope = { kind: "scope"; company?: string; period?: string; basis?: string; asOf?: string; method?: string };
export type Tile = { name: string; fig: Fig; change?: { v: number; unit: "pct" | "pp"; vs: string }; good?: Good; says?: string };
export type KeyFigures = { kind: "keyfigures"; tiles: Tile[] };
export type Table = { kind: "table"; title?: string; cols: Col[]; rows: Cell[][]; src?: number[]; period?: string };
export type ChartBlock = { kind: "chart"; title: string; type: "bar" | "line"; unit: Unit; x: string[]; series: { name: string; values: (number | null)[] }[]; src: number[] };
export type Point = { claim: string; fig?: Fig; means?: string; src?: number[] };
export type Points = { kind: "points"; head: string; items: Point[] };
export type Side = { head: string; items: { text: string; src?: number[] }[]; empty?: string };
export type TwoSides = { kind: "twosides"; left: Side; right: Side };
export type Definition = { kind: "definition"; term: string; text: string; formula?: string; example?: { text: string; madeUp: true } };
export type Timeline = { kind: "timeline"; items: { date: string; what: string; why?: string; src?: number[] }[] };
export type Quote = { kind: "quote"; text: string; speaker: string; doc: string; date: string; page?: string; src?: number[] };
export type HowToRead = { kind: "howtoread"; text: string; src?: number[] };
export type Watch = { kind: "watch"; items: { measure: string; when?: string; why?: string }[] };
export type NotHold = { kind: "nothold"; text: string; where?: string };
export type Sources = { kind: "sources"; items: Source[] };
export type Followups = { kind: "followups"; items: string[] };
export type Steps = { kind: "steps"; items: { text: string; to?: string; label?: string }[] };

export type Block = Verdict | Scope | KeyFigures | Table | ChartBlock | Points | TwoSides | Definition | Timeline | Quote | HowToRead | Watch | NotHold
  | Sources | Followups | Steps;
export type AnswerDoc = { v: number; type: string; blocks: Block[] };
export type Checked = { doc: AnswerDoc | null; dropped: string[] };

// ---- text ---------------------------------------------------------------------------------------------------------------------------------
const WEB = /\b(?:https?:\/\/|www\.)\S+|\b(?:[a-z0-9-]+\.)+(?:com|in|org|net|gov\.in|co\.in)(?:\/\S*)?/gi;
/** A line of the answer as drawn: one line, no web address (section 6), never cut. */
export const clean = (x: unknown, max = 600): string => {
  if (typeof x !== "string") return "";
  const t = x.replace(WEB, "").replace(/\(\s*\)/g, "").replace(/\s+([,.;:])/g, "$1").replace(/\s+/g, " ").trim()
    .replace(/(\d) (Cr|crore|lakh|pp|bn)\b/g, "$1\u00a0$2");          // a figure and its unit never part at a line end
  return t.length > max ? "" : t;                                   // too long is a contract error, never cut with "…"
};
export const words = (t: string): number => (t.trim() ? t.trim().split(/\s+/).length : 0);
const sentences = (t: string): number => (t.match(/[.!?](?:\s|$)/g) || []).length || (t.trim() ? 1 : 0);
const isNum = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const srcs = (x: unknown, max: number): number[] => (Array.isArray(x) ? x.filter((n): n is number => Number.isInteger(n) && n >= 1 && n <= max) : []);
/** Only words? A claim that is only a figure ("₹1,630 Cr") is not a point. */
const onlyFigure = (t: string) => !/[A-Za-z]{3,}/.test(t.replace(/\b(?:Cr|cr|crore|lakh|bn|pp)\b/g, ""));

/** A link FinLit may open: one of its own pages, or an https filing address (drawn as "Open", never as the address). */
export function safeLink(x: unknown): string | undefined {
  if (typeof x !== "string") return undefined;
  const s = x.trim();
  if (/^\/[a-z0-9][\w\-./?=&#%]*$/i.test(s) && !s.startsWith("//") && s.length <= 300) return s;
  try { const u = new URL(s); return u.protocol === "https:" && s.length <= 500 ? u.href : undefined; } catch { return undefined; }
}

// ---- figures ------------------------------------------------------------------------------------------------------------------------------
const MINUS = "−";
const group = (a: number, d: number) => new Intl.NumberFormat("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }).format(a);
const natural = (v: number) => { const s = String(Math.abs(v)); const i = s.indexOf("."); return i < 0 ? 0 : Math.min(2, s.length - i - 1); };
/** Decimals for a set of figures in one unit: percent and multiples one, pp one, money as written (0 to 2), the same for all of them. */
export function decimalsFor(values: (number | null | undefined)[], unit: Unit): number {
  if (unit === "pct" || unit === "pp" || unit === "x") return 1;
  const vs = values.filter(isNum);
  if (!vs.length) return 0;
  if (unit === "inr_cr" && vs.every((v) => Math.abs(v) >= 100)) return 0;
  if (unit === "inr") return 2;                                                      // a per-share or price figure: ₹7.70 and ₹7.00, never ₹7.7 or ₹7
  return Math.max(...vs.map(natural));
}
/** A figure in its unit: "₹1,630 Cr", "₹7.70", "2.8%", "12.4×", "+0.2 pp"; a loss ("loss": profit-type figures) reads "₹120 Cr loss". */
export function fmt(v: number | null | undefined, unit: Unit, d?: number, o: { loss?: boolean; signed?: boolean } = {}): string {
  if (!isNum(v)) return "not held";
  const dd = d ?? decimalsFor([v], unit), a = Math.abs(v);
  const sign = v < 0 ? MINUS : o.signed && v > 0 ? "+" : "";
  if (o.loss && v < 0 && (unit === "inr_cr" || unit === "inr")) return `${unit === "inr_cr" ? `₹${group(a, dd)}\u00a0Cr` : `₹${group(a, dd)}`}\u00a0loss`;
  switch (unit) {
    case "inr_cr": return `${sign}₹${group(a, dd)}\u00a0Cr`;
    case "inr": return `${sign}₹${group(a, dd)}`;
    case "pct": return `${sign}${group(a, dd)}%`;
    case "pp": return `${sign}${group(a, dd)}\u00a0pp`;
    case "x": return `${sign}${group(a, dd)}×`;
    default: return `${sign}${group(a, dd)}`;
  }
}
/** The colour a change wears: only where up is good or bad for the measure; "none" stays plain (section 6). */
export function tone(v: number | null | undefined, good: Good | undefined): "good" | "bad" | "" {
  if (!isNum(v) || v === 0 || !good || good === "none") return "";
  return (v > 0) === (good === "up") ? "good" : "bad";
}
const UNITS: Unit[] = ["inr_cr", "inr", "pct", "pp", "x", "num"];
const colUnit = (c: Col): Unit => c.unit ?? (c.type === "money" ? "inr_cr" : c.type === "percent" || c.type === "change" ? "pct" : c.type === "multiple" ? "x" : "num");
export const numericCol = (c: Col) => c.type !== "text" && c.type !== "date";
const cellUnit = (c: Col, cell: Cell | undefined): Unit => (c.type !== "change" && cell?.unit) || colUnit(c);
/** Each column's decimals, worked out once for every figure of the column in the same unit (a ₹ crore column with an EPS row: ₹5,450 Cr and ₹7.70). */
export const colDecimals = (t: Table): Record<Unit, number>[] => t.cols.map((c, j) => {
  const out = {} as Record<Unit, number>;
  if (!numericCol(c)) return out;
  for (const u of UNITS) { const vs = t.rows.filter((r) => cellUnit(c, r[j]) === u).map((r) => r[j]?.v); if (vs.length) out[u] = decimalsFor(vs, u); }
  return out;
});
export const cellText = (t: Table, i: number, j: number, d: Record<Unit, number>[]): string => {
  const c = t.cols[j], cell = t.rows[i][j];
  if (!numericCol(c)) return cell.t ?? "";
  if (!isNum(cell.v)) return cell.t || "—";
  const u = cellUnit(c, cell);
  return fmt(cell.v, u, d[j][u], { loss: cell.loss ?? c.loss, signed: c.type === "change" });
};
export { colUnit };

// ---- the check ----------------------------------------------------------------------------------------------------------------------------
const FIGURE_KINDS = new Set(["keyfigures", "table", "chart"]);
const fig = (x: unknown, nSrc: number): Fig | null => {
  const f = x as Partial<Fig> | null;
  if (!f || !UNITS.includes(f.unit as Unit) || !(isNum(f.v) || f.v === null)) return null;
  const period = clean(f.period, 60), src = srcs(f.src, nSrc);
  return period && src.length ? { v: f.v ?? null, unit: f.unit as Unit, period, src, ...(f.loss ? { loss: true } : {}) } : null;   // never a figure without its period and source
};
const good = (x: unknown): Good | undefined => (x === "up" || x === "down" || x === "none" ? x : undefined);

function checkBlock(raw: unknown, nSrc: number, why: (s: string) => void): Block | null {
  const b = raw as Record<string, unknown> | null;
  const kind = b && typeof b.kind === "string" ? b.kind : "";
  const no = (s: string): null => { why(`${kind || "?"}: ${s}`); return null; };
  if (!b) return no("not a block");
  switch (kind) {
    case "verdict": {
      const text = clean(b.text, 400);
      if (!text) return no("no text");
      if (words(text) > 45) return no("over 45 words");
      return { kind, text, src: srcs(b.src, nSrc) };
    }
    case "scope": {
      const s: Scope = { kind, company: clean(b.company, 80) || undefined, period: clean(b.period, 60) || undefined, basis: clean(b.basis, 40) || undefined,
        asOf: clean(b.asOf, 30) || undefined, method: clean(b.method, 200) || undefined };
      return s.company || s.period || s.basis || s.asOf || s.method ? s : no("empty");
    }
    case "keyfigures": {
      const tiles: Tile[] = [];
      for (const t of Array.isArray(b.tiles) ? b.tiles : []) {
        const r = t as Record<string, unknown>, f = fig(r?.fig, nSrc), name = clean(r?.name, 40);
        if (!f || !name) { why("keyfigures: a tile without its name, period or source"); continue; }
        const ch = r.change as { v?: unknown; unit?: unknown; vs?: unknown } | undefined;
        tiles.push({ name, fig: f, good: good(r.good), says: clean(r.says, 120) || undefined,
          ...(ch && isNum(ch.v) && (ch.unit === "pct" || ch.unit === "pp") && clean(ch.vs, 40) ? { change: { v: ch.v, unit: ch.unit, vs: clean(ch.vs, 40) } } : {}) });
      }
      if (tiles.length < 2) return no("fewer than 2 tiles");
      return { kind, tiles: tiles.slice(0, 4) };
    }
    case "table": {
      const cols: Col[] = (Array.isArray(b.cols) ? b.cols : []).map((c) => {
        const r = c as Record<string, unknown>;
        const type = (["text", "money", "percent", "multiple", "number", "change", "date"] as ColType[]).includes(r?.type as ColType) ? r.type as ColType : null;
        const head = clean(r?.head, 60);
        return type && head ? { head, type, unit: UNITS.includes(r.unit as Unit) ? r.unit as Unit : undefined, good: good(r.good), loss: r.loss === true,
          priority: r.priority === 2 || r.priority === 3 ? r.priority : 1 } as Col : null;
      }).filter((c): c is Col => !!c);
      if (cols.length !== (Array.isArray(b.cols) ? b.cols.length : -1) || cols.length < 2 || cols.length > 5) return no("2 to 5 columns, each with a head and a type");
      const rows: Cell[][] = [];
      for (const r of Array.isArray(b.rows) ? b.rows : []) {
        if (!Array.isArray(r) || r.length !== cols.length) return no("a row of the wrong width");
        rows.push(r.map((c, j) => {
          const x = (c ?? {}) as Record<string, unknown>;
          return numericCol(cols[j]) ? { v: isNum(x.v) ? x.v : null, t: clean(x.t, 40) || undefined, src: srcs(x.src, nSrc), unit: UNITS.includes(x.unit as Unit) ? x.unit as Unit : undefined, ...(x.loss === true ? { loss: true } : {}) }
            : { t: clean(x.t, 240) };
        }));
      }
      if (rows.length < 2 || rows.length > 10) return no("2 to 10 rows");
      const src = srcs(b.src, nSrc), period = clean(b.period, 60) || undefined;
      const hasFig = rows.some((r) => r.some((c, j) => numericCol(cols[j]) && isNum(c.v)));
      if (hasFig && !src.length && rows.some((r) => r.some((c, j) => numericCol(cols[j]) && isNum(c.v) && !c.src?.length))) return no("a figure with no source");
      if (rows.some((r) => !r[0].t && !isNum(r[0].v))) return no("a row with no name");
      return { kind, title: clean(b.title, 120) || undefined, cols, rows, src, period };
    }
    case "chart": {
      const x = (Array.isArray(b.x) ? b.x : []).map((p) => clean(p, 24));
      const series = (Array.isArray(b.series) ? b.series : []).slice(0, 3).map((s) => {
        const r = s as { name?: unknown; values?: unknown };
        return { name: clean(r?.name, 40), values: (Array.isArray(r?.values) ? r.values : []).map((v) => (isNum(v) ? v : null)) };
      }).filter((s) => s.name && s.values.length === x.length && s.values.filter((v) => v != null).length >= 3);
      const title = clean(b.title, 120), src = srcs(b.src, nSrc);
      if (x.length < 3 || x.some((p) => !p)) return no("fewer than 3 points");
      if (!series.length || !title || !src.length || !UNITS.includes(b.unit as Unit)) return no("no series, title, unit or source");
      return { kind, title, type: b.type === "line" ? "line" : "bar", unit: b.unit as Unit, x, series, src };
    }
    case "points": {
      const head = clean(b.head, 120);
      const items: Point[] = (Array.isArray(b.items) ? b.items : []).map((p) => {
        const r = p as Record<string, unknown>, claim = clean(r?.claim, 300);
        return claim && !onlyFigure(claim) ? { claim, fig: fig(r.fig, nSrc) ?? undefined, means: clean(r.means, 300) || undefined, src: srcs(r.src, nSrc) } : null;
      }).filter((p): p is NonNullable<typeof p> => !!p);
      if (!head || items.length < 2) return no("a heading and 2 to 5 points");
      return { kind, head, items: items.slice(0, 5) };
    }
    case "twosides": {
      const side = (x: unknown): Side | null => {
        const r = x as Record<string, unknown> | null, head = clean(r?.head, 60);
        const items = (Array.isArray(r?.items) ? r!.items as unknown[] : []).map((i) => ({ text: clean((i as Record<string, unknown>)?.text, 300), src: srcs((i as Record<string, unknown>)?.src, nSrc) }))
          .filter((i) => i.text).slice(0, 4);
        const empty = clean(r?.empty, 200);
        return head && (items.length >= 2 || (items.length === 0 && empty) || (items.length === 1 && empty)) ? { head, items, empty: items.length < 2 ? empty : undefined } : null;
      };
      const left = side(b.left), right = side(b.right);
      return left && right ? { kind, left, right } : no("each side needs 2 to 4 points, or says why it is empty");
    }
    case "definition": {
      const term = clean(b.term, 60), text = clean(b.text, 900), formula = clean(b.formula, 200) || undefined;
      const ex = b.example as { text?: unknown; madeUp?: unknown } | undefined;
      const example = ex && ex.madeUp === true && clean(ex.text, 500) ? { text: clean(ex.text, 500), madeUp: true as const } : undefined;
      if (!term || !text) return no("no term or text");
      if (words([text, formula ?? "", example?.text ?? ""].join(" ")) > 120) return no("over 120 words");
      return { kind, term, text, formula, example };
    }
    case "timeline": {
      const items = (Array.isArray(b.items) ? b.items : []).map((i) => {
        const r = i as Record<string, unknown>;
        return { date: clean(r?.date, 30), what: clean(r?.what, 240), why: clean(r?.why, 240) || undefined, src: srcs(r?.src, nSrc), at: Date.parse(String(r?.at ?? r?.date ?? "")) };
      }).filter((i) => i.date && i.what);
      if (items.length < 2) return no("fewer than 2 events");
      items.sort((a, c) => (Number.isFinite(c.at) ? c.at : 0) - (Number.isFinite(a.at) ? a.at : 0));    // newest first
      return { kind, items: items.slice(0, 6).map(({ at: _at, ...i }) => i) };
    }
    case "quote": {
      const q: Quote = { kind, text: clean(b.text, 600), speaker: clean(b.speaker, 80), doc: clean(b.doc, 120), date: clean(b.date, 30), page: clean(b.page, 20) || undefined, src: srcs(b.src, nSrc) };
      return q.text && q.speaker && q.doc && q.date ? q : no("a quote needs its words, speaker, document and date");
    }
    case "howtoread": {
      const text = clean(b.text, 700), n = sentences(text);
      return text && n >= 2 && n <= 4 ? { kind, text, src: srcs(b.src, nSrc) } : no("2 to 4 sentences");
    }
    case "watch": {
      const items = (Array.isArray(b.items) ? b.items : []).map((i) => {
        const r = i as Record<string, unknown>;
        return { measure: clean(r?.measure, 120), when: clean(r?.when, 60) || undefined, why: clean(r?.why, 200) || undefined };
      }).filter((i) => i.measure && !/₹\s?\d|\bprice (?:level|target)|\btarget price\b/i.test(`${i.measure} ${i.why ?? ""}`));   // never a price level
      return items.length ? { kind, items: items.slice(0, 3) } : no("no measure to watch");
    }
    case "nothold": {
      const text = clean(b.text, 400);
      return text ? { kind, text, where: clean(b.where, 160) || undefined } : no("no text");
    }
    case "sources": {
      const items = (Array.isArray(b.items) ? b.items : []).map((s): Source | null => {
        const r = s as Record<string, unknown>;
        return Number.isInteger(r?.n) && clean(r?.name, 160) ? { n: r.n as number, name: clean(r.name, 160), date: clean(r.date, 30) || undefined,
          page: clean(r.page, 20) || undefined, link: safeLink(r.link) } : null;
      }).filter((s): s is Source => !!s);
      return items.length ? { kind, items } : no("no sources");
    }
    case "followups": {
      const items = (Array.isArray(b.items) ? b.items : []).map((q) => clean(q, 160)).filter(Boolean);
      return items.length >= 2 ? { kind, items: [...new Set(items)].slice(0, 3) } : no("fewer than 2 questions");
    }
    case "steps": {
      const items = (Array.isArray(b.items) ? b.items : []).map((i) => {
        const r = i as Record<string, unknown>;
        return { text: clean(r?.text, 240), to: safeLink(r?.to)?.startsWith("/") ? safeLink(r?.to) : undefined, label: clean(r?.label, 40) || undefined };
      }).filter((i) => i.text);
      return items.length >= 2 ? { kind, items: items.slice(0, 8) } : no("fewer than 2 steps");
    }
    default:
      return no("not a block of the list");
  }
}

/** The document as the page may draw it, or null (then the answer's text is drawn as before), with the reasons for each block left out. */
export function checkDoc(raw: unknown): Checked {
  const dropped: string[] = [];
  const d = raw as { v?: unknown; type?: unknown; blocks?: unknown } | null;
  if (!d || d.v !== DOC_VERSION || !Array.isArray(d.blocks)) return { doc: null, dropped: ["not a version-1 document"] };
  const srcRaw = d.blocks.find((b) => (b as { kind?: unknown })?.kind === "sources");
  const nSrc = Array.isArray((srcRaw as { items?: unknown })?.items) ? Math.max(0, ...((srcRaw as { items: { n?: unknown }[] }).items.map((s) => (Number.isInteger(s?.n) ? s.n as number : 0)))) : 0;
  const blocks: Block[] = [];
  for (const raw of d.blocks.slice(0, 20)) {
    const b = checkBlock(raw, nSrc, (s) => dropped.push(s));
    if (!b) continue;
    if (b.kind !== "followups" && b.kind !== "steps" && blocks.some((x) => x.kind === b.kind) && ["verdict", "scope", "sources", "keyfigures"].includes(b.kind)) { dropped.push(`${b.kind}: twice`); continue; }
    blocks.push(b);
  }
  if (blocks[0]?.kind !== "verdict") return { doc: null, dropped: [...dropped, "the verdict is not first"] };
  // figures: tiles, a chart, or a table that holds a number (a table of words, "how to use P/E for each kind of company", needs no scope)
  const figures = blocks.some((b) => FIGURE_KINDS.has(b.kind) && (b.kind !== "table" || b.rows.some((r) => r.some((c, j) => numericCol(b.cols[j]) && isNum(c.v)))));
  if (figures && !blocks.some((b) => b.kind === "scope")) return { doc: null, dropped: [...dropped, "figures without a scope line"] };
  // a source number nothing points to is fine; a block pointing to a number the list doesn't hold was already refused by srcs()
  return { doc: { v: DOC_VERSION, type: clean(d.type, 40) || "answer", blocks }, dropped };
}

/** The document as plain text, for copy, share and history (the server's to_text() is the one the graders read; this one is the page's own). */
export function docText(doc: AnswerDoc): string {
  const out: string[] = [];
  for (const b of doc.blocks) {
    switch (b.kind) {
      case "verdict": out.push(b.text); break;
      case "scope": out.push([b.company, b.period, b.basis, b.asOf && `as of ${b.asOf}`, b.method].filter(Boolean).join(" · ")); break;
      case "keyfigures": out.push(b.tiles.map((t) => `${t.name} (${t.fig.period}): ${fmt(t.fig.v, t.fig.unit, undefined, { loss: t.fig.loss })}` +
        (t.change ? `, ${fmt(t.change.v, t.change.unit, 1, { signed: true })} ${t.change.vs}` : "")).join("\n")); break;
      case "table": { const d = colDecimals(b); out.push([b.title, b.cols.map((c) => c.head).join(" | "), ...b.rows.map((r, i) => r.map((_, j) => cellText(b, i, j, d)).join(" | "))].filter(Boolean).join("\n")); break; }
      case "chart": out.push(`${b.title} (chart)`); break;
      case "points": out.push([b.head, ...b.items.map((p) => `- ${p.claim}${p.means ? ` ${p.means}` : ""}`)].join("\n")); break;
      case "twosides": out.push([b.left, b.right].map((s) => [s.head, ...s.items.map((i) => `- ${i.text}`), s.empty ?? ""].filter(Boolean).join("\n")).join("\n")); break;
      case "definition": out.push([`${b.term}: ${b.text}`, b.formula, b.example && `Example (made-up numbers): ${b.example.text}`].filter(Boolean).join("\n")); break;
      case "timeline": out.push(b.items.map((i) => `${i.date}: ${i.what}${i.why ? ` ${i.why}` : ""}`).join("\n")); break;
      case "quote": out.push(`"${b.text}" (${b.speaker}, ${b.doc}, ${b.date}${b.page ? `, p.${b.page}` : ""})`); break;
      case "howtoread": out.push(b.text); break;
      case "watch": out.push(["What to watch", ...b.items.map((i) => `- ${i.measure}${i.when ? ` (${i.when})` : ""}${i.why ? `: ${i.why}` : ""}`)].join("\n")); break;
      case "nothold": out.push(`${b.text}${b.where ? ` ${b.where}` : ""}`); break;
      case "sources": out.push(["Sources", ...b.items.map((s) => `${s.n}. ${s.name}${s.date ? `, ${s.date}` : ""}${s.page ? `, p.${s.page}` : ""}`)].join("\n")); break;
      case "steps": out.push(b.items.map((s, i) => `${i + 1}. ${s.text}`).join("\n")); break;
      default: break;
    }
  }
  return out.filter(Boolean).join("\n\n");
}
