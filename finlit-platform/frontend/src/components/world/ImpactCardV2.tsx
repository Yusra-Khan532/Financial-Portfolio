// Global Desk Part 15 (task #643, docs/WORLD.md D97 to D104): the impact card v2, shown above the v1 card "How this reaches India" in the reading
// pane and on the story page (both through components/world/ImpactCard.tsx). From top: the label ("AI-assisted · reviewed" or "· not reviewed")
// and the card's confidence tier; the event (type, scheduled or not, new or follow-up, the figure in the headline, the factor's move in standard
// deviations of FinLit's own series); one line per sector, each with its channel, FinLit's rule line, the AI-written sentence (labelled), its tier
// with the reasons and, on Gold and Platinum, the figures it cites; "Companies with disclosed exposure" (from the Equity plans up: the disclosed
// fact and a link to the filing it is quoted from); the evidence list (Gold and Platinum); how the tiers are set; caveats and the disclaimer.
// Below a plan, the locked part says which plans open it, never hides that it exists. "Insufficient evidence": a notice, the v1 card follows.
// Describes; never advises: the lines say how this kind of event has tended to reach a sector, never a direction call on a company.
// Styles: wim2-* in styles/world-impact.css.
import { useId } from "react";
import { Link } from "react-router";
import { EFFECT_MARK, pulseHref } from "../../lib/worldDrivers";
import { plansFromText } from "../../lib/planNames";
import {
  filingHref, filingWords, impactWhen, type ImpactEvent, type ImpactLock, type ImpactV2, type ImpactV2Card, type ImpactV2Company, type ImpactV2Sector,
} from "../../lib/worldImpact";
import { withFixed } from "../../lib/pageDisclaimer";
import "../../styles/world-impact.css";

type H = "h2" | "h3" | "h4" | "h5";
const sub = (h: H): H => (h === "h2" ? "h3" : h === "h3" ? "h4" : "h5");

/** The event line: type, scheduled, novelty, the headline's figure and the measured move. */
function EventRow({ e }: { e: ImpactEvent }) {
  return (
    <div className="wim2-ev">
      <p className="wim2-ev-chips">
        <span className="wim2-chip wim2-chip-type">{e.name}</span>
        <span className="wim2-chip">{e.scheduledLabel}</span>
        <span className="wim2-chip">{e.noveltyLabel}</span>
        <span className={`wim2-chip wim2-mag-${e.magnitude?.level ?? "none"}`}>{e.magnitudeLabel}</span>
      </p>
      {(e.figure || e.magnitude) && (
        <ul className="wim2-ev-facts">
          {e.figure && <li><span>Figure in the headline:</span> {e.figure}</li>}
          {e.magnitude && <li><span>Measured move:</span> {e.magnitude.line}</li>}
        </ul>
      )}
    </div>
  );
}

function Cites({ ids }: { ids: string[] }) {
  if (!ids.length) return null;
  return <p className="wim2-cites"><span>Cites</span> {ids.map((i) => <a key={i} className="wim2-id" href={`#wim2-ev-${i}`}>{i}</a>)}</p>;
}

function SectorRow({ s }: { s: ImpactV2Sector }) {
  const href = pulseHref(s.pulse);
  const where = s.level === "sector" || s.sector === s.target ? s.levelLabel : `${s.levelLabel} in ${s.sector}`;
  return (
    <li className={`wim2-s wim-r-${s.effect}`}>
      <div className="wim-r-head">
        <span className={`wim-eff wim-eff-${s.effect}`}><i aria-hidden="true">{EFFECT_MARK[s.effect]}</i>{s.effectLabel}</span>
        <span className="wim-r-name"><b>{s.target}</b><span>{where}</span></span>
        <span className={`wim2-tier wim2-tier-${s.tier}`}>{s.tierLabel}</span>
      </div>
      <p className="wim2-chan"><span>Channel</span> {s.driverName} · {s.channelName}</p>
      <p className="wim2-ai"><span className="wim2-ai-k">AI-written</span> {s.text}</p>
      <p className="wim2-rule"><span>FinLit's rule</span> {s.ruleLine}</p>
      {s.tierWhy.length > 0 && <ul className="wim2-why" aria-label={`Why ${s.tierLabel.toLowerCase()}`}>{s.tierWhy.map((w) => <li key={w}>{w}</li>)}</ul>}
      {s.stats.length > 0 && (
        <ul className="wim2-stats" aria-label="The figures this line cites">
          {s.stats.map((x) => <li key={x.id}><a className="wim2-id" href={`#wim2-ev-${x.id}`}>{x.id}</a> <b>{x.kindLabel}:</b> {x.line}</li>)}
        </ul>
      )}
      <Cites ids={s.cites} />
      {s.caveat && <p className="wim-r-cav">{s.caveat}</p>}
      {href && <p className="wim-r-meta"><Link to={href}>{s.pulse!.name} on Sector Pulse</Link></p>}
    </li>
  );
}

