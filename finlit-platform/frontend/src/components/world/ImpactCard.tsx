// Global Desk Part 10 (task #592, docs/WORLD.md D75): the story impact card, "How this reaches India". Reusable: give it a story id (it asks
// /api/world/stories/{id}/impact; lib/worldImpact.ts) or the payload itself (`impact`), as Parts 11, 17 and 18 will. For each world driver FinLit's
// rules matched the story to: the driver (linked to its card in the driver library), how strong the match is and what matched ("Matched because":
// the words in the headlines, the names in the reports, GDELT's article themes or the publisher's own topic), then each channel and the NSE
// sectors, industries and basic industries it reaches, with the line, why and caveat from Part 9's rules and the Sector Pulse link. "Companies
// classified here" lists names for signed-in members only (a visitor reads the count and a sign-in note). Nothing matched: "No India link found",
// with the reason. Caveats, the as-of and the disclaimer always. Describes; never advises: no company-level direction is ever shown.
// Part 15 (task #643): when the route carries a v2 part (components/world/ImpactCardV2.tsx: the card, or its "Insufficient evidence" notice), it
// is shown first and this card follows, unchanged; with no v2 part this card is the whole card, exactly as before.
// Styles: wim-* in styles/world-impact.css.
import { useId, useState } from "react";
import { Link } from "react-router";
import { EFFECT_MARK, pulseHref } from "../../lib/worldDrivers";
import { impactWhen, ruleCount, useStoryImpact, type ImpactDriver, type ImpactRule, type StoryImpact } from "../../lib/worldImpact";
import { ImpactV2View } from "./ImpactCardV2";
import { withFixed } from "../../lib/pageDisclaimer";
import { useWorldT } from "../../lib/worldI18n";   // Part 21 (task #650, D129): FinLit's fixed lines in Hindi on the desk; English everywhere else
import "../../styles/world-impact.css";

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function Companies({ r }: { r: ImpactRule }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const list = r.companyList;
  if (!list?.length) return null;
  return (
    <div className="wim-co">
      <button type="button" className="wim-link" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)}>
        {open ? "Hide the companies" : `Companies classified here (${list.length}${r.companies && r.companies > list.length ? ` of ${r.companies}` : ""})`}
      </button>
      {open && (
        <ul id={id} className="wim-co-list" aria-label={`Companies classified in ${r.name}`}>
          {list.map((c) => <li key={c.symbol}><Link to={c.href}>{c.name}</Link></li>)}
        </ul>
      )}
    </div>
  );
}

function RuleRow({ r }: { r: ImpactRule }) {
  const t = useWorldT();
  const href = pulseHref(r.pulse);
  const where = r.level === "sector" ? t.tx(r.levelLabel) : t.lang === "hi" ? `${t.tx(r.levelLabel)} · ${r.sector}` : `${r.levelLabel} in ${r.sector}`;
  return (
    <li className={`wim-r wim-r-${r.effect}`}>
      <div className="wim-r-head">
        <span className={`wim-eff wim-eff-${r.effect}`}><i aria-hidden="true">{EFFECT_MARK[r.effect]}</i>{t.tx(r.effectLabel)}</span>
        <span className="wim-r-name"><b>{r.name}</b><span>{where}</span></span>
      </div>
      <p className="wim-r-line">{r.line}</p>
      {r.why && <p className="wim-r-why"><span>{t.t("impact.why", "Why")}</span> {r.why}</p>}
      {r.caveat && <p className="wim-r-cav">{r.caveat}</p>}
      <p className="wim-r-meta">
        <span>{t.tx(r.strengthLabel)}</span>
        {r.companies != null && <span>{plural(r.companies, "listed company", "listed companies")}</span>}
        {href && <Link to={href}>{r.pulse!.name} on Sector Pulse</Link>}
      </p>
      <Companies r={r} />
    </li>
  );
}

