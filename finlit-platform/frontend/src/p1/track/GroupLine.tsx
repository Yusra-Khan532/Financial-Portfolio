// Task #621, pack 01 (ready-made screens, one line per group; switch p1_track): "● <Group> has N lists: the first is open below. Pick another here."
// as before; a group's intro moves into an (i) at the end of that line (same words); on Momentum and Sectors the broad market line joins it after a
// "·": "● Broad market: weak · the typical NSE stock −5.9% over 3 months (i)", its note in the (i). The model's cut-off ("reads strong above +5%")
// is no longer shown. On a phone the line may wrap and the market part starts its own row.
import { MINUS, nf } from "../../lib/format";
import type { MarketLine, PresetGroup } from "../../lib/presets";
import { P1Info } from "./Info";
import "../p1.css";
import "./track.css";

/** The broad market words, without the cut-off the model reads them against. */
export function marketWords(m: MarketLine): { strong: boolean; text: string; note: string } {
  const v = m.median63, strong = typeof m.strong === "boolean" ? m.strong : v > m.line;
  return { strong, text: `Broad market: ${strong ? "strong" : "weak"} · the typical NSE stock ${v > 0 ? "+" : v < 0 ? MINUS : ""}${nf(Math.abs(v), 1)}% over 3 months`,
    note: "How the typical NSE stock is doing, beside the index. The lists below read each industry and company; this line reads the whole market." };
}

/** Task #659 (faults 27, N17): the hint names the list that is open: "Setups has 3 lists · showing Pullback." (it said "the first is open below" with the 3rd open). */
export const groupHint = (n: number, open: string | null | undefined) => (n === 1 ? (open ? `has 1 list · showing ${open}.` : "has 1 list.") : open ? `has ${n} lists · showing ${open}.` : `has ${n} lists. Pick one here.`);
export function GroupLine({ group, n, hint, market, open = null }: { group: PresetGroup; n: number; hint: boolean; market: MarketLine | null; open?: string | null }) {
  const intro = group.intro ? (
    <P1Info label={group.name}>
      <span>{group.intro}</span>
      {group.about && <><b>What it shows</b><span>{group.about.shows}</span><b>How to use it</b>{group.about.use.map((u) => <span key={u}>{u} </span>)}</>}
    </P1Info>) : null;
  if (!hint && !intro && !market) return null;
  const m = market ? marketWords(market) : null;
  return (
    <div className="p1-root" data-p1="track">
      <p className="p1-hint" role="status">
        {hint ? <span><span className="p1-dot" aria-hidden="true" /><span><b>{group.name}</b> {groupHint(n, open)}</span>{intro}</span>
          : intro ? <span><b>{group.name}</b>{intro}</span> : null}
        {m && (hint || intro) && <span className="p1-hsep" aria-hidden="true">·</span>}
        {m && <span className="p1m-mkt"><span className={"p1-dot " + (m.strong ? "p1m-up" : "p1m-dn")} aria-hidden="true" /><span>{m.text}</span><P1Info label="the broad market line">{m.note}</P1Info></span>}
      </p>
    </div>);
}
