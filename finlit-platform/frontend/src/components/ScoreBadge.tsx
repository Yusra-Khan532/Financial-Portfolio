// Task #542 (dev pack 5.4.2, item 54): ONE badge for FinLit's two own scores, wherever a score is shown with its word. Before, FinLit Prism showed in eight
// forms ("58 Average", "Prism rating Strong", "WEAK 46.2", "57.9 /100 Average", "AVERAGE", "Prism Average 58", "58/100 AVERAGE", "59 · Average") and the
// Mutual Fund Score in three ("Strong 72", "74 Healthy", "Average · 60"). Now every place reads the same: the number first, as a whole number, then the
// rating word in sentence case, coloured by its band; "/100" only where there is room (`of100`). The bands and colours are the existing ones, never new:
// FinLit Prism by its word (lib/scoreBands prismWordBand, task #502 D2), the Mutual Fund Score by lib/mfScore bandOf. Describes, never advises.
import type { ReactNode } from "react";
import { prismBandWord, prismWordBand, type ScoreBand } from "../lib/scoreBands";
import { bandOf } from "../lib/mfScore";
import { p1, prismWord1, round1 } from "../lib/screener659p7";
import "../styles/scorebadge.css";

export type BadgeSize = "sm" | "md" | "lg";
export type BadgeParts = { n: number; word: string | null; band: ScoreBand; /** the number as shown, when it is not the whole number (the screener's one decimal) */ text?: string; /** drawn to one decimal ("58.4") */ one?: boolean };

/** The model's word in sentence case ("WEAK" → "Weak", "NOT RATED" → "Not rated"); null for no word. */
export const sentenceWord = (w: string | null | undefined): string | null => {
  const t = (w ?? "").trim().replace(/_/g, " ");
  return t ? t.charAt(0).toUpperCase() + t.slice(1).toLowerCase() : null;
};

/** The whole number a score shows: rounded, but never across the edge of its own word (79.6 Healthy reads 79, not "80 Healthy" beside Strong's 80). */
export function wholeScore(v: number, word: string | null, wordOf: (n: number) => string | null): number {
  const r = Math.round(v);
  return word && wordOf(r) !== word && wordOf(Math.floor(v)) === word ? Math.floor(v) : r;
}

/** FinLit Prism's number, word and band from a stored score and (when there is one) the model's own label. `one` (task #660, row 13-4; the owner's
 *  rule of 18 Dec 2026, #659: Prism is shown to one decimal and its word is the word of that number): the number to one decimal, as the Prism card's ring. */
export function prismBadgeParts(score: number, label?: string | null, one = false): BadgeParts {
  if (one) { const n = Math.round(score * 10) / 10; return { n, word: prismBandWord(n, label), band: prismWordBand(n, label), one: true }; }
  const word = prismBandWord(score, label);
  return { n: wholeScore(score, word, (x) => prismBandWord(x)), word, band: prismWordBand(score, label) };
}
/** Task #659 (faults 11, N1, P3): the Advanced stock screener shows FinLit Prism to one decimal, and the word comes from that shown number, never a stored
 *  label (64.69 reads "64.7 Average", 79.96 "80.0 Strong"). Every other page keeps the whole number above. */
export function prismBadgeParts1(score: number): BadgeParts {
  const word = prismWord1(score);
  return { n: round1(score), text: p1(score), word, band: word === "Strong" || word === "Healthy" ? "hi" : word === "Average" ? "mid" : word ? "lo" : "na" };
}
/** The Mutual Fund Score's words: the model's own edges (mfscore.engine.LABELS), as lib/mfScore SCORE_BANDS lists them. */
const MF_EDGES: [number, string][] = [[80, "Strong"], [65, "Healthy"], [50, "Average"], [35, "Weak"], [0, "Poor"]];
const mfWord = (v: number) => (MF_EDGES.find(([e]) => v >= e) ?? MF_EDGES[MF_EDGES.length - 1])[1];
/** The Mutual Fund Score's number, word (the stored label first) and band (lib/mfScore bandOf, the fund pages' colour rule). */
export function fundBadgeParts(score: number, label?: string | null): BadgeParts {
  const word = sentenceWord(label) ?? mfWord(Math.round(score * 10) / 10);
  return { n: wholeScore(score, word, mfWord), word, band: bandOf(score) };
}

type Common = {
  /** the stored score, 0 to 100 */ score: number;
  /** the model's own word, when stored ("STRONG", "Healthy"); otherwise worked out from the score */ label?: string | null;
  /** "/100" after the number: only where there is room (headers, cards), never in a table cell */ of100?: boolean;
  /** "provisional" after the word, small */ provisional?: boolean;
  size?: BadgeSize; className?: string;
  /** what comes after the word inside the badge (rare: an icon) */ after?: ReactNode;
};

/** `title`: the hover text; by default the badge's own words. null leaves it out, for a badge inside a cell whose own hover text says more (the
 *  Mutual Fund Screener's score cell names an IDCW row's Growth option there): a title on the badge would hide the cell's on the number. */
function Badge({ model, parts, of100, provisional, size = "md", className, after, title }: Omit<Common, "score" | "label"> & { model: string; parts: BadgeParts; title?: string | null }) {
  const num = parts.text ?? (parts.one ? parts.n.toFixed(1) : String(parts.n));
  const text = `${model} ${num} out of 100${parts.word ? `: ${parts.word}` : ""}${provisional ? ", provisional" : ""}`;
  return (
    <span className={"sbx sbx-" + size + (className ? " " + className : "")} data-band={parts.band} role="img" aria-label={text} title={title === null ? undefined : title ?? text}>
      <b className="sbx-n">{num}</b>{of100 && <small className="sbx-of">/100</small>}
      {parts.word && <span className="sbx-w">{parts.word}</span>}
      {provisional && <small className="sbx-st">provisional</small>}{after}
    </span>
  );
}

/** FinLit Prism's score badge: "58 Average", "81 Strong", "57 /100 Average" with room; `one`: "58.4 /100 Average" (the company report's header). */
export function PrismBadge({ score, label, title, one = false, dp1 = false, ...rest }: Common & { title?: string | null; one?: boolean; /** task #659: one decimal, the word from the shown number */ dp1?: boolean }) {
  return <Badge model="Prism Fundamental" parts={dp1 ? prismBadgeParts1(score) : prismBadgeParts(score, label, one)} title={title} {...rest} />;
}

/** The Mutual Fund Score's badge: "72 Strong", "60 Average". */
export function FundScoreBadge({ score, label, title, ...rest }: Common & { title?: string | null }) {
  return <Badge model="Mutual Fund Score" parts={fundBadgeParts(score, label)} title={title} {...rest} />;
}
