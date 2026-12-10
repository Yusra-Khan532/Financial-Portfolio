// Chart markers for the economic calendar (Global Desk Part 8, docs/WORLD.md, task #582). Placed under a price chart (Nifty or a stock), it marks
// the days in the chart's range when a release or decision FinLit rates high for India was due (GET /api/world/calendar/markers), with a list of
// them below the track, each linking to the calendar. It shows nothing while the Global Desk is closed to the viewer (the server answers 403), so a
// chart can carry it before the desk opens. Styles: styles/world-calendar.css (wdc-mk). Describes; never advises.
import { Link } from "react-router";
import { useWorldStatus } from "../../lib/world";
import { useMarkers, type Marker } from "../../lib/worldCalendar";
import "../../styles/world-calendar.css";
import { capFirst } from "../../lib/dots";

const DAY = 86_400_000;
const t = (iso: string) => Date.parse(iso + "T00:00:00Z");

/** Where each marker sits along a range, 0 to 100 (%), for the days inside it; markers outside the range are left out. */
export function place(markers: Marker[], from: string, to: string): (Marker & { x: number })[] {
  const a = t(from), b = t(to), span = Math.max(DAY, b - a);
  return markers.filter((m) => t(m.day) >= a && t(m.day) <= b).map((m) => ({ ...m, x: Math.round(((t(m.day) - a) / span) * 1000) / 10 }));
}

export function EventMarkers({ from, to, limit = 8 }: { from: string; to: string; limit?: number }) {
  const status = useWorldStatus();
  const q = useMarkers(from, to, !!status.data?.desk);
  const pts = place(q.data?.markers || [], from, to);
  if (!pts.length) return null;
  return (
    <div className="wdc-mk" aria-label="Economic calendar events in this chart's range">
      <span className="wdc-mk-h">High-importance releases for India in this range (IST)</span>
      <div className="wdc-mk-track">{pts.map((m) => <span key={m.id} className="wdc-mk-dot" style={{ left: `${m.x}%` }} title={`${m.ist} · ${capFirst(m.country)} · ${capFirst(m.title)}`} />)}</div>
      <ul>{pts.slice(0, limit).map((m) => <li key={m.id}><b>{m.ist}</b> {m.country} · {capFirst(m.title)}{m.actual ? ` · ${capFirst(m.actual)}` : ""}</li>)}
        <li><Link to="/world/calendar">Open the economic calendar</Link></li></ul>
    </div>
  );
}
