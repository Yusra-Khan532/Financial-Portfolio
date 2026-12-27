// #2778: the one-off mark beside a P/E or ROCE (ratio meters, and for "most" the key figures at the head of the page)
import type { Ratios } from "../lib/api";

/** The small mark beside a P/E or ROCE that has a one-off line, leading to it (#oneoff-pe, #oneoff-roce): on a phone the meters stand several rows
 *  tall, so the line under them can be far from its figure. "most" says so ("Mostly one-off items"), "some" only that they are inside. */
export function oneOffMarkText(r: Ratios | undefined, k: string): string | null {
  if (!r || (k !== "pe" && k !== "roce") || !r.latest[k]) return null;
  const e = r.oneOff?.[k];
  if (e?.line) return e.level === "most" ? "Mostly one-off items" : "One-off items inside";
  if (k === "pe" && r.oneOff?.peLeftOut?.line) return "Sold business left out";   // #2786: profit from a business sold or closed left out of the P/E
  return null;
}

export function OneOffMark({ r, k }: { r: Ratios | undefined; k: string }) {
  const text = oneOffMarkText(r, k);
  if (!text) return null;
  return <a className={"oneoff-mark" + (r?.oneOff?.[k as "pe" | "roce"]?.level === "most" ? " most" : "")} href={`#oneoff-${k}`}>{text} ↓</a>;
}
