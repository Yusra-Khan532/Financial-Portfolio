// Methodology and corrections (/world/methodology; Global Desk Part 12, task #637, docs/WORLD.md D77 to D80). How the desk forms stories (Part 4),
// tags them with world drivers (Part 10) and links them to India (Parts 9 and 10); each source lane with its promise, its delay and its state at
// the last freshness check; the gold set's size, versions and scores (a method figure: how often the tags match a careful reader's labels, never
// a claim about markets); and the corrections log. Public, indexed (seo.py). Every figure carries its as-of time and N. Data: lib/worldQuality.ts
// (GET /api/world/methodology). Styles: styles/world.css (the desk's boxes and pills) and styles/world-quality.css (wq-).
import { Link } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { COMPANY } from "../content/site";
import { fmtDate, fmtDateTime } from "../lib/format";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import {
  PARTS, PART_LINE, PART_NAME, V2_LINE, V2_NAME, V2_PARTS, hoursText, labellerLine, laneState, scoreLine, share, shownScore, useMethodology,
  v2Figures, v2Floor, v2Shown,
  type Correction, type GoldSummary, type LaneState, type Methodology,
  versionText,
} from "../lib/worldQuality";
import { FIXED_DISCLAIMER } from "../lib/pageDisclaimer";
import "../styles/world.css";
import "../styles/world-quality.css";

export const METHOD_LINE = "How the Global Desk forms stories, labels them with world drivers and links them to India; how fresh each source lane is; how often the desk's labels match a gold set of labelled headlines; and every correction made.";

function Lanes({ m }: { m: Methodology }) {
  const lanes = m.freshness.lanes;
  return (
    <section className="card wd-box wq-sec" aria-labelledby="wq-l-h" id="lanes">
      <h2 id="wq-l-h">Sources and lanes</h2>
      <p>Each lane is a kind of source the desk reads on its own clock. A lane is on time while its last good read is newer than its promise, late after
        that, and behind once it passes the second limit; behind, the job that reads it is run again at once. A lane names the sources that are late.</p>
      <p className="wq-asof">{m.freshness.checkedAt ? `States as of ${fmtDateTime(m.freshness.checkedAt)} (checked every few minutes)` : "The states have not been checked yet."} · {lanes.length} lanes</p>
      <table className="wq-t wq-t-lanes">
        <thead><tr><th scope="col">Lane</th><th scope="col">Read</th><th scope="col">Late after</th><th scope="col">Behind after</th><th scope="col">State</th><th scope="col">Last good read</th></tr></thead>
        <tbody>
          {lanes.map((l: LaneState) => {
            const st = laneState(l.status);
            return (
              <tr key={l.key}>
                <th scope="row" data-l="Lane" className="wq-c-name">{l.lane}{l.detail && l.status !== "fresh" && <span className="wq-detail">{l.detail}</span>}</th>
                <td data-l="Read">{l.promise}</td>
                <td data-l="Late after">{hoursText(l.freshH)}</td>
                <td data-l="Behind after">{hoursText(l.staleH)}</td>
                <td data-l="State"><span className={`wd-pill wd-pill-s ${st.tone}`}><i aria-hidden="true" />{st.word}</span></td>
                <td data-l="Last good read">{l.actual || "—"}</td>
              </tr>);
          })}
        </tbody>
      </table>
      <p className="wq-note">Every source, with its own delay, credit line and whether it is answering now, is on <Link to="/world/sources">Global Desk sources</Link>.
        The figures of a lane show the time of their last good read; nothing is filled in while a source is late.</p>
    </section>
  );
}

/** Part 16 (D107): the impact engine v2's scores on the gold set, a public metric shown only when the server sends it (world_public_metrics). */
function V2Scores({ g, adminOnly }: { g: GoldSummary; adminOnly?: boolean }) {
  const v = v2Shown(g);
  if (!v) return null;
  return (
    <div className="wq-v2" data-testid="wq-v2">
      <h3 className="wq-h3" id="wq-v2-h">The impact engine v2 on the same stories</h3>
      {adminOnly && <p className="wq-note" role="note">Shown to administrators only: the world_public_metrics switch in the Console is off, so visitors do not see this part.</p>}
      <div className="wq-scores">
        {V2_PARTS.filter((p) => v.scores[p]).map((p) => (
          <article key={p} className="wq-score" aria-labelledby={`wq-v2-${p}`}>
            <h3 id={`wq-v2-${p}`}>{V2_NAME[p]}</h3>
            <dl>{v2Figures(p, v.scores[p]!).map(([k, val]) => <div key={k}><dt>{k}</dt><dd>{val}</dd></div>)}</dl>
            <p>{V2_LINE[p]}.</p>
            {v.floors[p] && <p className="wq-floor">{v2Floor(p, v.floors[p])}</p>}
          </article>))}
      </div>
    </div>
  );
}

