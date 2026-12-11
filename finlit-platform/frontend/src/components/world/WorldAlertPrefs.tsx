// A member's Global Desk alert and digest choices (Global Desk Part 19, docs/WORLD.md D118-D119, task #648): alerts on holdings and watchlists
// (Gold and Platinum during the day), e-mail, quiet hours in IST, the daily number, and the daily and weekly exposure digests (opt-in, in the app
// and by e-mail). Shown on /world/alerts and in Account > Appearance, only while the desk and alerts are open to the reader. Each change is saved
// at once. Data: lib/worldAlerts.ts. Styles: styles/world-alerts.css (wfa-). Describes; never advises.
import { Link } from "react-router";
import { hh, quietText, usePrefs, useSavePrefs, type Prefs } from "../../lib/worldAlerts";
import "../../styles/world-alerts.css";

const HOURS = Array.from({ length: 24 }, (_, i) => i);

function Switch({ on, label, note, disabled, set }: { on: boolean; label: string; note?: string; disabled?: boolean; set: (v: boolean) => void }) {
  return (
    <div className="wfa-opt">
      <label className="sw wfa-sw"><input type="checkbox" checked={on} disabled={disabled} onChange={(e) => set(e.target.checked)} /><span aria-hidden="true" /><b>{label}</b></label>
      {note && <p className="wfa-why">{note}</p>}
    </div>
  );
}

/** The choices; `compact` drops the headings for the Account page's card. */
export function WorldAlertPrefs({ compact = false }: { compact?: boolean }) {
  const q = usePrefs(true);
  const save = useSavePrefs();
  if (q.isLoading) return <div className="skeleton" style={{ height: 200 }} />;
  if (q.error || !q.data) return compact ? null : <p className="formerr" role="alert">{q.error?.body.detail || "Your choices could not be loaded. Please try again shortly."}</p>;
  const { prefs: p, capChoices, parts, locks } = q.data;
  const set = (b: Partial<Prefs>) => save.mutate(b);
  const busy = save.isPending;
  return (
    <div className="wfa-prefs">
      {!compact && <h2 id="wfa-prefs-h">Alerts</h2>}
      <Switch on={p.holdings} disabled={busy || !parts.instant} set={(v) => set({ holdings: v })} label="Alert me when a story reaches one of my holdings"
        note={parts.instant ? "When the story names the company, touches a figure from the company's own report, or reaches its industry through a direct channel rule." : undefined} />
      <Switch on={p.watchlists} disabled={busy || !parts.instant} set={(v) => set({ watchlists: v })} label="Alert me when a story reaches a stock on my watchlists" />
      <p className="wfa-why">Saved feeds alert on every plan: switch each feed's alerts on or off in <Link to="/world/alerts?tab=feeds">Saved feeds</Link>.</p>
      <Switch on={p.emailAlerts} disabled={busy} set={(v) => set({ emailAlerts: v })} label="Also send alerts by e-mail"
        note="At most one e-mail every ten minutes, never in your quiet hours. Every e-mail has a one-click unsubscribe link." />
      <div className="wfa-opt wfa-quiet">
        <span className="wfa-l">Quiet hours (IST)</span>
        <label><span className="sr-only">Quiet hours start</span>
          <select value={p.quietStart} disabled={busy} onChange={(e) => set({ quietStart: Number(e.target.value) })}>{HOURS.map((h) => <option key={h} value={h}>{hh(h)}</option>)}</select></label>
        <span aria-hidden="true">to</span>
        <label><span className="sr-only">Quiet hours end</span>
          <select value={p.quietEnd} disabled={busy} onChange={(e) => set({ quietEnd: Number(e.target.value) })}>{HOURS.map((h) => <option key={h} value={h}>{hh(h)}</option>)}</select></label>
        <p className="wfa-why">{quietText(p.quietStart, p.quietEnd)}. An alert that comes in these hours waits and is sent when they end; one older than 12 hours waits for your digest instead.</p>
      </div>
      <div className="wfa-opt">
        <span className="wfa-l" id="wfa-cap-l">Alerts a day, at most</span>
        <div className="seg wfa-seg" role="group" aria-labelledby="wfa-cap-l">
          {capChoices.map((n) => <button key={n} type="button" aria-pressed={p.dailyCap === n} disabled={busy} onClick={() => set({ dailyCap: n })}>{n}</button>)}
        </div>
        <p className="wfa-why">One alert a story, however often it is updated. Past your daily number, stories wait for your digest.</p>
      </div>
      {!compact && <h2 id="wfa-dig-h">Exposure digest</h2>}
      <Switch on={p.digestDaily} disabled={busy} set={(v) => set({ digestDaily: v })} label="Daily exposure digest"
        note="Each evening after the evening wrap, from 21:00 IST: the day's market-moving world stories that reached what you follow, by holding and by driver." />
      <Switch on={p.digestWeekly} disabled={busy} set={(v) => set({ digestWeekly: v })} label="Weekly exposure digest" note="Sunday evening, for the seven days." />
      <Switch on={p.digestEmail} disabled={busy || (!p.digestDaily && !p.digestWeekly)} set={(v) => set({ digestEmail: v })} label="Send the digest by e-mail too"
        note="In the app it is always on the digest page and in the bell." />
      {locks.length > 0 && <ul className="wfa-locks">{locks.map((l) => <li key={l}>{l} <Link to="/plans">See the plans</Link></li>)}</ul>}
      {save.error && <p className="formerr" role="alert">{save.error.body.detail || "Your choice could not be saved. Please try again."}</p>}
      {save.isSuccess && !busy && <p className="wfa-ok" role="status">Saved.</p>}
    </div>
  );
}
