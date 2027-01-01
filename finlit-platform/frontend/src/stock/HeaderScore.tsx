// The top of a stock page, next to the company name: the six FinLit Prism dots (coloured by the shared band rule), the FinLit Prism badge (or, for a plan
// without Prism, a locked Prism chip), and the labelled industry / market cap line. Pure rules are in lib/scoreBands.ts. Research summary, not a recommendation.
import type { ReactNode } from "react";
import { useEffect, useId, useRef, useState } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { bandLegend } from "../lib/prismTechnical";
import "../styles/dash-shared.css";
import "../styles/headerscore.css";
import { BAND_NAME, GOLD_DOTS, PRISM_EDGES, PRISM_LEGEND, badgeFor, badgeView, goldDots, marketCapLine, prismWordBand, type BadgeView, type Plan, type PrismInput } from "../lib/scoreBands";
import { PrismBadge } from "../components/ScoreBadge";
import { OwnModelMark } from "../components/OwnModelMark";
import { TIER } from "../lib/ui";
import { PLAN_FOR_PRISM } from "../lib/planGates";
import { LEVELS, LEVEL_LABEL, useClassification, type Classification } from "../lib/taxonomy";
import type { Profile } from "../lib/api";
import { capFirst } from "../lib/dots";

/** "What do the dots mean?" popover: the six FinLit Prism dots and the colour rule. Closes on Escape or a click elsewhere. */
function DotsLegend() {
  const [open, setOpen] = useState(false);
  const id = "hs-leg-" + useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const box = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    const down = (e: Event) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", key); document.addEventListener("pointerdown", down, true);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("pointerdown", down, true); };
  }, [open]);
  return (
    <span className="hs-leg" ref={box}>
      <button type="button" className="hs-leg-b" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}><Icon name="info" /><span>What do the dots mean?</span></button>
      <div id={id} className="hs-leg-p" role="group" aria-label="What the dots mean" hidden={!open}>
        <>
          <p><b>Six dots from FinLit Prism:</b> the four pillars of Prism Fundamental, then (after the gap) the two technical scores.</p>
          <ul className="hs-leg-g">{GOLD_DOTS.map((d) => <li key={d.key}><span className="hs-dot band-na" data-wide={d.letter.length > 1 || undefined} aria-hidden="true">{d.letter}</span><span><b>{d.name}</b>{": "}{d.what}</span></li>)}</ul>
          <p><b>Financial-health dots (0 to 100):</b></p>
          <ul className="hs-leg-c">{PRISM_LEGEND.map((l) => <li key={l.band}><span className={"hs-sw band-" + l.band} aria-hidden="true" /><b>{BAND_NAME[l.band][0].toUpperCase() + BAND_NAME[l.band].slice(1)}</b>{": "}{l.rule}</li>)}</ul>
          <p><b>Technical dots (−100 to +100):</b> green is a positive trend, orange neutral, red negative, grey not available. {bandLegend()}</p>
          <p>Higher is better for all four pillars; a high Safety index means lower risk. The technical dots describe recent price behaviour and are not part of Prism Fundamental.</p>
          <p className="hs-leg-n">Research summary, not a recommendation.</p>
        </>
      </div>
    </span>
  );
}

/** The six FinLit Prism dots for a plan with Prism: four financial-health, a thin gap, two technical. Null while the report loads. */
export function PrismDots({ prism }: { prism: PrismInput }) {
  const dots = goldDots(prism);
  if (!dots) return null;
  return (
    <div className="hs-dots hs-gold" role="group" aria-label="FinLit Prism dots: the four pillars of Prism Fundamental and the two technical scores">
      <ul>{dots.map((d, i) => <li key={d.key} className={i > 0 && d.group !== dots[i - 1].group ? "hs-gap" : undefined}><span className={"hs-dot band-" + d.band} role="img" data-wide={d.letter.length > 1 || undefined} title={d.label} aria-label={d.label}>{d.letter}</span></li>)}</ul>
      <DotsLegend />
    </div>
  );
}

/** The five words FinLit Prism rates with, strongest first (lib/scoreBands PRISM_EDGES), each in its band's colour (prismWordBand). */
export const PRISM_WORDS = PRISM_EDGES.map(([, w]) => w);
/** Task #542 (item 52, P1): what a plan without FinLit Prism sees where the score is, the first box a new visitor reads: a locked teaser, "FinLit Prism ·
 *  Gold", the five rating words and "See what it says" to the plans (it was "—" on the open example company, and a bare "see plans" chip elsewhere).
 *  `compact` (the slim company bar): the lock line alone. Nothing of the company's own score is in the page. */
