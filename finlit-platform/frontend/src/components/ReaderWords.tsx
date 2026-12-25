// Task #819 (FinLit AI plan D8): the words a text uses, in plain words, from FinLit's Glossary (lib/readerLevel.ts). Under an answer and in each
// Learn document section. The Glossary (about 880 KB) is its own chunk, loaded once when the first box needs it.
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router";
import { READER_LEVELS, buildIndex, readLevel, saveLevel, termsIn, textOfHtml, wordsAt, type GlossIndex, type ReaderLevel, type Word } from "../lib/readerLevel";
import "../styles/reader-level.css";

let index: Promise<GlossIndex> | null = null;
/** The Glossary's index, built once per page load. */
export function glossIndex(): Promise<GlossIndex> {
  index ??= import("../lib/glossary").then((g) => buildIndex(g.TERMS));
  return index;
}

/** The reader's level, shared by every box and page in this browser (it follows a change made anywhere on the page). */
export function useReaderLevel(): [ReaderLevel, (l: ReaderLevel) => void] {
  const [level, setLevel] = useState<ReaderLevel>(readLevel);
  useEffect(() => {
    const on = (e: Event) => setLevel((e as CustomEvent<ReaderLevel>).detail);
    window.addEventListener("finlit:reader-level", on);
    return () => window.removeEventListener("finlit:reader-level", on);
  }, []);
  return [level, (l) => { setLevel(l); saveLevel(l); }];
}

/** The words of `text` (and the analysts' `marked` terms) at the reader's level; null until the Glossary is loaded or while `off`. */
export function useWords(text: string, marked: string[], level: ReaderLevel, off = false): Word[] | null {
  const [idx, setIdx] = useState<GlossIndex | null>(null);
  useEffect(() => {
    if (off || idx) return;
    let live = true;
    void glossIndex().then((i) => { if (live) setIdx(i); });
    return () => { live = false; };
  }, [off, idx]);
  const key = marked.join("|");
  return useMemo(() => (idx ? wordsAt(termsIn(text, idx, marked), level) : null), [idx, text, key, level]);   // eslint-disable-line react-hooks/exhaustive-deps
}

export function WordList({ words }: { words: Word[] }) {
  return (
    <dl className="rw-list">
      {words.map((w) => (
        <div key={w.id} className="rw-item">
          <dt><Link to={`/glossary/${w.id}`}>{w.term}</Link></dt>
          <dd>{w.meaning}{w.formula && <span className="rw-formula"><b>Formula</b> {w.formula}</span>}{w.why && <span className="rw-why"><b>Why it matters</b> {w.why}</span>}</dd>
        </div>))}
    </dl>
  );
}

export function LevelSwitch({ level, onChange, compact = false }: { level: ReaderLevel; onChange: (l: ReaderLevel) => void; compact?: boolean }) {
  return (
    <div className={"rw-levels" + (compact ? " is-compact" : "")} role="group" aria-label="Reading level">
      {!compact && <span className="rw-levels-l">Reading level</span>}
      {READER_LEVELS.map(([k, name, what]) => (
        <button key={k} type="button" className="rw-chip" aria-pressed={level === k} title={what} onClick={() => onChange(k)}>{name}</button>))}
    </div>
  );
}

/** The owner's member run (M9/M10, 25 Dec 2026): the box showed up to ten words every time. Only the few an answer needs: the words the question
 *  itself asks about first, then the answer's in the order they come, at most ANSWER_WORDS. Pure: tested. */
export const ANSWER_WORDS = 3;
export function neededWords(words: Word[], question: string, most = ANSWER_WORDS): Word[] {
  const q = ` ${question.toLowerCase().replace(/[^a-z0-9/&]+/g, " ")} `;
  const asked = (w: Word) => [w.term, ...(w.term.match(/\(([^)]+)\)/)?.[1] ? [w.term.match(/\(([^)]+)\)/)![1]] : [])]
    .some((n) => n && q.includes(` ${n.toLowerCase().replace(/\s*\([^)]*\)/g, "").replace(/[^a-z0-9/&]+/g, " ").trim()} `));
  return [...words.filter(asked), ...words.filter((w) => !asked(w))].slice(0, most);
}

/** Under an answer: "Words in this answer", open at the simple and detailed levels, folded at standard; only the words it needs (neededWords). */
export function AnswerWords({ text, question = "" }: { text: string; question?: string }) {
  const [level, setLevel] = useReaderLevel();
  const [open, setOpen] = useState(level !== "standard");
  useEffect(() => setOpen(level !== "standard"), [level]);
  const all = useWords(text, [], level);
  const words = useMemo(() => (all ? neededWords(all, question) : null), [all, question]);
  if (!words || words.length === 0) return null;
  return (
    <details className="rw-box" open={open} onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary>Words in this answer ({words.length})</summary>
      <WordList words={words} />
      <LevelSwitch level={level} onChange={setLevel} compact />
    </details>
  );
}

/** In a Learn document section at the simple or detailed level: the words its one-line answer and its text use. Nothing at standard. */
export function SectionWords({ lead, html, level }: { lead: string; html: string; level: ReaderLevel }) {
  const { text, marked } = useMemo(() => {
    const a = textOfHtml(lead), b = textOfHtml(html);
    return { text: `${a.text}\n${b.text}`, marked: [...a.marked, ...b.marked] };
  }, [lead, html]);
  const words = useWords(text, marked, level, level === "standard");
  if (level === "standard" || !words || words.length === 0) return null;
  return (
    <details className="rw-box rw-sec-words" open>
      <summary>Words in this section ({words.length})</summary>
      <WordList words={words} />
    </details>
  );
}
