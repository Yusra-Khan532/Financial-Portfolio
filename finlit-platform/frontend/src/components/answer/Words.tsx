// The shared parts of a drawn answer: the document in context, words with their cells in place (a figure FinLit worked out shows how on tap),
// and the small source numbers (a tap shows the source in full, its name a working link; never a web address in the text).
import { Fragment, createContext, useContext, useId, useState, type KeyboardEvent, type ReactNode } from "react";
import { Link } from "react-router";
import type { AnswerDoc, Cell, Line, Source } from "../../lib/answerDoc";

export const DocCtx = createContext<AnswerDoc | null>(null);
/** The panel's answer length: on "Detailed" rows and points marked `detail` are drawn; otherwise a quiet line offers them (switching to Detailed). */
export const DepthCtx = createContext<{ detailed: boolean; onDetailed?: () => void }>({ detailed: true });
export const useDepth = () => useContext(DepthCtx);
/** A narrow answer (620 px and under), measured by the answer itself. */
export const NarrowCtx = createContext(false);
export const useNarrow = () => useContext(NarrowCtx);
/** The sources a block's small numbers come from: its own list when the contract gives one (none at all: FinLit's own explanation), else
 *  those of the figures and items it draws on. */
export const srcOf = (b: { sources?: string[] }, fallback: (string | undefined)[]): (string | undefined)[] => b.sources ?? fallback;

/** Text with its hyphenated words ("one-off", "2026-12-22") kept whole at a line end by CSS, with the font's own hyphen (its non-breaking
 *  hyphen draws too wide in the house font, the coordinator, 27 Dec 2026). */
export function nb(text: string): ReactNode {
  const parts = text.split(/(\S*\w-\w\S*)/);
  return parts.length === 1 ? text : parts.map((p, i) => (i % 2 ? <span key={i} className="nobr">{p}</span> : <Fragment key={i}>{p}</Fragment>));
}
export const useDoc = () => useContext(DocCtx)!;

/** A source's name as a link FinLit may open: its own page in the app, a filing in a new tab; plain text when there is no safe link. */
export function SourceName({ s }: { s: Source }) {
  const label = <>{nb(s.name)}{s.date && <>, <span className="nobr">{s.date}</span></>}{s.page ? `, p.${s.page}` : ""}</>;   // "13 Dec 2026" never parts
  if (!s.link) return <span>{label}</span>;
  return s.link.startsWith("/") ? <Link className="ans-a" to={s.link}>{label}</Link>
    : <a className="ans-a" href={s.link} target="_blank" rel="noopener noreferrer">{label}<span className="ans-sr"> (opens in a new tab)</span></a>;
}

/** A block's small source numbers: all its sources, ascending, up to four, then "+n" (each named in full on tap). With one source in the whole
 *  answer they are left out of the text (that source is named once at the foot and beside the chart's title), unless `always`. */
export function Cites({ ids, always = false }: { ids: (string | undefined)[]; always?: boolean }) {
  const doc = useDoc();
  const [open, setOpen] = useState<string | null>(null);
  const id = useId();
  // every source the block draws on, in ascending order (no figure may look sourced from a report that doesn't hold it, the coordinator):
  // up to four numbers, then "+n", which shows the rest
  const [more, setMore] = useState(false);
  const list = [...new Set(ids.filter((x): x is string => !!x && doc.sources.has(x)))].sort((a, c) => doc.sources.get(a)!.n - doc.sources.get(c)!.n);
  if (!list.length || (!always && doc.sources.size < 2)) return null;
  const s = open ? doc.sources.get(open) : undefined;
  const shown = more || list.length <= 4 ? list : list.slice(0, 4);
  // a word joiner first: the first badge stays on the line of the word before it, never alone on a line of its own
  // the badges are inline text with a button's role, not <button>s (a button always draws as an inline block, which a line may break before):
  // a word joiner then keeps the first badge on the line of the word before it, never alone on a line of its own
  const press = (go: () => void) => ({ role: "button", tabIndex: 0, onClick: go,
    onKeyDown: (e: KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } } });
  return <span className="ans-cite">{"\u2060"}{shown.map((k) => { const src = doc.sources.get(k)!;
    return <span key={k} className={"ans-cn" + (open === k ? " on" : "")} aria-expanded={open === k} aria-controls={id}
      aria-label={`Source ${src.n}: ${src.name}`} {...press(() => setOpen((o) => (o === k ? null : k)))}>{src.n}</span>; })}
    {list.length > 4 && !more && <span className="ans-cn ans-cn-more" aria-label={`${list.length - 4} more sources`} {...press(() => setMore(true))}>+{list.length - 4}</span>}
    {s && <span className="ans-srccard" id={id} role="note"><b>{s.n}</b> <SourceName s={s} /></span>}
  </span>;
}

