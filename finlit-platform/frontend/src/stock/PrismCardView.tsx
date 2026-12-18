// FinLit Prism card on the stock page, the drawing of its two sections: "Fundamental analysis" (a segmented score ring, one equal arc per component
// coloured by its band, and one card per component) and "Technical analysis" (the short-term and long-term panels and the trend alignment).
// Everything shown is read from the stored report (rating, technicalAssessment); the rules (words, bands, captions) are in prismCardLogic.ts and lib/.
// Meaning is always in words and shapes (the status word, the number, the arrows); colour only decorates. The ring and the bars are hidden from screen
// readers because every component and horizon carries its numbers and words in its own accessible name. Styles: styles/prism-card.css (classes pcx-*).
import { useEffect, useId, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Icon } from "../lib/icons";
import { BAND_RULE, bandInk, bandVar, partHint, prismWordBand, trendBand as toneBand, type ScoreBand } from "../lib/scoreBands";
import { TECH_NOTE, bandWidths, fmtScore, ratingWord, scalePos, trendAlignment, type TechAssessment, type TechHorizon, type TrendTone, type VerdictTone } from "../lib/prismTechnical";
import { TICKS, zoneBg } from "../components/prism/shared/PartTile";
import { LABEL, type PrismLatest } from "./PrismCard";
import { PrismTechRow, TechAsOf } from "./PrismTechRow";
import { PART_LINE, SCORE_NOTE_WITH_TECH, TECH_SUBTITLE, alignSentence, arcPath, basedOn, fmtNum, fundSubtitle, horizonCaption, horizonLabel, partTip, partWord, polar, ringArcs, signalsLine, techEdgePos, type CardPart } from "./prismCardLogic";
import { InfoButton } from "../components/InfoButton";
import { Info } from "../components/Info";

const SHAPE: Record<TrendTone, string> = { strongpos: "▲▲", pos: "▲", neutral: "◆", neg: "▼", strongneg: "▼▼", na: "–" };
const VSHAPE: Record<VerdictTone, string> = { pos: "▲", mixed: "◆", neg: "▼", na: "–" };
const vBand = (t: VerdictTone): ScoreBand => (t === "pos" ? "hi" : t === "mixed" ? "mid" : t === "neg" ? "lo" : "na");

/** A tip whose "i" sits within this many pixels of the window's right edge opens to the left (task #220, README 1.5), so it is never cut off. */
export const TIP_ROOM = 340;
export const nearRightEdge = (left: number, width = typeof innerWidth === "number" ? innerWidth : 0) => left - 8 + TIP_ROOM > width - 12;
/** A small "i" that explains itself on hover and on keyboard focus. The text is also its accessible name. Near the right edge it opens to the left. */
/** Task #230: the right edge the open tip must stay inside: the window, or the nearest box that clips its overflow (a card), whichever is nearer. */
export function clipRight(el: Element): number {
  let right = typeof innerWidth === "number" ? innerWidth : 0;
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    const o = getComputedStyle(p); if (/hidden|clip|auto|scroll/.test(`${o.overflowX} ${o.overflow}`)) { right = Math.min(right, p.getBoundingClientRect().right); break; }
  }
  return right;
}

