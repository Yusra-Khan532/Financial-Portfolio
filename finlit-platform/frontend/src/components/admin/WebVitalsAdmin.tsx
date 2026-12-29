// Console > Visitors, "Page speed for real visitors" (task #672, launch pipeline L6 part 1): Core Web Vitals measured in visitors' own browsers
// (lib/vitals.ts, one page load in five) and kept as daily counts (finlit/vitals.py, GET /api/admin/vitals, administrators only). Per page type and
// day by day, the p75 of each measure and the share Google rates good. Read-only. It also measures search stage S6 (speed) on real visitors.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import "../../styles/visitors-admin.css";

export type Measure = { p75: number; rating: "good" | "needs-improvement" | "poor"; n: number; good: number; poor: number };
export type Measures = Partial<Record<Metric, Measure>>;
type Metric = "lcp" | "inp" | "cls" | "fcp" | "ttfb";
export type VitalsReport = {
  from: string; to: string; days: number; kind: string; device: string; measuringSince: string | null; sample: number;
  overall: Measures; pages: { kind: string; loads: number; measures: Measures }[]; daily: { day: string; measures: Measures }[];
  thresholds: Record<Metric, { good: number; poor: number }>; how: string;
};

const METRICS: { key: Metric; label: string; what: string }[] = [
  { key: "lcp", label: "LCP", what: "Largest content drawn" },
  { key: "inp", label: "INP", what: "Response to a click or key" },
  { key: "cls", label: "CLS", what: "Layout movement" },
  { key: "fcp", label: "FCP", what: "First content drawn" },
  { key: "ttfb", label: "TTFB", what: "First byte from the server" },
];
const RATING = { good: "Good", "needs-improvement": "Needs work", poor: "Poor" } as const;
const KIND_NAMES: Record<string, string> = { home: "Home page", company: "Company pages", fund: "Fund pages", glossary: "Glossary", "company-directory": "Company directory" };
const kindName = (k: string) => KIND_NAMES[k] || `/${k}`;
const num = (n: number) => n.toLocaleString("en-IN");
const day = (s: string) => dateFormat({ weekday: "short", day: "numeric", month: "short" }).format(new Date(s + "T00:00:00"));

/** A measure as Google's report writes it: seconds for the paint and server times, milliseconds for INP, a plain number for CLS. */
export function shown(metric: Metric, v: number): string {
  if (metric === "cls") return v.toFixed(2);
  if (metric === "inp") return `${Math.round(v)} ms`;
  return `${(v / 1000).toFixed(v < 10_000 ? 2 : 1)} s`;
}

function Cell({ metric, m }: { metric: Metric; m?: Measure }) {
  if (!m) return <td className="n vit-none">—</td>;
  return (
    <td className="n" title={`${m.good}% of ${num(m.n)} page loads good, ${m.poor}% poor`}>
      <span className={`vit-v vit-${m.rating}`}>{shown(metric, m.p75)}</span>
      <small className="vit-r">{RATING[m.rating]}</small>
    </td>
  );
}

export function WebVitalsAdmin() {
  const [days, setDays] = useState(28);
  const [device, setDevice] = useState("");
  const [kind, setKind] = useState("");
  const q = useQuery<VitalsReport, ApiError>({
    queryKey: ["admin-vitals", days, device, kind],
    queryFn: () => apiGet<VitalsReport>(`/api/admin/vitals?days=${days}&device=${device}&kind=${encodeURIComponent(kind)}`), retry: false, refetchInterval: 300_000,
    placeholderData: (prev) => prev,   // a new period, screen or page type keeps the last figures on screen until its own arrive
  });
  if (q.isError) return <div className="formerr" role="alert">{(q.error.body?.detail as string) || "The page speed figures could not be read."}</div>;
  const r = q.data;
  if (!r) return <div className="skeleton" style={{ height: 200 }} aria-label="Loading page speed" />;
  const daysWith = [...r.daily].reverse().filter((d) => Object.keys(d.measures).length);
  return (
    <>
      <section className="card acct-c vis vit">
        <h2>Page speed for real visitors</h2>
        <p className="muted">{r.how}{r.measuringSince ? ` Measuring since ${day(r.measuringSince)}.` : " Nothing measured yet."}</p>
        <div className="vit-controls">
          <div className="seg" role="tablist" aria-label="Period">
            {[7, 28, 90].map((d) => <button key={d} type="button" role="tab" aria-selected={days === d} onClick={() => setDays(d)}>Last {d} days</button>)}
          </div>
          <div className="seg" role="tablist" aria-label="Screen">
            {[["", "All screens"], ["mobile", "Phone"], ["desktop", "Desktop"]].map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={device === k} onClick={() => setDevice(k)}>{l}</button>)}
          </div>
        </div>
        <div className="hstat">
          {METRICS.map((m) => {
            const o = r.overall[m.key];
            return <div key={m.key}><b className={o ? `vit-${o.rating}` : undefined}>{o ? shown(m.key, o.p75) : "—"}</b>
              <span>{m.label} p75 · {m.what}{o ? ` · ${RATING[o.rating]}, ${o.good}% good of ${num(o.n)}` : ""}</span></div>;
          })}
        </div>
        <p className="muted vit-key">Good up to: {METRICS.map((m) => `${m.label} ${shown(m.key, r.thresholds[m.key].good)}`).join(", ")}. Poor above: {METRICS.map((m) => `${m.label} ${shown(m.key, r.thresholds[m.key].poor)}`).join(", ")}.</p>
      </section>

      <section className="card acct-c vis vit">
        <h2>By page type (p75)</h2>
        {r.pages.length ? <div className="tw"><table className="qtt">
          <thead><tr><th>Page type</th><th className="n">Page loads measured</th>{METRICS.map((m) => <th key={m.key} className="n" title={m.what}>{m.label}</th>)}</tr></thead>
          <tbody>{r.pages.map((p) => <tr key={p.kind}><td>{kindName(p.kind)}</td><td className="n">{num(p.loads)}</td>{METRICS.map((m) => <Cell key={m.key} metric={m.key} m={p.measures[m.key]} />)}</tr>)}</tbody>
        </table></div> : <p className="muted">No page loads measured in this period yet.</p>}
      </section>

      <section className="card acct-c vis vit">
        <h2>Day by day (p75)</h2>
        <label className="vit-pick">Page type{" "}
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">All pages</option>
            {[...new Set([kind, ...r.pages.map((p) => p.kind)].filter(Boolean))].map((k) => <option key={k} value={k}>{kindName(k)}</option>)}
          </select>
        </label>
        {daysWith.length ? <div className="tw"><table className="qtt">
          <thead><tr><th>Day</th><th className="n">Page loads measured</th>{METRICS.map((m) => <th key={m.key} className="n" title={m.what}>{m.label}</th>)}</tr></thead>
          <tbody>{daysWith.map((d) => <tr key={d.day}><td>{day(d.day)}</td><td className="n">{num(Math.max(...Object.values(d.measures).map((x) => x!.n)))}</td>
            {METRICS.map((m) => <Cell key={m.key} metric={m.key} m={d.measures[m.key]} />)}</tr>)}</tbody>
        </table></div> : <p className="muted">No page loads measured in this period yet.</p>}
      </section>
    </>
  );
}