function DriverBlock({ d }: { d: ImpactDriver }) {
  const t = useWorldT();
  const n = ruleCount(d);
  return (
    <li className="wim-d">
      <div className="wim-d-head">
        <Link className="wim-d-name" to={d.href}>{t.driver(d.code, d.name)}</Link>
        <span className="wim-d-fam">{t.tx(d.familyLabel)}</span>
        <span className={`wim-pill wim-pill-${d.match}`}>{t.tx(d.matchLabel)}</span>
      </div>
      <div className="wim-because">
        <p className="wim-because-h">{t.t("impact.matched", "Matched because")}</p>
        <ul>
          {d.because.map((b) => (
            <li key={b.method}><span className="wim-because-k">{b.label}:</span>{" "}
              {b.items.map((x, i) => <span key={x + i} className={b.method === "gdelt-theme" ? "wim-chip wim-chip-code" : "wim-chip"}>{x}</span>)}
            </li>
          ))}
        </ul>
      </div>
      <p className="wim-d-move">
        The lines below read for one move: {d.moveLine.charAt(0).toLowerCase() + d.moveLine.slice(1)}. {plural(n, "sector line", "sector lines")} through{" "}
        {plural(d.channels.length, "channel", "channels")}.
      </p>
      {d.channels.map((c) => (
        <section key={c.code} className="wim-ch" aria-label={`${d.name}: ${c.name}`}>
          <p className="wim-ch-h"><b>{t.tx(c.name)}</b><span>{t.tx(c.mechanismLabel)}</span></p>
          <p className="wim-ch-line">{t.tx(c.line)}</p>
          <ul className="wim-rules">{c.rules.map((r) => <RuleRow key={`${r.level}|${r.name}`} r={r} />)}</ul>
        </section>
      ))}
    </li>
  );
}

/** The card itself, from a payload. */
export function ImpactView({ impact, heading = 3 }: { impact: StoryImpact; heading?: 2 | 3 | 4 }) {
  if (impact.v2) return <div className="wim2-stack"><ImpactV2View v={impact.v2} heading={heading} /><ImpactV1 impact={impact} heading={heading} /></div>;
  return <ImpactV1 impact={impact} heading={heading} />;
}

/** The v1 card (Part 10), unchanged. */
function ImpactV1({ impact, heading }: { impact: StoryImpact; heading: 2 | 3 | 4 }) {
  const H = `h${heading}` as "h2" | "h3" | "h4";
  const hid = useId();
  const t = useWorldT();
  const when = impactWhen(impact.asOf.taggedAt);
  return (
    <section className="wim" aria-labelledby={hid}>
      <H id={hid} className="wim-h">{t.tx(impact.title)}</H>
      {impact.drivers.length === 0 ? (
        <p className={`wim-none wim-none-${impact.state}`}><b>{t.tx(impact.noLink?.title ?? "No India link found")}.</b> {impact.noLink?.why && t.tx(impact.noLink.why)}</p>
      ) : (
        <>
          <ol className="wim-list">{impact.drivers.map((d) => <DriverBlock key={d.code} d={d} />)}</ol>
          <p className="wim-note">
            {t.tx(impact.companiesNote)}
            {!impact.signedIn && <> <Link to="/login">Sign in</Link></>}
          </p>
        </>
      )}
      <ul className="wim-cav">{impact.caveats.filter(Boolean).map((c) => <li key={c}>{t.tx(c)}</li>)}</ul>
      <p className="wim-asof">
        {when ? `Read by FinLit's rules on ${when}` : "Not read by FinLit's rules yet"}{impact.asOf.rules ? ` · rules ${impact.asOf.rules}` : ""}.
        {" "}{withFixed(impact.disclaimer)}
        {" "}<Link to="/world/methodology">How the labels are checked</Link>{/* Part 12 (task #637): the gold set's scores and the corrections log */}
      </p>
    </section>
  );
}

/** "How this reaches India" for one story: pass `storyId` to fetch it, or `impact` to show a payload already in hand. */
export function ImpactCard({ storyId = 0, impact, heading = 3 }: { storyId?: number; impact?: StoryImpact; heading?: 2 | 3 | 4 }) {
  const q = useStoryImpact(storyId, !impact);
  if (impact) return <ImpactView impact={impact} heading={heading} />;
  if (q.isLoading) return <div className="skeleton wim-skel" aria-label="Loading how this reaches India" />;
  if (q.isError || !q.data) {
    const closed = q.error?.status === 403;
    return <p className="wim-err" role="alert">{closed ? "The Global Desk is not open to members yet." : "How this reaches India could not be loaded. Please try again shortly."}</p>;
  }
  return <ImpactView impact={q.data} heading={heading} />;
}