/** One figure: its display as the server wrote it (never formatted here); a derived one explains itself on tap. */
export function Fig({ k, short = false, abbr = false }: { k: string; short?: boolean; abbr?: boolean }) {
  const doc = useDoc();
  const [open, setOpen] = useState(false);
  const c: Cell | undefined = doc.cells[k];
  if (!c) return null;
  // the server's display as written; only its number and unit are bound so a line never ends between them ("₹5,961" / "crore")
  const text = (short && c.short ? c.short : c.display).replace(/([\d%]) (crore|lakh|Cr|pp|percentage|days|times)\b/g, "$1\u00a0$2")
    .replace(/\b(of|by|to|from) (?=[−+-]?₹?\d)/g, "$1\u00a0");                        // "loss of 1,851" never parts from its number
  // a figure of up to 18 characters ("+₹50,172 crore", "loss of 1,851") is never broken, not even after its sign; a longer one wraps between
  // its words only (the coordinator, 27 Dec 2026)
  const cls = "ans-fig" + (text.length <= 18 ? " whole" : "");
  // in a table on a phone, "−0.7 percentage points" is written "−0.7 points" (a word a beginner knows; the full words stay for a screen reader)
  const pts = abbr && /\bpercentage\u00a0?\s?points?\b/.test(text) ? text.replace(/percentage(\u00a0|\s)(points?)/, "$2") : null;
  const shown = pts ? <><span className="pp-long">{nb(text)}</span><span className="pp-short" aria-hidden="true">{nb(pts)}</span></> : nb(text);
  if (!c.derived) return <span className={cls}>{shown}</span>;
  // a truly inline control (a <button> is a box a line may break after, "6.3%" / "."): Enter or Space opens it like a button
  const toggle = () => setOpen((o) => !o);
  return <span className={cls + " ans-der"}>
    <span role="button" tabIndex={0} className="ans-derb" aria-expanded={open} title={`Worked out by FinLit: ${c.derived.formula}`} onClick={toggle}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } }}>{shown}</span>
    {open && <span className="ans-dernote" role="note">Worked out by FinLit: {c.derived.formula}</span>}
  </span>;
}

/** Words with their figures in place (their sources are named once on the block's heading, or at the end when `cite`). */
export function Words({ l, cite = false, links = false }: { l?: Line; cite?: boolean; links?: boolean }) {
  const doc = useDoc();
  if (!l) return null;
  return <>{l.map((r, i) => ("t" in r ? <span key={i}>{links ? linked(r.t, doc.links) : nb(r.t)}</span> : <Fig key={i} k={r.cell} />))}
    {cite && <Cites ids={l.flatMap((r) => ("cell" in r ? [doc.cells[r.cell]?.source] : []))} />}</>;
}

/** A point whose first sentence is its claim: that sentence in bold, the rest plain (as "The core business grew. Net interest income rose …"). */
/** A point's opening claim: the words up to a short label's colon ("Order timing and one buyer:"), else its first sentence, across figures
 *  ("Revenue rose {rev.by}."); null when the point has no such opening and more after it. */
