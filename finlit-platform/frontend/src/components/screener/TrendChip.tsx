// Task #555 (advanced-screener v6, A6): a trend shows its label only, in every ready-made list's table and in the main table.
//   ≥ +50 ▲ Strong uptrend (deeper green) · +20 to +50 ▲ Uptrend (green) · −20 to +20 ► Sideways (grey) · −50 to −20 ▼ Downtrend (red) · ≤ −50 ▼ Strong downtrend
//   (deeper red) · no reading: · Not read yet (grey). The band is the site's one rule (lib/prismTechnical scoreBand), read from the unrounded reading, so the
//   chip never disagrees with the Prism page or the Technical view filter. The reading itself is in the tooltip, and after the label when the reader
//   switches on Columns › Trend readings ("▲ Uptrend +41"). Sorting still uses the reading.
import { MINUS } from "../../lib/format";
import { scoreBand } from "../../lib/prismTechnical";
import { trendWord } from "../../lib/scoreScreen";
import { formatSigned, trendTone } from "../../lib/trendTone";
import "../../styles/screener555.css";

const ARROW = { hi: "▲", flat: "►", lo: "▼" } as const;

/** The words of a trend cell's tooltip: "Short term: Uptrend (reading +41 on a scale of −100 to +100)". */
export function trendTitle(name: string, v: number | null | undefined): string {
  const w = trendWord(v ?? null);
  return v == null || !w ? `${name}: not read yet` : `${name}: ${w} (reading ${formatSigned(v)} on a scale of ${MINUS}100 to +100)`;
}

/** One trend as a chip. `num` adds the reading after the label. */
export function TrendChip({ v, num = false }: { v: number | null | undefined; num?: boolean }) {
  const tone = trendTone(v ?? null), word = trendWord(v ?? null);
  if (v == null || !tone || !word) return <span className="fl-tl"><span aria-hidden="true">·</span> Not read yet</span>;
  const b = scoreBand(v), strong = b === "strongpos" || b === "strongneg";
  return <span className={"fl-tl " + tone + (strong ? " is-strong" : "")}><span aria-hidden="true">{ARROW[tone]}</span> {word}{num && <em className="fl-trn">{formatSigned(v)}</em>}</span>;
}
