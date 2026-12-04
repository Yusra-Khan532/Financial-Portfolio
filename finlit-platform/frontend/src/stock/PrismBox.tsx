// Task #532 B5, B6 (dev pack 44c): the FinLit Prism box of the side-by-side layout. It is the Prism card itself in a column: the same section classes
// ("report dk-card", which set the card's colour variables), the same parts (header, AI summary, the ring with its own gradient id, the score scale, the
// four component cards as pillar rows, the two technical blocks and trend alignment) and the same data (the stored report, read once with the card's
// query). "Show the Prism card" opens the full card under the two columns ("Hide the Prism card" closes it); it is not remembered.
// A plan without Prism (a visitor) sees what the full card shows today: the Gold lock over example numbers marked as an example, and the same unlock panel.
// Describes, never advises: the foot carries the card's disclaimer. Styles: styles/task532b.css (§7).
import { useContext, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { useGold } from "../lib/premium";
import { Gate, OpenAccess } from "../components/Gate";
import { buttonClass } from "../components/ui";
import { parseTechnical, TECH_NOTE } from "../lib/prismTechnical";
import { PLAN_FOR_PRISM } from "../lib/planGates";
import { prismWordBand } from "../lib/scoreBands";
import { LABEL, STATUS, prismSummary, usePrismLatest, type PrismCardState, type PrismLatest } from "./PrismCard";
import { EXAMPLE, StatusWords, partsOf, prismCalcLabel } from "./PrismCompare";
import { InfoTip, PartCard, PillarsHead, ScoreScale, SegRing, TechCompact } from "./PrismCardView";
import { PrismAiSummary } from "./PrismAiSummary";
import { BAND_RULE } from "../lib/scoreBands";
import { PRISM_NOTE, PRISM_POINTS } from "./prismWords";
import { TECH_SUBTITLE, fundSubtitle } from "./prismCardLogic";
import { dateIN } from "../lib/format";

/** The bracket that joins the ring to the four pillars it is made of. */
const Join = () => <span className="pzs-join" aria-hidden="true"><svg viewBox="0 0 24 100" preserveAspectRatio="none"><path d="M22 2 C12 2 12 2 12 12 L12 44 C12 50 8 50 2 50 C8 50 12 50 12 56 L12 88 C12 98 12 98 22 98" fill="none" stroke="currentColor" strokeWidth="1.5" vectorEffect="non-scaling-stroke" /></svg></span>;

/** Fundamental analysis · 0 to 100: the ring, the score scale and its caption, a bracket, the four pillar rows. One hovered state for the ring and the rows. */
function FundBox({ r, example = false, status }: { r: PrismLatest["rating"]; example?: boolean; status?: ReactNode }) {
  const [hot, setHot] = useState<string | null>(null);
  const { parts } = partsOf(r);
  const rated = r.status !== "NOT RATED" && r.final != null, tone = rated ? prismWordBand(r.final, r.label) : "na";
  const n = parts.length;
  return (
    <div className="pzs-fund">
      <header className="pcx-sh">
        <span className="pcx-ic" aria-hidden="true"><Icon name="coins" /></span>
        <div className="pcx-ht"><h3>Fundamental analysis</h3><p>0 to 100<InfoTip text={fundSubtitle(n)} /></p></div>
      </header>
      {status && <div className="pcx-fs">{status}</div>}
      <div className="pzs-fb" role="group" aria-label={example ? "Example numbers, to show the layout." : prismSummary(r)}>
        <div className="pzs-score">
          <SegRing parts={parts} score={rated ? (r.final as number) : null} word={LABEL[r.label][0]} tone={tone} hot={hot} onHot={setHot} example={example} plain />
          <ScoreScale score={rated ? (r.final as number) : null} band={tone} />
          <p className="pzs-cap">Cumulative fundamental score<InfoTip text={`The total of the component scores. Each arc is one component; the coloured part shows its score. ${BAND_RULE}`} /></p>
          <p className="pzs-hint">Higher is better</p>
        </div>
        <Join />
        <div className="pzs-pl">
          <PillarsHead n={n} className="pzs-pk" />
          <div className="pzs-grid" role="group" aria-label={example ? "The components of a Prism rating (example numbers)" : "The components of the Prism rating"}>
            {parts.map((p, i) => <PartCard key={p.key} p={p} index={i} hot={hot} onHot={setHot} last={i === parts.length - 1} example={example} row />)}
          </div>
        </div>
      </div>
    </div>
  );
}

export function OpenCard({ open, onToggle }: { open: boolean; onToggle: () => void }) {
  return (
    <button type="button" className={buttonClass("secondary", "sm", "pzs-open")} aria-controls="prism" aria-expanded={open} onClick={onToggle}>
      <span>{open ? "Hide the Prism card" : "Show the Prism card"}</span>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false"><path d="M6 9l6 6 6-6" /></svg>
    </button>
  );
}

const Head = ({ note }: { note?: string }) => (
  <header className="pzs-hd">
    <div className="dk-ht"><span className="eyebrow">FinLit Prism</span><span className="tier gold">Gold</span>{note && <span className="dk-chip">{note}</span>}</div>
    <span className="pzs-sp" />
    <span className="dk-hm"><Link to="/glossary#finlit-prism">What the score means</Link></span>
  </header>
);

export function PrismBox({ symbol, name, statement, open, onToggle }: { symbol: string; name: string; statement: string; open: boolean; onToggle: () => void }) {
  const gold = useGold();
  const access = useContext(OpenAccess);
  const q = usePrismLatest(symbol, statement, gold || access);   // the card's own query: read once, shared
  const state: PrismCardState | undefined = !gold && !access ? { kind: "locked" } : q.isError ? { kind: "hidden" } : q.data;
  if (state?.kind === "hidden" || (state?.kind === "locked" && gold)) return null;   // as the card: say nothing rather than a wrong lock
  const sym = encodeURIComponent(symbol);
  if (state?.kind === "locked") return (
    <section className="pzs report dk-card" aria-label={`FinLit Prism scores for ${name}`}>
      <OpenAccess.Provider value={false}>
        <Gate tier={PLAN_FOR_PRISM} title="Unlock FinLit Prism" points={PRISM_POINTS}>
          <Head note="Example" />
          <FundBox r={EXAMPLE} example />
          <div className="pzs-words"><p className="dk-note">Example numbers, to show the layout.</p></div>
        </Gate>
      </OpenAccess.Provider>
      <div className="pzs-ft"><OpenCard open={open} onToggle={onToggle} /><p className="pzs-disc">{PRISM_NOTE}</p></div>
    </section>
  );
  const rep = state?.kind === "report" ? state.report : null;
  const a = rep ? parseTechnical(rep.technicalAssessment) : null;
  const asOf = rep?.technical?.asOf ?? a?.asOf ?? null;
  return (
    <section className="pzs report dk-card" aria-label={`FinLit Prism scores for ${name}`}>
      <Head note={rep ? (rep.statementType === "standalone" ? "Standalone" : "Consolidated") : undefined} />
      {!state && <div className="pzs-wait" aria-busy="true"><div className="skeleton s-line" /><div className="skeleton s-card" /></div>}
      {state?.kind === "none" && <p className="pzs-none">No Prism rating for {name} yet. It is being calculated from the latest filings and prices; the full card shows its progress.</p>}
      {rep && <>
        <PrismAiSummary symbol={symbol} name={name} r={rep.rating} parts={partsOf(rep.rating).parts} a={a} scoredAt={rep.completedAt || rep.createdAt} review={rep.review} />
        <FundBox r={rep.rating} status={<div className="dk-words"><div className="dk-chips"><span className={"dk-chip pz-status " + rep.rating.status.toLowerCase().replace(" ", "-")}>{STATUS[rep.rating.status]}</span></div></div>} />
        <div className="pzs-words"><StatusWords r={rep.rating} symbol={symbol} /></div>
        {a && <div className="pzs-tech">
          <header className="pcx-sh">
            <span className="pcx-ic" aria-hidden="true"><Icon name="line" /></span>
            <div className="pcx-ht"><h3 className="pcx-hrow">Technical <span className="pcx-nw">analysis<InfoTip text={TECH_NOTE} end /></span></h3>
              <p>−100 to +100{asOf ? ` · as of ${dateIN(asOf)}` : ""}<InfoTip end text={`${TECH_SUBTITLE}${asOf ? ` Technical view as of ${dateIN(asOf)}, the last completed trading day it was calculated on.${rep.technical?.refreshing ? " A newer day is being added now." : rep.technical?.stale ? " A newer day is added each evening after the market closes." : ""}` : ""}`} /></p></div>
          </header>
          <TechCompact a={a} />
        </div>}
      </>}
      <div className="pzs-ft">
        <OpenCard open={open} onToggle={onToggle} />
        {rep && <Link className={buttonClass("prism", "sm", "dk-b pzs-full")} to={`/prism/${sym}`}>Open the full Prism report <Icon name="arrow" /></Link>}
        <p className="pzs-disc">{rep ? `${prismCalcLabel(rep.completedAt || rep.createdAt)} · ` : ""}{PRISM_NOTE}</p>
      </div>
    </section>
  );
}
