// Task #819 (FinLit AI plan D8): reader levels for answers and Learn documents, by code from the same text, no model.
//   simple   : each document section's one-line answer, then the plain meaning of every term it uses (the full section one tap away);
//              under an answer, the words it uses, open, in plain words.
//   standard : the page as written (today's view); under an answer the words stay folded.
//   detailed : the page as written, plus each term's formula and why it matters.
// The terms come from FinLit's own Glossary (content/glossary.json), matched in the text on screen: the analysts' marked terms (kd-term) first,
// then the Glossary's names and its safe aliases (several words, or an acronym such as ROCE or P/E). Nothing is invented: a word the Glossary
// does not hold is not explained. The level is the reader's own choice, kept in this browser only.
import type { Term } from "./glossary";

export type ReaderLevel = "simple" | "standard" | "detailed";
export const READER_LEVELS: [ReaderLevel, string, string][] = [
  ["simple", "Simple", "The one-line answer of each section and every term in plain words"],
  ["standard", "Standard", "The page as written"],
  ["detailed", "Detailed", "The page as written, with each term's formula and why it matters"],
];
export const isReaderLevel = (x: unknown): x is ReaderLevel => x === "simple" || x === "standard" || x === "detailed";
const KEY = "finlit:reader-level";

export function readLevel(): ReaderLevel {
  try {
    const v = window.localStorage.getItem(KEY);
    return isReaderLevel(v) ? v : "standard";
  } catch {
    return "standard";
  }
}

export function saveLevel(l: ReaderLevel): void {
  try {
    window.localStorage.setItem(KEY, l);
    window.dispatchEvent(new CustomEvent("finlit:reader-level", { detail: l }));
  } catch { /* private window: the choice lasts this page only */ }
}

// Single words too common to stand for a term on their own (the Glossary lists some as aliases, e.g. "low" for the 52-week range).
const COMMON = new Set(("low high price value return returns growth margin profit sales income cost costs debt cash equity share shares stock stocks "
  + "fund funds market rate rates yield risk tax index bank banks loan loans asset assets volume trend range change days year years total net gross "
  + "book order orders demand supply capacity output exports imports inflation interest dividend dividends earnings revenue spread premium "
  + "discount beta alpha gold silver oil").split(" "));
const ACRONYM = /^[A-Z][A-Z0-9/&.-]{1,9}$/;
const MAX_WORDS = 5;
export const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "");

export type GlossIndex = { byName: Map<string, Term>; acronyms: Map<string, Term> };

/** The Glossary's names and safe aliases, normalised. A term's own name always counts; an alias counts when it has several words, is an
 *  acronym, or is one long uncommon word. */
export function buildIndex(terms: Term[]): GlossIndex {
  const byName = new Map<string, Term>(), acronyms = new Map<string, Term>();
  const put = (m: Map<string, Term>, k: string, t: Term) => { if (k && !m.has(k)) m.set(k, t); };
  // Two passes: every term's own name first (with its bracket's acronym: "Return on capital employed (ROCE)" stands for itself, for
  // "Return on capital employed" and for "ROCE"), then the aliases, so an alias never takes a word that names another term.
  const entries: [number, string, Term][] = [];
  for (const t of terms) {
    const m = /^(.*?)\s*\(([^)]+)\)\s*$/.exec(t.term);
    for (const x of m ? [t.term, m[1], ...(ACRONYM.test(m[2].trim()) ? [m[2].trim()] : [])] : [t.term]) entries.push([0, x, t]);
  }
  for (const t of terms) for (const x of t.aliases ?? []) entries.push([1, x, t]);
  {
    for (const [i, raw, t] of entries) {
      const name = raw.trim();
      const words = name.split(/\s+/).filter(Boolean);
      if (!words.length || words.length > MAX_WORDS) continue;
      if (ACRONYM.test(name)) { put(acronyms, name, t); continue; }
      const k = norm(name);
      if (k.length < 3) continue;
      const one = words.length === 1;
      if (i > 0 && one && (k.length < 6 || COMMON.has(k))) continue;          // an alias of one short or common word is not safe
      if (i === 0 && one && COMMON.has(k)) continue;                          // nor a common word, even as a term's own name
      put(byName, k, t);
    }
  }
  return { byName, acronyms };
}

const TOKEN = /[A-Za-z0-9][A-Za-z0-9/&.'-]*/g;

/** The Glossary terms in `text`, in order of first use, each once. `marked`: the analysts' marked terms (kd-term), tried first. */
export function termsIn(text: string, idx: GlossIndex, marked: string[] = [], limit = 12): Term[] {
  const out: Term[] = [];
  const seen = new Set<string>();
  const add = (t: Term | undefined) => { if (t && !seen.has(t.id) && out.length < limit) { seen.add(t.id); out.push(t); } };
  for (const m of marked) add(idx.acronyms.get(m.trim()) ?? idx.byName.get(norm(m)));
  const toks = (text.match(TOKEN) ?? []).map((w) => w.replace(/[.'-]+$/, ""));
  for (let i = 0; i < toks.length && out.length < limit; i++) {
    for (let n = Math.min(MAX_WORDS, toks.length - i); n >= 1; n--) {
      const words = toks.slice(i, i + n);
      const hit = n === 1 && ACRONYM.test(words[0]) ? idx.acronyms.get(words[0]) : idx.byName.get(norm(words.join(" ")));
      if (hit) { add(hit); i += n - 1; break; }
    }
  }
  return out;
}

/** The marked terms and the plain text of a document section's HTML (the browser's parser; nothing runs in a parsed document). */
export function textOfHtml(html: string): { text: string; marked: string[] } {
  if (!html) return { text: "", marked: [] };
  const doc = new DOMParser().parseFromString(html, "text/html");
  const marked = Array.from(doc.querySelectorAll(".kd-term")).map((e) => e.textContent ?? "").filter(Boolean);
  return { text: doc.body.textContent ?? "", marked };
}

export type Word = { id: string; term: string; meaning: string; formula?: string; why?: string };

/** What the reader is shown for each term at a level: the plain meaning always; the formula and why it matters when detailed. */
export function wordsAt(terms: Term[], level: ReaderLevel): Word[] {
  return terms.map((t) => ({ id: t.id, term: t.term, meaning: t.meaning,
    ...(level === "detailed" ? { formula: t.formula || undefined, why: t.why || undefined } : {}) }));
}