export function PrismLock({ compact = false }: { compact?: boolean }) {
  const tip = `FinLit Prism, FinLit's only company score, is part of the ${TIER[PLAN_FOR_PRISM].n} plan.`;
  if (compact) return <Link className="hs-badge band-na hs-lock" to="/plans" title={tip}><Icon name="lock" /><span className="hs-bk">FinLit Prism · {capFirst(TIER[PLAN_FOR_PRISM].n)}</span></Link>;
  return (
    <div className="hs-tz" role="group" aria-label={`FinLit Prism, locked: part of the ${TIER[PLAN_FOR_PRISM].n} plan`}>
      <span className="hs-tz-h"><Icon name="lock" />FinLit Prism · {capFirst(TIER[PLAN_FOR_PRISM].n)}</span>
      <span className="hs-tz-w" aria-label={`It rates every company ${PRISM_WORDS.join(", ")}`}>{PRISM_WORDS.map((w) => <i key={w} data-band={prismWordBand(null, w)}>{w}</i>)}</span>
      <Link className="hs-tz-go" to="/plans" title={tip}>See what it says<Icon name="arrow" /></Link>
    </div>
  );
}

/** The company's FinLit Prism score in the header: the one score badge (task #542, item 54) with "/100", as a whole number (it said 57.9 here and 58 in
 *  the screener for the same score). `compact` is the slim company bar: no "/100", the lock line alone. */
export function ScoreBadge({ view, symbol, compact = false }: { view: BadgeView; symbol: string; compact?: boolean }) {
  if (view.kind === "none") return null;
  if (view.kind === "locked") return <PrismLock compact={compact} />;
  if (view.kind === "prism-none") return <div className="hs-badge band-na"><span className="hs-bk">Prism Fundamental</span><span className="hs-bw">Not rated yet</span><Link className="hs-bl" to={`/prism/${encodeURIComponent(symbol)}`}>Open the Prism page</Link></div>;
  return <PrismBadge score={view.score} label={view.word} provisional={view.provisional} of100={!compact} one size={compact ? "md" : "lg"} />;
}

/** Labelled facts shown to every plan (public): NSE's four levels, each under its own name (task #192: Macro sector, Sector, Industry, Basic
 *  industry; a blank level says why), then Market cap. Until the classification has loaded, or for a company not placed yet, only the industry is
 *  shown, under "Industry" (never two levels joined under one label, as before). */
export function CompanyFacts({ p, cls }: { p: Profile; cls?: Classification | null }) {
  const cap = marketCapLine(p.marketCapCr);
  const rows: ReactNode[] = [];
  if (cls && cls.source) {
    let why = cls.note;   // the reason is written once, under the first blank level
    for (const l of LEVELS) {
      const v = cls[l];
      rows.push(<Row key={l} label={LEVEL_LABEL[l]}>{v ? <span className="hs-t">{v}</span> : <><span className="hs-t hs-na">Not shown</span>{why && <span className="hs-why">{why}</span>}</>}</Row>);
      if (!v) why = null;
    }
  } else if (cls && !cls.source) {
    rows.push(<Row key="industry" label="Industry"><span className="hs-t hs-na">Not classified</span>{cls.note && <span className="hs-why">{cls.note.replace(/^Not classified: /, "")}</span>}</Row>);
  } else {
    const ind = p.industry?.trim() || null;
    if (ind) rows.push(<Row key="industry" label="Industry"><span className="hs-t">{ind}</span></Row>);
  }
  if (!rows.length && !cap) return null;
  return (
    <>
      {rows}
      {cap && <Row label="Market cap"><span className="hs-t">{cap.replace(/^Market cap /, "")}</span></Row>}
    </>
  );
}

/** One labelled row of the company's header block: a fixed label column, the content beside it. */
export function Row({ label, children, className = "", mark }: { label: string; children: ReactNode; className?: string; /** after the label (the own-model mark) */ mark?: ReactNode }) {
  return <div className={"hs-r" + (className ? " " + className : "")}><span className="hs-l">{label}{mark}</span><div className="hs-c">{children}</div></div>;
}

/** Next to the company name: the six FinLit Prism dots for a plan with Prism (and an administrator); none for other plans (the header's Prism chip is locked). */
export function NameDots({ plan, admin, prism }: { plan: Plan; admin: boolean; prism: PrismInput }) {
  return badgeFor(plan, admin) === "prism" ? <PrismDots prism={prism} /> : null;
}

/** Under the company name: the FinLit Prism badge (or the locked Prism chip) and the labelled industry / market cap chips. `plan` is the effective plan. */
export function SubLine({ profile, plan, admin, prism }: { profile: Profile; plan: Plan; admin: boolean; prism: PrismInput }) {
  const view = badgeView(plan, admin, prism);
  const cls = useClassification(profile.symbol).data;
  return (
    <>
      <Row label="Prism Fundamental" mark={<OwnModelMark />}><ScoreBadge view={view} symbol={profile.symbol} /></Row>
      <CompanyFacts p={profile} cls={cls} />
    </>
  );
}
