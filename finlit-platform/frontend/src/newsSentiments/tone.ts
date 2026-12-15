// Task #709 (the team's V3 "Filing desk" pack, src/lib/sentiment.js, ported): the tone scale of News sentiments, in ONE place.
// The language model scores the wording of each filing from −1 to +1 (lib/sentiment.ts). This page shows it on a calm three-step scale, and never
// with strong words: only Neutral–negative (amber, never red), Neutral, Neutral–positive and Not scored.
//   score < −CUT          → Neutral–negative
//   −CUT ≤ score ≤ +CUT   → Neutral
//   score > +CUT          → Neutral–positive
//   no score              → Not scored, with its real reason (lib/notScored.ts, task #736): a routine kind of filing, no words of its own, or new
// CUT is the pack's proposal (±0.25, to be confirmed with the data team). Change it here only: every view reads it.
import { notScoredShort, notScoredWhy, type NotScored } from "../lib/notScored";

export const CUT = 0.25;

export type ToneKey = "neg" | "neu" | "pos" | "none";
export type Tone = { key: ToneKey; label: string; color: string; desc: string };

const cut = CUT.toFixed(2);
export const TONES: Record<ToneKey, Tone> = {
  neg: { key: "neg", label: "Neutral–negative", color: "var(--ns-neg)", desc: `Wording leans negative (score below −${cut}).` },
  neu: { key: "neu", label: "Neutral", color: "var(--ns-neu)", desc: `Factual or balanced wording (score −${cut} to +${cut}).` },
  pos: { key: "pos", label: "Neutral–positive", color: "var(--ns-pos)", desc: `Wording leans positive (score above +${cut}).` },
  none: { key: "none", label: "Not scored", color: "var(--ns-tx3)",
    desc: "No score, for a reason in the filing itself: a routine filing (a meeting schedule, an ESOP allotment, a certificate), only a subject line or a scanned PDF with no words to read, or a filing that arrived after the last reading." },
};

/** The order of every tone list, meter and summary. */
export const TONE_ORDER: ToneKey[] = ["neg", "neu", "pos", "none"];

export function toneKey(score: number | null | undefined): ToneKey {
  if (score === null || score === undefined || Number.isNaN(score)) return "none";
  if (score > CUT) return "pos";
  if (score < -CUT) return "neg";
  return "neu";
}

/** "+0.57", "−0.44", "0.00": a true minus sign, and a score that rounds to zero is never "−0.00". */
export function formatScore(score: number | null | undefined): string {
  if (score === null || score === undefined) return "";
  const r = Math.round(score * 100) / 100;
  return (r > 0 ? "+" : r < 0 ? "−" : "") + Math.abs(r).toFixed(2);
}

/** Where a score sits on a 0–100 % track (−1 → 0 %, +1 → 100 %). */
export function scoreToPercent(score: number | null | undefined): number {
  if (score === null || score === undefined) return 50;
  return Math.round((Math.max(-1, Math.min(1, score)) + 1) * 50);
}

/** The gauge's three zones, sized to the cut-offs on the −1…+1 axis (37.5 / 25 / 37.5 % at ±0.25). */
export const ZONES = [(1 - CUT) / 2 * 100, CUT * 100, (1 - CUT) / 2 * 100] as const;

type Scored = { tone: ToneKey; score: number | null; routine: boolean; notScored?: NotScored | null };
export function toneTooltip(it: Scored): string {
  const t = TONES[it.tone];
  if (it.score === null) return notScoredWhy(it.notScored, it.routine);
  return `${t.label} · score ${formatScore(it.score)} on −1 to +1. ${t.desc} Describes the wording, not the share.`;
}

/** The reader's line under the gauge: the band's meaning, or the real reason there is no score. */
export function whyText(it: Scored): string {
  if (it.score !== null) return TONES[it.tone].desc;
  return notScoredWhy(it.notScored, it.routine);
}

/** The line under the tone label in a feed row: the score, or the short reason there is none. */
export const scoreLine = (it: Pick<Scored, "score" | "routine" | "notScored">) => (it.score === null ? notScoredShort(it.notScored, it.routine) : formatScore(it.score));