export function InfoTip({ text, end = false }: { text: string; end?: boolean }) {
  const [near, setNear] = useState(false), ref = useRef<HTMLButtonElement>(null);
  const check = () => { const el = ref.current; if (el && el.getBoundingClientRect().width) setNear(nearRightEdge(el.getBoundingClientRect().left, clipRight(el))); };
  // on load and resize as well as on hover: a hidden tip that opens to the right must never widen the page (README 1.5)
  useEffect(() => { check(); addEventListener("resize", check); return () => removeEventListener("resize", check); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #542 (M28): the site's one info button; its tip is drawn by CSS on hover and focus, as before
  return <InfoButton ref={ref} className={"pcx-i" + (end || near ? " end" : "")} label={text} onMouseEnter={check} onFocus={check} after={<span className="pcx-tip" aria-hidden="true">{text}</span>} />;
}

/* ------------------------------------------------------------------ the segmented ring */
const C = 80, RA = 64, SW = 10, CAP = ((SW / 2) / RA) * (180 / Math.PI);   // centre, radius, stroke width, and the angle a round cap adds at each end

/** `plain` (task #532 S1): the ring shows the score and its word without "/ 100" (number and word at y 89 and 106); "0 to 100" is in the section header. */
export function SegRing({ parts, score, word, tone, hot, onHot, example = false, plain = false }: { parts: CardPart[]; score: number | null; word: string; tone: ScoreBand; hot: string | null; onHot: (k: string | null) => void; example?: boolean; plain?: boolean }) {
  const id = "pcr" + useId().replace(/[^a-zA-Z0-9]/g, "");
  const arcs = ringArcs(parts.map((p) => ({ key: p.key, value: p.value })), 9);
  // task #725 (change 2): the word under the number (AVERAGE) is drawn in the ring's 160-unit box, so a ring shown smaller than 160 px drew it under
  // 11 px (9.8 px on the report). The ring's drawn scale is kept in --pcx-k (160 / its width), and the word's size never renders below 11 px.
  const ringRef = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = ringRef.current; if (!el || typeof ResizeObserver === "undefined") return;
    const fit = () => { const w = el.getBoundingClientRect().width; if (w > 0) el.style.setProperty("--pcx-k", (160 / w).toFixed(3)); };
    fit(); const ro = new ResizeObserver(fit); ro.observe(el); return () => ro.disconnect();
  }, []);
  return (
    <span className="pcx-ring" aria-hidden="true" ref={ringRef}>
      <svg viewBox="0 0 160 160">
        <defs><radialGradient id={`${id}d`} cx=".5" cy=".3" r=".85"><stop offset="0" stopColor="var(--dk-disc-1)" /><stop offset=".6" stopColor="var(--dk-disc-2)" /><stop offset="1" stopColor="var(--dk-disc-3)" /></radialGradient></defs>
        {Array.from({ length: 60 }, (_, i) => { const [x0, y0] = polar(C, C, 77.5, i * 6), [x1, y1] = polar(C, C, i % 5 === 0 ? 73.5 : 75.5, i * 6); return <line key={i} className={"pcx-tk" + (i % 5 === 0 ? " maj" : "")} x1={x0.toFixed(2)} y1={y0.toFixed(2)} x2={x1.toFixed(2)} y2={y1.toFixed(2)} />; })}
        {arcs.map((a, i) => {
          const s = a.a0 + CAP, e = Math.max(s + 0.5, a.a1 - CAP), v = a.value ?? 0;
          const [kx, ky] = polar(C, C, RA, s + ((e - s) * v) / 100);
          const p = parts[i];
          return (
            <g key={a.key} className={"pcx-arc" + (hot === a.key ? " hot" : "")} style={{ "--pc": bandVar(a.band), "--i": i } as CSSProperties} onMouseEnter={() => onHot(a.key)} onMouseLeave={() => onHot(null)}>
              <title>{partTip(p.name, p.value, partWord(p.value)[0])}</title>
              <path className="pcx-hit" d={arcPath(C, C, RA, s, e)} />
              <path className="pcx-trk" d={arcPath(C, C, RA, s, e)} />
              {v > 0 && <><path className="pcx-fill" d={arcPath(C, C, RA, s, e)} pathLength={100} strokeDasharray={`${v} 100`} /><circle className="pcx-knob" cx={kx.toFixed(2)} cy={ky.toFixed(2)} r="3" /></>}
            </g>
          );
        })}
        <circle className="pcx-disc" cx={C} cy={C} r="49" fill={`url(#${id}d)`} />
        <circle className="pcx-disc2" cx={C} cy={C} r="44" />
        {score == null
          ? <><text className="pcx-nr" x={C} y={C + 4} textAnchor="middle">Not rated</text><text className="pcx-of" x={C} y={C + 20} textAnchor="middle">{example ? "EXAMPLE" : "NO SCORE"}</text></>
          : plain && !example ? <><text className={"pcx-num band-" + tone} x={C} y={C + 9} textAnchor="middle">{score.toFixed(1)}</text><text className={"pcx-wd band-" + tone} x={C} y={C + 26} textAnchor="middle">{word.toUpperCase()}</text></>
          : <><text className={"pcx-num band-" + tone} x={C} y={C + 6} textAnchor="middle">{score.toFixed(1)}</text><text className="pcx-of" x={C} y={C + 21} textAnchor="middle">{example ? "EXAMPLE" : "/ 100"}</text>{!example && <text className={"pcx-wd band-" + tone} x={C} y={C + 35} textAnchor="middle">{word.toUpperCase()}</text>}</>}
      </svg>
    </span>
  );
}

