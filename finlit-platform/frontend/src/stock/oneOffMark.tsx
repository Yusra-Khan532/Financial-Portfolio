// #2778: the one-off mark beside a P/E or ROCE (ratio meters, and for "most" the key figures at the head of the page); since the carry-over
// (27 Dec 2026) beside every ratio built on the company's profit (ROE, margins, payout, growth), each with its own level
import type { OneOff, Ratios } from "../lib/api";

/** The one-off entry of a ratio: the P/E's and ROCE's own, or the other profit ratios' (oneOff.ratios). */
export function oneOffOf(r: Ratios | undefined, k: string): (OneOff & { line?: string }) | null {
  if (!r || !r.latest[k]) return null;
  return (k === "pe" || k === "roce" ? r.oneOff?.[k] : r.oneOff?.ratios?.[k]) ?? null;
}

/** The small mark beside a P/E or ROCE that has a one-off line, leading to it (#oneoff-pe, #oneoff-roce): on a phone the meters stand several rows
 *  tall, so the line under them can be far from its figure. "most" says so ("Mostly one-off items"; for a charge "Large one-off charge inside"), "some" only that they are inside. */
export function oneOffMarkText(r: Ratios | undefined, k: string): string | null {
  if (!r || !r.latest[k]) return null;
  const e = oneOffOf(r, k);
  // a charge of at least half the profit without it cut the profit: the figure left holds no one-off, so it is not "mostly one-off items"
  if (e?.line && e.level === "unproven") return "Why not rated";   // 27 Dec 2026: the grey badge leads to its reason
  if (e?.line) return e.level === "most" ? (e.kind === "charge" ? "Large one-off charge inside" : "Mostly one-off items") : "One-off items inside";
  if (k === "pe" && r.oneOff?.peLeftOut?.line) return "Sold business left out";   // #2786: profit from a business sold or closed left out of the P/E
  return null;
}

export function OneOffMark({ r, k }: { r: Ratios | undefined; k: string }) {
  const text = oneOffMarkText(r, k);
  if (!text) return null;
  return <a className={"oneoff-mark" + (oneOffOf(r, k)?.level === "most" ? " most" : "")} href={`#oneoff-${k}`}>{text} ↓</a>;
}

/** A P/E or ROCE that may not be judged, compared or ranked (#2778, coordinator 27 Dec 2026): "most" (mostly one-off items) and "unproven"
 *  (FinLit can't rebuild it from the statements it holds). The page still shows the figure; it just doesn't rate it. */
export function notRated(r: Ratios | undefined, k: string): "most" | "unproven" | null {
  const lv = oneOffOf(r, k)?.level;
  return lv === "most" || lv === "unproven" ? lv : null;
}

/** The sentence that stands in place of a P/E comparison (with the company's own past, or with its peers), or null when it may be compared. */
export function peNotCompared(r: Ratios | undefined): string | null {
  const why = notRated(r, "pe");
  return why === "most" ? (r?.oneOff?.pe?.kind === "charge" ? "Not compared: a large one-off charge is inside this P/E (see the line under Ratios)."
    : "Not compared: this P/E is mostly one-off items (see the line under Ratios).")
    : why === "unproven" ? "Not compared: this P/E can't be checked against our statements." : null;
}

/** The sentence in place of the P/E's comparison with the company's own past: as peNotCompared, and also for a P/E on the continuing basis
 *  (#2786): today's figure leaves a sold business out, and whether the past years do is not known, so the two are not set side by side.
 *  Such a P/E may still be compared with its peers. */
export function peNotComparedWithPast(r: Ratios | undefined): string | null {
  return peNotCompared(r) ?? (r?.latest.pe && r.oneOff?.peLeftOut?.line ? "Not compared with its own past: a sold business is left out of today's figure." : null);
}