export function splitClaim(l: Line): [Line, Line] | null {
  const head: Line = [];
  for (let k = 0; k < l.length; k++) {
    const r = l[k];
    if (!("t" in r)) { head.push(r); continue; }
    const sofar = head.reduce((n, x) => n + ("t" in x ? x.t.length : 6), 0);
    const colon = /^([^.!?:]*?):(\s+)([\s\S]*)$/.exec(r.t), stop = /^([\s\S]*?[.!?])(\s+)([\s\S]*)$/.exec(r.t);
    const lead = colon && sofar + colon[1].length <= 80 && (!stop || colon[1].length < stop[1].length) ? [colon[1] + ":", colon[2], colon[3]] : stop ? [stop[1], stop[2], stop[3]] : null;
    if (!lead) { head.push(r); continue; }
    const tail: Line = [...(lead[2] ? [{ t: lead[2] }] : []), ...l.slice(k + 1)];
    return tail.length ? [[...head, { t: lead[0] }], [{ t: lead[1] }, ...tail]] : null;
  }
  return null;
}
/** A long text's first `n` sentences, across figures; null when it is short (`n` + 1 sentences or fewer, or under `min` characters). */
export function firstSentences(l: Line, n: number, min = 400): Line | null {
  const len = l.reduce((t, r) => t + ("t" in r ? r.t.length : 8), 0);
  const ends = l.reduce((t, r) => t + ("t" in r ? (r.t.match(/[.!?](?=\s|$)/g) ?? []).length : 0), 0);
  if (len < min || ends <= n + 1) return null;
  const out: Line = [];
  let seen = 0;
  for (const r of l) {
    if (!("t" in r)) { out.push(r); continue; }
    const re = /[.!?](?=\s|$)/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(r.t))) { if (++seen === n) { out.push({ t: r.t.slice(0, m.index + 1) }); return out; } }
    out.push(r);
  }
  return null;
}
/** A point drawn with its claim in bold (`bold`), or plain. */
export function Claimed({ l, bold = true }: { l: Line; bold?: boolean }) {
  const sp = bold ? splitClaim(l) : null;
  if (!sp) return <Words l={l} />;
  return <><b><Words l={sp[0]} /></b><Words l={sp[1]} /></>;
}

/** Every source a block's lines draw on, as often as they do (the most frequent becomes its one small number). */
export const sourcesOf = (doc: AnswerDoc, lines: (Line | undefined)[], extra: (string | undefined)[] = []): string[] =>
  [...lines.flatMap((l) => (l ?? []).flatMap((r) => ("cell" in r && doc.cells[r.cell] ? [doc.cells[r.cell].source] : []))), ...extra.filter((x): x is string => !!x)];

/** Words with the document's linked names ("Oil India" → its company page) leading to their pages, each name once. */
export function linked(text: string, links: Map<string, string>): ReactNode {
  if (!links.size) return nb(text);
  const names = [...links.keys()].sort((a, b) => b.length - a.length).map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  // a name is whole at both ends, as a word is; one ending in a bracket ("Data Patterns (India)") too, which a \b after ")" would miss
  const re = new RegExp(`(?<![\\w])(${names.join("|")})(?![\\w])`, "g");
  const out: ReactNode[] = [];
  let at = 0, k = 0;
  const seen = new Set<string>();
  for (const m of text.matchAll(re)) {
    if (seen.has(m[1])) continue;
    seen.add(m[1]);
    if (m.index! > at) out.push(<Fragment key={k++}>{nb(text.slice(at, m.index))}</Fragment>);
    out.push(<Link key={k++} className="ans-a" to={links.get(m[1])!}>{nb(m[1])}</Link>);
    at = m.index! + m[1].length;
  }
  if (!out.length) return nb(text);
  if (at < text.length) out.push(<Fragment key={k++}>{nb(text.slice(at))}</Fragment>);
  return out;
}