/* ------------------------------------------------------------------ one component card */
function CardRing({ value, band }: { value: number | null; band: ScoreBand }) {
  const v = value == null ? 0 : Math.max(0, Math.min(100, value));
  return (
    <span className="pcx-cr" aria-hidden="true">
      <svg viewBox="0 0 38 38"><circle className="pcx-cr-bg" cx="19" cy="19" r="15" />{v > 0 && <circle className="pcx-cr-fg" cx="19" cy="19" r="15" pathLength={100} strokeDasharray={`${v} 100`} />}</svg>
      <b className={"band-" + band}>{value == null ? "—" : fmtNum(value)}</b>
    </span>
  );
}

/** The thin scale bar: soft zones per label band, the coloured fill up to the score, tick marks at the label edges (35, 50, 65, 80) and a marker. */
export function ScaleBar({ value, ticks = TICKS }: { value: number | null; ticks?: number[] }) {
  const v = value == null ? 0 : Math.max(0, Math.min(100, value));
  return (
    <span className="pcx-bar" aria-hidden="true" style={{ background: zoneBg(ticks) }}>
      <i className="pcx-bar-fill" style={{ width: `${v}%` }} />
      {ticks.map((t) => <u key={t} style={{ left: `${t}%` }} />)}
      {value != null && <em style={{ left: `${v}%` }} />}
    </span>
  );
}

/** Task #532 S2: the score scale, drawn like the technical trend bars and with their classes: five zones at the real widths of the five words (Poor under
 *  35, Weak 35 to 49, Average 50 to 64, Healthy 65 to 79, Strong 80 and above), ticks where the word changes, the score's zone lit ("on"), the knob at
 *  the score and "Poor · Average · 50 · Strong" under it. No fill from 0 (it would cover the zones). Hidden from screen readers: the ring's group reads
 *  the score out. A scale under 240 px wide names its middle "50" alone (a container query in styles/task532b.css). */
export const SCALE_ZONES = [35, 15, 15, 15, 20];
export const SCALE_TICKS = [35, 50, 65, 80];
/** The zone (1 to 5) a score is in: 1 under 35, 2 for 35 to 49, 3 for 50 to 64, 4 for 65 to 79, 5 for 80 and above; null without a score. */
export const scaleZone = (score: number | null | undefined): number | null => (score == null || Number.isNaN(score) ? null : score < 35 ? 1 : score < 50 ? 2 : score < 65 ? 3 : score < 80 ? 4 : 5);
export function ScoreScale({ score, band }: { score: number | null; band: ScoreBand }) {
  const z = scaleZone(score), v = score == null ? null : Math.max(0, Math.min(100, score));
  return (
    <div className="pzb" aria-hidden="true" style={{ "--pc": bandVar(band) } as CSSProperties}>
      <span className="pcx-sc pzb-sc">
        <span className="pcx-zones">{SCALE_ZONES.map((w, i) => <i key={i} className={"z" + (i + 1) + (z === i + 1 ? " on" : "")} style={{ width: `${w}%` }} />)}</span>
        {SCALE_TICKS.map((t) => <u key={t} style={{ left: `${t}%` }} />)}
        {v != null && <em style={{ left: `${v}%` }} />}
      </span>
      <span className="pcx-sl pzb-sl"><span>Poor</span><span><span className="pzb-w">Average · </span>50</span><span>Strong</span></span>
    </div>
  );
}

/** `row` (task #532 B5, D6): the pillar as one row of the side-by-side Prism box. What it measures is not drawn there, so it goes into its hover note and
 *  its spoken label ("… Measures: Sales and profit growth, steadiness and margins."). `info` (task #660, row 13-i4; the company report only): the shared
 *  i button after the name, opening what the part measures and which way is better (the text its spoken label already carries). */
