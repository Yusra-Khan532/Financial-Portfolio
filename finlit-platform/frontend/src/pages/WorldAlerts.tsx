// Global Desk alerts, saved feeds and preferences (/world/alerts; Global Desk Part 19, docs/WORLD.md D117-D120, task #648). Alerts: each new world
// story that FinLit counts as market-moving and that reached a member's saved feed, holding or watchlist stock, with how it reaches each (the story
// names the company, a figure from the company's own report, or a channel rule), one alert a story, never in quiet hours, at most the day's number.
// Saved feeds: the desk's filters under a name. Preferences: holdings and watchlists, e-mail, quiet hours, the daily number and the digests. Members
// only; behind the world_desk switch (the "not open yet" card) and, for alerts and preferences, the world_alerts switch (administrators preview both).
// Data: lib/worldAlerts.ts. Styles: styles/world-alerts.css (wfa-). Describes; never advises.
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { FeedList } from "../components/world/SavedFeeds";
import { WorldAlertPrefs } from "../components/world/WorldAlertPrefs";
import { useAuthMaybe } from "../lib/auth";
import { withFixed } from "../lib/pageDisclaimer";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import { ALERTS_HEAD, LABEL, useAlerts, type MemberAlert } from "../lib/worldAlerts";
import "../styles/world-alerts.css";

const TABS = [["", "Alerts"], ["feeds", "Saved feeds"], ["prefs", "Preferences"]] as const;
export const ALERTS_DISCLAIMER = "Describes how world stories reach what you follow, from FinLit's channel rules and the companies' own reports; exposure, not a forecast. Information only, not investment advice.";
const CLOSED_LINE = "Global Desk alerts and digests are being prepared and are not open to members yet. Saved feeds work now: save the desk's filters under a name and open them in one tap.";

function AlertRow({ a }: { a: MemberAlert }) {
  return (
    <li className={`wfa-alert wfa-st-${a.status}`}>
      <div className="wfa-alert-h">
        <Link to={a.href} className="wfa-alert-t">{a.title}</Link>
        <small><time dateTime={a.at}>{a.when}</time>{a.status !== "sent" && <> · <span className="wfa-pill">{a.statusLabel}</span></>}</small>
      </div>
      <p className="wfa-alert-b">{a.body}</p>
      {a.reached.length > 0 && (
        <ul className="wfa-reach" aria-label="What it reached">
          {a.reached.map((r, i) => (
            <li key={i}><span className="wfa-pill">{r.whereLabel}</span> <b>{r.symbol ? <Link to={`/stocks/${r.symbol}`}>{r.name}</Link> : r.name}</b>
              {r.kindLabel && <span className="wfa-kind"> · {r.kindLabel}</span>}</li>))}
        </ul>)}
    </li>
  );
}

function Alerts() {
  const q = useAlerts(true);
  if (q.isLoading) return <div className="skeleton" style={{ height: 240 }} />;
  if (q.error?.status === 403 && q.error.body.status === "alerts_closed") return <section className="card wfa-closed"><h2>Alerts are not open yet</h2><p>{CLOSED_LINE}</p></section>;
  if (q.error || !q.data) return <p className="formerr" role="alert">Your alerts could not be loaded. Please try again shortly.</p>;
  const d = q.data;
  return (
    <section className="card wfa-sec" aria-labelledby="wfa-alerts-h">
      <div className="wfa-sec-h"><h2 id="wfa-alerts-h">Alerts</h2><span className="wfa-label">{LABEL}</span></div>
      <p className="wfa-why">{d.line}</p>
      {!d.released && <p className="wfa-admin" role="note">Administrators only: members get alerts once the Global Desk alerts switch is on (Console › Data health › Feature switches).</p>}
      {d.locks.length > 0 && <ul className="wfa-locks">{d.locks.map((l) => <li key={l}>{l} <Link to="/plans">See the plans</Link></li>)}</ul>}
      {d.alerts.length ? <ol className="wfa-alerts">{d.alerts.map((a) => <AlertRow key={a.id} a={a} />)}</ol>
        : <p className="wfa-empty">No alert yet. Alerts come when a new market-moving world story reaches one of your <Link to="/world/alerts?tab=feeds">saved feeds</Link>{d.parts.instant ? <>, your <Link to="/portfolio">holdings</Link> or your <Link to="/watchlist">watchlists</Link></> : null}.</p>}
      <p className="wfa-why"><Link to="/world/digest">Open your exposure digest</Link></p>
    </section>
  );
}

export function WorldAlertsPage() {
  useDocTitle("Global Desk alerts", ALERTS_HEAD);
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([k]) => k === params.get("tab")) ? params.get("tab")! : "";
  const status = useWorldStatus();
  const auth = useAuthMaybe();
  const signedIn = !!auth?.user;
  const closed = !!status.data && !status.data.desk;
  const alertsOn = !!status.data?.flags?.alerts;
  return (
    <div className="wrap wfa">
      <PageHeader plan="free" title="Global Desk alerts" eyebrow="Global Desk" description={ALERTS_HEAD} links={["/world/digest", "/world/markets", "/world/sources"]} learn={false} />
      {status.data?.adminOnly && <p className="wfa-admin" role="note">Administrators only: members see this page once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      {status.isLoading ? <div className="skeleton" style={{ height: 320 }} />
        : closed ? (
          <section className="card wfa-closed"><h2>The Global Desk is not open yet</h2>
            <p>Saved feeds, alerts and the exposure digest open with the rest of the Global Desk; the sources it reads are listed now.</p>
            <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
        : !signedIn ? (
          <section className="card wfa-closed"><h2>Sign in for saved feeds and alerts</h2><p>Saved feeds, alerts and the exposure digest are for FinLit members.</p>
            <Link className="btn" to="/login?next=%2Fworld%2Falerts">Sign in</Link></section>)
        : (<>
          <div className="seg wfa-tabs" role="tablist" aria-label="Alerts, saved feeds and preferences">
            {TABS.map(([k, label]) => (
              <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setParams(k ? { tab: k } : {}, { replace: true })}>{label}</button>))}
          </div>
          {tab === "feeds" ? <FeedList />
            : tab === "prefs" ? (alertsOn ? <section className="card wfa-sec" aria-labelledby="wfa-prefs-h"><WorldAlertPrefs /></section>
              : <section className="card wfa-closed"><h2>Alerts are not open yet</h2><p>{CLOSED_LINE}</p></section>)
            : alertsOn ? <Alerts /> : <section className="card wfa-closed"><h2>Alerts are not open yet</h2><p>{CLOSED_LINE}</p></section>}
          <footer className="wfa-foot"><p className="wfa-disc">{withFixed(ALERTS_DISCLAIMER)}</p></footer>
        </>)}
    </div>
  );
}
