// Mutual Fund Score cell of a table row (funds list, ETF list): the number with its colour band and label; a lock below Gold; the specific reason where there is no score.
import { useRef } from "react";
import { useInfoPop } from "../components/Info";
import { Icon } from "../lib/icons";
import "../styles/task374.css";   // task #374: the "i" on a missing score
import { GROWTH_SCORE_LABEL, PLAN_SCORE_NOTE } from "../lib/mf";
import { bandOf, partPop, partTip, scoreText, wordBand, type ScoreItem } from "../lib/mfScore";
import { FundScoreBadge, fundBadgeParts } from "../components/ScoreBadge";
import "../styles/mf.css";
import "../styles/task358.css";   // task #358: the four parts in the score cell
import "../styles/task371.css";   // task #371: a bigger score and parts; each part names itself on hover, focus or tap (task #378: its figure too, below the letters)

/** Task #374 (team, 24 Nov 2026): a missing score shows an "i"; hovering, focusing or tapping it names why, in the team's words first ("Missing data from
 *  AMFI", or for an ETF "Scoring not available"), then the specific reason. */
export const missingScoreHead = (etf: boolean) => (etf ? "Scoring not available" : "Missing data from AMFI");
import { InfoButton } from "../components/InfoButton";
export const missingScoreTip = (etf: boolean, reason: string) => `${missingScoreHead(etf)}. ${reason}`;

/** Task #440 (team, 28 Nov 2026: "'i' box is getting hidden inside the columns"): the explanation was a CSS box drawn inside the score's table cell. A
 *  stopped scheme's cells are faded with opacity (mf.css, mfscreen.css), and opacity makes every cell its own layer, so the next cells (NAV, returns) and
 *  the frozen Scheme column were painted over the box, the box was faded too, and on a phone the table's sideways-scroll box cut it off. The i now opens
 *  the site's shared explanation popover (components/Info.tsx: drawn once at the page's top level, fixed, placed whole inside the window by
 *  lib/floating.ts), so no cell, column or scroll box can cover or cut it. Hover, keyboard focus and a tap open it, as for every other i; Escape closes it;
 *  a tap keeps it open until a tap outside it (task #398). */
function NoScoreI({ head, reason }: { head: string; reason: string }) {
  const show = useInfoPop();
  const touch = useRef(false);
  const g = { key: "mf-noscore", label: head, what: reason };
  return <InfoButton className="mf-na-i" data-tip={`${head}. ${reason}`} label={`No score. ${head}. ${reason}`}
    onPointerDown={(e) => { touch.current = e.pointerType === "touch"; }}
    onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)} onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)}
    onClick={(e) => { e.stopPropagation(); show(g, e.currentTarget, touch.current); }} />;
}
export const isEtfCategory = (category?: string | null) => /\bETFs?\b/i.test(category ?? "");

export function ScoreCell({ item, locked, why, loading = false, etf = false, bare = false, quietInherited = false }: { item?: ScoreItem; locked: boolean; why: string; loading?: boolean; etf?: boolean;
  /** task #451 (the Mutual Fund Screener): no "Growth option's score" line under an IDCW row's score (upright like every figure, founder 3 Dec 2026: "Put in a
   *  uniform way"); task #519 (team, 5 Dec 2026): no small "G" after it either. The words stay in the hover text and for screen readers, and the note under the
   *  screener's table says an IDCW row's score is its Growth option's. */ quietInherited?: boolean;
  /** task #430 (the Mutual funds list): the figure only, no words under it ("Average", "Growth option's score", "provisional", "not rated"); the words stay
   *  in the cell's hover text and are read out to screen readers. The four part letters stay (the team asked for them, tasks #358 and #378). */ bare?: boolean }) {
  if (locked) return <span className="mf-na" title="The Mutual Fund Score is part of the Gold plan."><Icon name="lock" /><span className="sr-only">Locked: Gold plan</span></span>;
  if (loading && !item) return <span className="mf-na" aria-busy="true"><span className="sr-only">Loading</span>…</span>;
  if (!item || item.final == null) { const isEtf = etf || !!item?.symbol;
    return <span className="mf-na mf-na-x"><span aria-hidden="true">—</span>{item?.status === "NOT RATED" && (bare ? <span className="sr-only">not rated</span> : <small>not rated</small>)}
      <NoScoreI head={missingScoreHead(isEtf)} reason={item?.reason || why} /></span>; }
  const band = bandOf(item.final);
  const inh = item.inherited;   // task #281: an IDCW row shows its same-plan Growth option's score, labelled as that option's
  return <span className="mfs-cell" title={`${inh ? `${GROWTH_SCORE_LABEL} (${inh.name}). ${inh.why} ` : ""}${item.label}${item.status === "PROVISIONAL" ? ", provisional" : ""}. ${PLAN_SCORE_NOTE} Describes the past; not a recommendation.`}>
    {/* task #542 (item 54): the one score badge, number then word, a whole number; the Mutual funds list keeps the figure alone (task #430), the same
        whole number in the same band colour. The badge takes no hover text of its own, so the cell's (which names an IDCW row's Growth option) shows on
        the number too; an IDCW row's stand-in score keeps its marker (mfs-pv-inh, task #451: upright like every figure). */}
    {bare ? <><b className={"mfs-pv b-" + band + (inh && quietInherited ? " mfs-pv-inh" : "")}>{fundBadgeParts(item.final, item.label).n}</b>
      <span className="sr-only">{item.label}{item.status === "PROVISIONAL" ? ", provisional" : ""}{inh ? `, ${GROWTH_SCORE_LABEL}` : ""}</span></>
      : <><FundScoreBadge score={item.final} label={item.label} provisional={item.status === "PROVISIONAL"} size="sm" title={null}
        className={inh && quietInherited ? "mfs-pv-inh" : undefined} />{inh && (quietInherited ? <span className="sr-only">, {GROWTH_SCORE_LABEL}</span> : <small className="mfs-inh">{GROWTH_SCORE_LABEL}</small>)}</>}
    <Parts parts={item.pillars} scores={item.pillarScores} /></span>;
}