export function PartCard({ p, index, hot, onHot, last, example, row = false, info = false }: { p: CardPart; index: number; hot: string | null; onHot: (k: string | null) => void; last: boolean; example: boolean; row?: boolean; info?: boolean }) {
  const band = prismWordBand(p.value), [word, tone] = partWord(p.value), hint = partHint(p.key), line = PART_LINE[p.key] ?? "";
  const measures = row && line ? ` Measures: ${line}.` : "";
  const tip = partTip(p.name, p.value, word) + measures;
  return (
    <div className={"pcx-card band-" + band + (hot === p.key ? " hot" : "")} role="group" tabIndex={0} aria-label={partTip(p.name, p.value, word) + (hint ? " " + hint.long : "") + measures + (example ? " Example numbers." : "")}
      style={{ "--pc": bandVar(band), "--i": index } as CSSProperties} onMouseEnter={() => onHot(p.key)} onMouseLeave={() => onHot(null)} onFocus={() => onHot(p.key)} onBlur={() => onHot(null)}>
      <span className="pcx-ct"><CardRing value={p.value} band={band} /></span>
      <h5>{p.name}{info && line ? <Info g={{ key: "part-" + p.key, label: p.name, what: line + ".", read: hint?.long }} /> : null}</h5>
      {!row && <p className="pcx-d">{line}</p>}
      <span className={"dk-st pcx-chip " + tone} title={`${word}. ${BAND_RULE}`} style={band === "na" ? undefined : ({ "--tc": bandInk(band) } as CSSProperties)}>{word}</span>
      {hint && <span className="pcx-hint">{p.key === "risk" ? "Higher = lower risk" : hint.short}</span>}
      <ScaleBar value={p.value} />
      <span className={"pcx-tip" + (last ? " end" : "")} aria-hidden="true">{tip}</span>
    </div>
  );
}

/* ------------------------------------------------------------------ section 1: Fundamental analysis */
const COUNT: Record<number, string> = { 2: "two", 3: "three", 4: "four", 5: "five", 6: "six" };
/** Task #532 S4: over the component cards, the parts named as what the score is made of ("Made of four pillars · each is one arc of the ring"). */
export function PillarsHead({ n, className = "pcx-pk" }: { n: number; className?: string }) {
  return <p className={className}><b>Made of {COUNT[n] ?? n} pillars</b><span>each is one arc of the ring</span></p>;
}

/** `report` (task #532, the company report's card only; the Prism page keeps its own drawing): S1 the ring without "/ 100", S3 the caption, its note and
 *  the score scale in one column beside the ring (.pcx-rt), S4 "Made of four pillars · each is one arc of the ring" over the component cards. */