function Gold({ g, adminOnly }: { g: GoldSummary; adminOnly?: boolean }) {
  const s = shownScore(g);
  const second = g.second;
  return (
    <section className="card wd-box wq-sec" aria-labelledby="wq-g-h" id="gold-set">
      <h2 id="wq-g-h">How often the driver labels are right: the gold set</h2>
      <p>The gold set is {g.stories} headlines, each labelled, following written rules, for the world drivers it reports, the names a careful reader links and
        whether it concerns India. The desk's own rules and name list are run on the same headlines and compared with the labels. Precision is the share of
        the desk's driver labels that the gold set agrees with; recall is the share of the gold set's labels the desk found.</p>
      <p className="wq-asof">
        {s.source === "live" ? `Scored on the server on ${s.when}` : `Measured in FinLit's build checks on ${s.when}`} · N = {s.n} stories · gold set of {versionText(g.version)} ·
        {" "}{g.drivers} drivers (taxonomy {g.taxonomyVersion}) · rules of {versionText(s.rules)}
      </p>
      <div className="wq-scores">
        {PARTS.map((p) => {
          const sc = s.scores[p];
          const fl = g.floors[p];
          return (
            <article key={p} className="wq-score" aria-labelledby={`wq-s-${p}`}>
              <h3 id={`wq-s-${p}`}>{PART_NAME[p]}</h3>
              <dl>
                <div><dt>Precision</dt><dd>{share(sc.precision)}</dd></div>
                <div><dt>Recall</dt><dd>{share(sc.recall)}</dd></div>
              </dl>
              <p>{scoreLine(p, sc)}; {PART_LINE[p]}.</p>
              <p className="wq-floor">The build fails under {share(fl.precision)} precision or {share(fl.recall)} recall.</p>
            </article>);
        })}
      </div>
      <V2Scores g={g} adminOnly={adminOnly} />
      <h3 className="wq-h3">Who labelled it</h3>
      <p>Every first label was machine-written by an AI coding session working on the desk's build tasks, not by a person, using the written rules in the file: drivers{" "}
        {labellerLine(g.labellers.drivers)}; names {labellerLine(g.labellers.entities)}; India {labellerLine(g.labellers.india)}. The name labels began from
        the desk's own matcher and were corrected by the rules, so their score checks the matcher against its rules rather than measuring it independently.</p>
      <p>{second && second.rows > 0
        ? `The FinLit team has added ${second.rows} second labels on ${second.stories} stories (${second.people} ${second.people === 1 ? "person" : "people"}), each written without seeing the first. They agree with the first label on ${share(second.agreement.drivers.exact)} of driver labels (N = ${second.agreement.drivers.n}), ${share(second.agreement.entities.exact)} of name labels (N = ${second.agreement.entities.n}) and ${share(second.agreement.india.exact)} of India labels (N = ${second.agreement.india.n}).`
        : "The FinLit team adds a second label to each story, without seeing the first; the agreement between the two is shown here as the labels come in. None has been added yet."}</p>
      <p className="wq-note">A method figure: it measures how the desk's driver labels and links match the gold set, on headlines. It is not a measure of markets, prices
        or returns, and the desk makes no claim about them.</p>
    </section>
  );
}

function CorrectionItem({ c }: { c: Correction }) {
  return (
    <li className="wq-cor">
      <p className="wq-cor-h"><b>{fmtDate(c.createdAt)}</b><span className="wq-kind">{c.concernsName}</span>
        {c.concernsRef && (!c.concernsUrl ? <span>{c.concernsRef}</span>
          : c.concernsUrl.startsWith("/") ? <Link to={c.concernsUrl}>{c.concernsRef}</Link>
          : <a href={c.concernsUrl} target="_blank" rel="noopener noreferrer">{c.concernsRef}</a>)}
      </p>
      <dl className="wq-cor-b">
        <div><dt>What was wrong</dt><dd>{c.whatWrong}</dd></div>
        <div><dt>What changed</dt><dd>{c.whatChanged}</dd></div>
      </dl>
      <p className="wq-cor-m">{c.wrongSince ? `Wrong from ${fmtDateTime(c.wrongSince)}; ` : ""}corrected {fmtDateTime(c.createdAt)} by {c.byName}</p>
    </li>
  );
}

function Corrections({ list }: { list: Correction[] }) {
  return (
    <section className="card wd-box wq-sec" aria-labelledby="wq-c-h" id="corrections">
      <h2 id="wq-c-h">Corrections</h2>
      <p>When something the desk showed was wrong (a story, a driver label, a link, a figure, a date), the correction is logged here: what was wrong, what changed,
        when and by whom. An entry is never edited or deleted; a later entry corrects an earlier one.</p>
      {list.length ? <ol className="wq-cors">{list.map((c) => <CorrectionItem key={c.id} c={c} />)}</ol>
        : <p className="wq-empty">No corrections have been logged yet.</p>}
    </section>
  );
}

