// Task #716: "Next seven weeks", kept from the page before (task #307's strip: every open and upcoming issue as a bar from its opening to its closing
// day, so overlaps and quiet weeks show), drawn as one of the pack's chart cards under the Upcoming cards. The pack does not remove it.
import type { CSSProperties } from "react";
import { STATUS } from "./content";
import { daysBetween, fmtDate, type Issue } from "./model";

const addDays = (iso: string, n: number) => { const [y, m, d] = iso.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10); };

export function Timeline({ issues, today, onOpen }: { issues: Issue[]; today: string; onOpen: (i: Issue, el: HTMLElement) => void }) {
  const start = addDays(today, -10), SPAN = 50;
  const x = (iso: string) => Math.max(0, Math.min(100, (daysBetween(start, iso) / SPAN) * 100));
  const show = issues.filter((r) => daysBetween(start, r.closesOn) >= 0 && daysBetween(start, r.opensOn) <= SPAN).sort((a, b) => a.opensOn.localeCompare(b.opensOn)).slice(0, 8);
  const ticks = Array.from({ length: 11 }, (_, i) => addDays(start, i * 5));
  return (
    <div className="ipd-card ipd-chart ipd-tline" aria-label="Next seven weeks">
      <div className="ipd-chart__head"><span className="ipd-chart__t">Next seven weeks</span><span className="ipd-chart__s">Each bar is an issue's bidding window · {show.length} shown</span></div>
      <div className="ipd-tline__axis" aria-hidden="true">{ticks.map((t) => <span key={t} style={{ left: `${x(t)}%` }}>{fmtDate(t)}</span>)}</div>
      <div className="ipd-tline__rows">
        <i className="ipd-tline__today" style={{ left: `${x(today)}%` }}><b>Today</b></i>
        {show.length ? show.map((r) => (
          <div className="ipd-tline__row" key={r.id}>
            <button type="button" className="ipd-tline__bar" aria-label={`${r.name}: ${fmtDate(r.opensOn)} to ${fmtDate(r.closesOn)}`} onClick={(e) => onOpen(r, e.currentTarget)}
              style={{ left: `${x(r.opensOn)}%`, width: `${Math.max(1.6, x(addDays(r.closesOn, 1)) - x(r.opensOn))}%`, background: STATUS[r.status].color } as CSSProperties} />
            <em style={{ left: `${Math.min(x(addDays(r.closesOn, 1)) + 1, 70)}%` }}>{r.name}</em>
          </div>)) : <p className="ipd-chart__none">No issue opens or closes in these seven weeks.</p>}
      </div>
      <div className="ipd-chart__note">Open now and upcoming issues, ten days back to forty ahead (India time). Press a bar for its details.</div>
    </div>
  );
}