function CompanyRow({ c }: { c: ImpactV2Company }) {
  const href = filingHref(c.fact.source);
  return (
    <li className="wim2-c">
      <p className="wim2-c-head"><Link to={c.href}><b>{c.name}</b></Link><span>{c.target}</span></p>
      <p className="wim2-fact"><span>Disclosed</span> {c.fact.line}</p>
      <p className="wim2-ai"><span className="wim2-ai-k">AI-written</span> {c.text}</p>
      {href
        ? <p className="wim2-filing"><a href={href} target="_blank" rel="noopener noreferrer">{filingWords(c.fact.source)}</a></p>
        : <p className="wim2-filing">{filingWords(c.fact.source)}</p>}
      <Cites ids={c.cites} />
    </li>
  );
}

function Locked({ what, lock }: { what: string; lock: ImpactLock }) {
  return (
    <p className="wim2-lock">
      <b>{what} ({lock.count})</b> {lock.count === 1 ? "is" : "are"} on {plansFromText(lock.plans)}. <Link to="/plans">See the plans</Link>
    </p>
  );
}

function Card({ v, h }: { v: ImpactV2Card; h: H }) {
  const Hs = sub(h);
  const tiersId = useId();
  const written = impactWhen(v.writtenAt);
  const reviewed = impactWhen(v.reviewedAt);
  return (
    <>
      <EventRow e={v.event} />
      {v.move?.line && <p className="wim2-move">{v.move.line}</p>}
      <Hs className="wim2-h">How this kind of event reaches Indian sectors</Hs>
      <ul className="wim2-list">{v.sectors.map((s) => <SectorRow key={s.id} s={s} />)}</ul>
      {(v.companies.length > 0 || v.locked?.companies) && (
        <>
          <Hs className="wim2-h">Companies with disclosed exposure</Hs>
          {v.companies.length > 0 && <ul className="wim2-list wim2-cos">{v.companies.map((c) => <CompanyRow key={c.id} c={c} />)}</ul>}
          {v.locked?.companies && v.locked.companies.count > 0 && <Locked what="Companies with disclosed exposure" lock={v.locked.companies} />}
        </>
      )}
      {v.evidence.length > 0 && (
        <>
          <Hs className="wim2-h">Evidence</Hs>
          <ol className="wim2-evid">
            {v.evidence.map((x) => {
              const href = filingHref(x.source);
              return (
                <li key={x.id} id={`wim2-ev-${x.id}`}>
                  <span className="wim2-id">{x.id}</span> <b>{x.kindLabel}:</b> {x.line}
                  {href && <> <a href={href} target="_blank" rel="noopener noreferrer">{filingWords(x.source)}</a></>}
                </li>);
            })}
          </ol>
        </>
      )}
      {v.locked?.evidence && v.locked.evidence.count > 0 && <Locked what="The evidence detail" lock={v.locked.evidence} />}
      <details className="wim2-tiers">
        <summary id={tiersId}>How the confidence tiers are set</summary>
        <ul aria-labelledby={tiersId}>{v.criteria.map((c) => <li key={c}>{c}</li>)}</ul>
      </details>
      <ul className="wim-cav">{v.caveats.filter(Boolean).map((c) => <li key={c}>{c}</li>)}</ul>
      <p className="wim-asof">
        {written ? `Written on ${written}` : ""}{reviewed ? ` · reviewed by the FinLit team on ${reviewed}` : ""}{written || reviewed ? ". " : ""}
        {withFixed(v.disclaimer)} <Link to="/world/methodology#impact-card">How the cards are checked</Link>
      </p>
    </>
  );
}

/** The v2 part: the card, or the "Insufficient evidence" notice. */
export function ImpactV2View({ v, heading = 3 }: { v: ImpactV2; heading?: 2 | 3 | 4 }) {
  const h = `h${heading}` as H;
  const Hh = h;   // the card's own heading; its parts use the next level down
  const hid = useId();
  if (v.state === "insufficient") {
    return (
      <section className="wim wim2 wim2-insuf" aria-labelledby={hid}>
        <Hh id={hid} className="wim-h">{v.title}</Hh>
        <EventRow e={v.event} />
        <p className="wim2-insuf-why">{v.why}</p>
      </section>
    );
  }
  return (
    <section className="wim wim2" aria-labelledby={hid}>
      <div className="wim2-top">
        <Hh id={hid} className="wim-h">{v.title}</Hh>
        <span className={`wim2-label ${v.reviewed ? "wim2-label-rev" : ""}`}>{v.label}</span>
        <span className={`wim2-tier wim2-tier-${v.tier}`}>{v.tierLabel}</span>
      </div>
      <Card v={v} h={h} />
    </section>
  );
}