function How() {
  const open = !!useWorldStatus().data?.desk;   // task #660 (P14): no link to the driver library while the Global Desk is closed
  return (
    <section className="card wd-box wq-sec" aria-labelledby="wq-h-h" id="how">
      <h2 id="wq-h-h">How the desk works</h2>
      <h3 className="wq-h3">A story</h3>
      <p>The desk reads official sources (central banks, regulators, exchanges, statistics offices) and the press. Items from the last 72 hours that report
        the same event are grouped into one story: near-identical headlines first, then shared names, then a small headline model run on FinLit's own server.
        A story keeps every outlet that carried it, when it was first and last seen, and its official source when there is one.</p>
      <h3 className="wq-h3">Its driver labels</h3>
      <p>Each story is matched to the world drivers (the RBI's policy, crude oil, the rupee, the US Fed and others) by FinLit's written rules only: words in the
        headline with their context, the names linked in it, GDELT's article themes and the publisher's own topic. Each label shows what matched. No AI decides a label.</p>
      <h3 className="wq-h3">Its link to India</h3>
      <p>Every driver has a card in the {open ? <Link to="/world/drivers">driver library</Link> : "driver library"} that says how it reaches India: the sectors, industries and companies it
        touches, why, and its caveats. A story is read as concerning India when a driver is tagged or an Indian company, place or body is named in it.</p>
      <h3 className="wq-h3" id="impact-card">Its impact card (AI-assisted)</h3>
      <p>Each story is given an event type (a rate decision, a tariff, a drug-regulator action and so on) by FinLit's rules first; only the headlines the rules
        cannot settle are read by the AI router, and a name it adds that FinLit's dictionary did not offer is dropped. A story gets an impact card only when it
        concerns India and its event is a priority type, a listed company is named or the driver's own series moved well beyond its usual range. The card's
        sentences are written with the AI router from FinLit's evidence alone: each must cite the channel rule it rests on (and may cite FinLit's statistics
        and the facts companies disclosed in their filings), keep the rule's direction, carry no figure of its own and pass the advice-word check, or it is
        dropped; with none left the card reads "Insufficient evidence" and the rule-based card stands alone. Every figure comes from FinLit's own tables.
        Cards on the largest events are read by the FinLit team before anyone sees them and are labelled "AI-assisted · reviewed"; the others read
        "AI-assisted · not reviewed". Each sector line carries a confidence tier with its written criteria.</p>
    </section>
  );
}

export function WorldMethodologyPage() {
  useDocTitle("Methodology and corrections", METHOD_LINE);
  const q = useMethodology();
  const m = q.data;
  return (
    <div className="wrap wd wq">
      <PageHeader plan="free" title="Methodology and corrections" art="news" description={METHOD_LINE} links={["/world/sources", "/world/gauges", "/news"]} learn={false} />
      {q.isLoading ? <div className="skeleton" style={{ height: 320 }} />
        : q.isError || !m ? <div className="formerr" role="alert">The methodology could not be loaded. Please try again shortly.</div>
        : (
          <div className="wd-grid">
            <div className="wd-main">
              <How />
              <Lanes m={m} />
              <Gold g={m.gold} adminOnly={m.publicMetrics?.adminOnly} />
              <Corrections list={m.corrections} />
            </div>
            <aside className="wd-side">
              <section className="card wd-box" aria-labelledby="wq-on-h">
                <h2 id="wq-on-h">On this page</h2>
                <ul className="wq-toc">
                  <li><a href="#how">How the desk works</a></li>
                  <li><a href="#lanes">Sources and lanes</a></li>
                  <li><a href="#gold-set">The gold set</a></li>
                  <li><a href="#corrections">Corrections ({m.corrections.length})</a></li>
                </ul>
              </section>
              <section className="card wd-box" aria-labelledby="wq-src-h">
                <h2 id="wq-src-h">Every source</h2>
                <p>Each source the desk reads, with what it is used for, its delay, its credit line and whether it is answering now.</p>
                <Link className="wd-mail" to="/world/sources">Global Desk sources</Link>
              </section>
              <section className="card wd-box" aria-labelledby="wq-rp-h">
                <h2 id="wq-rp-h">Report a mistake</h2>
                <p>If a story, a driver label, a link or a figure on the Global Desk is wrong, write to us with the page and what you saw. A confirmed mistake is corrected and logged here.</p>
                <a className="wd-mail" href={`mailto:${COMPANY.email}?subject=${encodeURIComponent("Global Desk: a correction")}`}>{COMPANY.email}</a>
              </section>
              <p className="wd-disc">Page as of {fmtDateTime(m.asOf)}. Describes how FinLit's Global Desk works; it is not a recommendation. {FIXED_DISCLAIMER}</p>
            </aside>
          </div>)}
    </div>
  );
}