/** Task #358 (team, 23 Nov 2026): the four parts inside the score cell (no extra column): P R C Q, each coloured by its word (Strong, Fair, Weak).
 *  Task #378 (team, 25 Nov 2026: "still the scores are not seen"): each letter names its part, its own figure out of 100 and its word, on hover, focus or tap
 *  and for screen readers ("Performance 42.0 / 100 · Weak").
 *  Task #696 (Chinmay, 13 Dec 2026: "when hovered then each pillars shall show the score properly of that pillar and pillar name professionally"): the box
 *  was drawn with CSS inside the table cell and, since task #624 (MF-13), opened beside the letters, in the NAV column, whose cell painted over it (the same
 *  trap as task #440's i). Each letter now opens the site's shared explanation box (components/Info.tsx: drawn once at the page's top level, placed whole
 *  inside the window), with the part's name as its heading, what the part looks at, its score out of 100 and its reading (lib/mfScore partPop). Hover,
 *  keyboard focus and a tap open it, as for every i; a tap keeps it open until a tap outside it; Escape closes it. Gold only, like the score itself. */
const PARTS: { key: string; letter: string; name: string }[] = [
  { key: "performance", letter: "P", name: "Performance" }, { key: "risk", letter: "R", name: "Risk" }, { key: "cost", letter: "C", name: "Cost" }, { key: "quality", letter: "Q", name: "Quality" },
];
export function Parts({ parts, scores }: { parts?: Record<string, string | null> | null; scores?: Record<string, number | null> | null }) {
  const show = useInfoPop();
  const touch = useRef(false);
  if (!parts || !PARTS.some((p) => parts[p.key])) return null;
  const tips = PARTS.map((p) => partTip(p.name, parts[p.key], scores?.[p.key]));
  // title="" keeps the whole cell's long hover text from showing on top of the box; focusable, so the keyboard reaches each letter.
  return (
    <span className="mfs-parts" role="group" aria-label={`The four parts. ${tips.join("; ")}.`}>
      {PARTS.map((p, i) => {
        const g = partPop(p.key, p.name, parts[p.key], scores?.[p.key]);
        return <i key={p.key} className={"mfs-part b-" + wordBand(parts[p.key])} tabIndex={0} title="" aria-label={tips[i]}
          onPointerDown={(e) => { touch.current = e.pointerType === "touch"; }}
          onMouseEnter={(e) => show(g, e.currentTarget)} onMouseLeave={() => show(null)} onFocus={(e) => show(g, e.currentTarget)} onBlur={() => show(null)}
          onClick={(e) => { e.stopPropagation(); show(g, e.currentTarget, touch.current); }}>{p.letter}</i>;
      })}
    </span>);
}

/** A small band-coloured chip with the score next to a fund's name (Gold only: with no score, or below Gold, nothing is drawn and no value is in the page). */
export function ScoreChip({ item }: { item?: Pick<ScoreItem, "final" | "label" | "status" | "inherited"> }) {
  if (!item || item.final == null) return null;
  const band = bandOf(item.final);
  return <span className={"mfs-chip b-" + band} title={`${item.inherited ? GROWTH_SCORE_LABEL : "Mutual Fund Score"} ${scoreText(item.final)}: ${item.label}${item.status === "PROVISIONAL" ? ", provisional" : ""}. ${PLAN_SCORE_NOTE} Describes the past; not a recommendation.`}>{fundBadgeParts(item.final, item.label).n}<span className="sr-only"> {item.label}</span></span>;
}
