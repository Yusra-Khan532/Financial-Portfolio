// A word with its glossary "i" on the mutual fund pages. In a file of its own (S6, task #666): it loads the whole Glossary (about 170 KB compressed), so
// only the pages that show such a word import it. The fund report does not.
import { TERMS, type Term } from "../lib/glossary";
import { Info } from "../components/Info";

const termById = (id: string): Term | undefined => TERMS.find((t) => t.id === id);

/** A word with an (i) button that explains it in plain English, from the site glossary. Renders just the word if the term is unknown. */
/** A word with its glossary "i". With `box` (a chip's classes), the word sits in that box and the "i" follows OUTSIDE it (task #288: an "i" inside a 24px
 *  chip filled its height and crowded its edge). */
export function GTerm({ id, children, box }: { id: string; children: React.ReactNode; box?: string }) {
  const t = termById(id);
  const word = box ? <span className={box}>{children}</span> : children;
  if (!t) return <>{word}</>;
  return <span className={"mf-term" + (box ? " mf-term-out" : "")}>{word}<Info g={{ key: t.id, label: t.term, what: t.meaning, read: t.how, formula: t.formula || undefined, note: t.finlit || undefined }} /></span>;
}