export function FundamentalSection({ r, parts, example = false, report = false, infos = false, children }: { r: PrismLatest["rating"]; parts: CardPart[]; example?: boolean; report?: boolean; /** an i on each component card (task #660, 13-i4: the company report) */ infos?: boolean; /** the status words under the ring (rated or provisional, coverage, the reason when not rated) */ children?: ReactNode }) {
  const [hot, setHot] = useState<string | null>(null);
  const rated = r.status !== "NOT RATED" && r.final != null, [word] = LABEL[r.label];
  const techIn = parts.some((p) => p.key === "technical");
  const n = parts.length, hasRisk = parts.some((p) => p.key === "risk"), tone = rated ? prismWordBand(r.final, r.label) : "na";
  const cap = <p className="pcx-cap">Prism Fundamental<InfoTip text={`The total of the component scores. Each arc is one component; the coloured part shows its score. ${BAND_RULE}`} /></p>;
  const bo = <p className="pcx-bo">{basedOn(n, hasRisk)}</p>;
  return (
    <section className="pcx-sec fund" aria-label={techIn ? "Prism Fundamental and its components" : "Fundamental analysis"}>
      <header className="pcx-sh">
        <span className="pcx-ic" aria-hidden="true"><Icon name="coins" /></span>
        <div className="pcx-ht"><h3>{techIn ? "Prism Fundamental" : "Fundamental analysis"}</h3><p>{fundSubtitle(n)}</p></div>
        {techIn && <p className="pcx-note"><Icon name="info" /><span>{SCORE_NOTE_WITH_TECH}</span></p>}
      </header>
      <div className="pcx-fb">
        <div className="pcx-rc">
          <SegRing parts={parts} score={rated ? (r.final as number) : null} word={word} tone={tone} hot={hot} onHot={setHot} example={example} plain={report} />
          {report ? <div className="pcx-rt">{cap}{bo}<ScoreScale score={rated ? (r.final as number) : null} band={tone} /></div> : <>{cap}{bo}</>}
        </div>
        <div className="pcx-cs">
          {report && !techIn ? <PillarsHead n={n} /> : <h4>{techIn ? "Components" : "Fundamental components"}</h4>}
          <div className="pcx-grid" style={{ "--n": n } as CSSProperties} role="group" aria-label={example ? "The components of Prism Fundamental (example numbers)" : "The components of Prism Fundamental"}>
            {parts.map((p, i) => <PartCard key={p.key} p={p} index={i} hot={hot} onHot={setHot} last={i === parts.length - 1} example={example} info={infos} />)}
          </div>
        </div>
        {children && <div className="pcx-fs">{children}</div>}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ section 2: Technical analysis */
function HorizonPanel({ title, h, index }: { title: string; h: TechHorizon; index: number }) {
  const w = ratingWord(h.rating, h.score), has = h.score != null, band = toneBand(w.tone), cap = horizonCaption(h), sig = signalsLine(h), widths = bandWidths(), edges = techEdgePos();
  return (
    <div className={"pcx-hz " + w.tone} role="group" aria-label={horizonLabel(title, h)} style={{ "--pc": bandVar(band), "--i": index } as CSSProperties}>
      <div className="pcx-hh">
        <div className="pcx-hn"><h4>{title}</h4>{cap && <small>{cap}</small>}</div>
        <span className={"pcx-badge band-" + band}>{has ? fmtScore(h.score) : "—"}</span>
        <span className="pcx-hw" style={has ? ({ "--tc": bandInk(band) } as CSSProperties) : undefined}><i aria-hidden="true">{SHAPE[w.tone]}</i>{w.word}</span>
      </div>
      <span className="pcx-sc" aria-hidden="true">
        <span className="pcx-zones">{widths.map((x, i) => <i key={i} className={"z" + (i + 1)} style={{ width: `${x}%` }} />)}</span>
        {edges.map((e) => <u key={e} style={{ left: `${e}%` }} />)}
        {/* task #216 (README 2.2): the bar fills from 0 to the reading, green above 0 and red below, with a mark at 0 */}
        {has && <b className={"pcx-tfill " + ((h.score ?? 0) >= 0 ? "up" : "down")} style={{ left: `${Math.min(scalePos(0), scalePos(h.score))}%`, width: `${Math.abs(scalePos(h.score) - scalePos(0))}%` }} />}
        <s className="pcx-zero" style={{ left: `${scalePos(0)}%` }} />
        {has && <em style={{ left: `${scalePos(h.score)}%` }} />}
      </span>
      <span className="pcx-sl" aria-hidden="true"><span>Strong downtrend</span><span>Sideways · 0</span><span>Strong uptrend</span></span>
      {sig && <p className={"pcx-sg" + (h.availableCount < h.requiredCount ? " warn" : " all")}><Icon name={h.availableCount < h.requiredCount ? "info" : "check"} />{sig}</p>}
    </div>
  );
}

/** `bare` (task #220, README 3.2): only the two trend cards and the alignment card, with `after` under the alignment card; the Prism report's 02
 *  renders this same component again instead of a copy. */
/** `foot` (task #328, developer file 27 change 1): the card's "Updated …" date and the full-report button close the technical panel, not a row of their own. */
/** `alignTip` (task #660 part X, row 14-if): false drops the Trend alignment i, for the Prism report's repeat of the card (the card above keeps the one i). */
export function TechnicalSection({ a, report, onRecalculate, busy, bare = false, after, foot, alignTip = true }: { a: TechAssessment | null; report: PrismLatest; onRecalculate?: () => void; busy?: boolean; bare?: boolean; after?: ReactNode; foot?: ReactNode; alignTip?: boolean }) {
  const al = a ? trendAlignment(a.shortTerm.score, a.longTerm.score) : null;
  return (
    <section className="pcx-sec tech" aria-label="Technical analysis, separate from Prism Fundamental">
      {!bare && <header className="pcx-sh">
        <span className="pcx-ic" aria-hidden="true"><Icon name="line" /></span>
        <div className="pcx-ht"><h3 className="pcx-hrow">Technical <span className="pcx-nw">analysis<InfoTip text={TECH_NOTE} /></span></h3><p>{TECH_SUBTITLE}</p></div>
      </header>}
      {a ? (
        <>
          <div className="pcx-tp" role="group" aria-label="Technical view, separate from Prism Fundamental: short term and long term">
            <HorizonPanel title="Technical short term" h={a.shortTerm} index={0} />
            <HorizonPanel title="Technical long term" h={a.longTerm} index={1} />
          </div>
          {al && (
            <div className={"pcx-al " + al.tone} role="group" aria-label={`Trend alignment: ${al.label}. ${alignSentence(al)}`} style={{ "--pc": bandVar(vBand(al.tone)) } as CSSProperties}>
              <span className="pcx-ai" aria-hidden="true"><Icon name="bars" /></span>
              <span className="pcx-ak">Trend alignment{alignTip && <InfoTip text={al.rule} />}</span>
              <span className="pcx-asp" aria-hidden="true" />
              <span className="pcx-ash" aria-hidden="true">{VSHAPE[al.tone]}</span>
              <span className="pcx-at"><b>{al.label}</b><small>{alignSentence(al)}</small></span>
            </div>
          )}
          {after}
          {!bare && <TechAsOf asOf={report.technical?.asOf ?? a.asOf} stale={report.technical?.stale} refreshing={report.technical?.refreshing} />}
        </>
      ) : <div className="pcx-tq"><PrismTechRow report={report} onRecalculate={onRecalculate} busy={busy} /></div>}
      {foot}
    </section>
  );
}

/** Task #532 B5 (the side-by-side Prism box): the card's own two technical blocks side by side, then trend alignment on one line: icon, name, its i
 *  (which now also carries the alignment's sentence), the mark and the reading. The sentence stays in the group's spoken label. */
export function TechCompact({ a }: { a: TechAssessment }) {
  const al = trendAlignment(a.shortTerm.score, a.longTerm.score);
  return (
    <>
      <div className="pzs-tw">
        <div className="pcx-tp" role="group" aria-label="Technical view, separate from Prism Fundamental: short term and long term">
          <HorizonPanel title="Technical short term" h={a.shortTerm} index={0} />
          <HorizonPanel title="Technical long term" h={a.longTerm} index={1} />
        </div>
      </div>
      {al && (
        <div className={"pcx-al " + al.tone} role="group" aria-label={`Trend alignment: ${al.label}. ${alignSentence(al)}`} style={{ "--pc": bandVar(vBand(al.tone)) } as CSSProperties}>
          <span className="pcx-ai" aria-hidden="true"><Icon name="bars" /></span>
          <span className="pcx-ak">Trend alignment<InfoTip text={`${alignSentence(al)} ${al.rule}`} end /></span>
          <span className="pcx-ash" aria-hidden="true">{VSHAPE[al.tone]}</span>
          <span className="pcx-at"><b>{al.label}</b></span>
        </div>
      )}
    </>
  );
}

/** The loading shape: the same two sections, empty. */
export function CardSkeleton() {
  return (
    <div className="pcx-skel" aria-hidden="true">
      <div className="pcx-skel-sec"><div className="skeleton s-line" /><div className="pcx-skel-fb"><div className="skeleton s-ring" /><div className="pcx-skel-grid">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton s-card" />)}</div></div></div>
      <div className="pcx-skel-sec"><div className="skeleton s-line" /><div className="pcx-skel-grid two"><div className="skeleton s-panel" /><div className="skeleton s-panel" /></div></div>
    </div>
  );
}
