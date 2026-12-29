// Console > Monitoring, "Errors today" (task #672, launch pipeline L6 part 2; finlit/errortrack.py, GET /api/admin/errors, administrators only).
// Server answers of 500 or more by route, and the errors visitors' browsers report (the existing /api/client-errors), each counted by fingerprint
// for the India day: the cleaned message (numbers, ids, codes, addresses and quoted values taken out), where it happened, how often, first and last.
// The same list is mailed to the team once a day (job errors-mail). Read-only.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import "../../styles/errors-admin.css";

export type ErrorRow = { id: string; count: number; source: "server" | "browser" | "mixed"; kind: string; status: number; route: string; where: string; message: string; first: string; last: string };
type Totals = { server: number; browser: number; other: number; kinds: number };
export type ErrorsReport = { day: string; totals: Totals; errors: ErrorRow[]; recent: ({ day: string } & Totals)[]; keptDays: number; note: string };

const num = (n: number) => n.toLocaleString("en-IN");
const day = (s: string) => dateFormat({ weekday: "short", day: "numeric", month: "short" }).format(new Date(s + "T00:00:00"));
const SOURCE = { server: "Server", browser: "Browser", mixed: "Other" } as const;

export function ErrorsToday() {
  const [picked, setPicked] = useState("");
  const q = useQuery<ErrorsReport, ApiError>({ queryKey: ["admin-errors", picked], queryFn: () => apiGet<ErrorsReport>(`/api/admin/errors?day=${picked}`), retry: false,
    refetchInterval: 120_000, placeholderData: (prev) => prev });
  if (q.isError) return <section className="card acct-c"><h2>Errors today</h2><div className="formerr" role="alert">{(q.error.body?.detail as string) || "The error counts could not be read."}</div></section>;
  const r = q.data;
  if (!r) return <section className="card acct-c"><h2>Errors today</h2><div className="skeleton" style={{ height: 120 }} aria-label="Loading errors" /></section>;
  const total = r.totals.server + r.totals.browser + r.totals.other;
  return (
    <section className="card acct-c errs">
      <h2>{picked ? `Errors on ${day(r.day)}` : "Errors today"}</h2>
      <p className="muted">{r.note} Kept {r.keptDays} days; the list is also mailed to the team once a day.</p>
      <div className="hstat">
        <div><b>{num(total)}</b><span>errors{total ? ` of ${num(r.totals.kinds)} kinds` : ""}</span></div>
        <div><b>{num(r.totals.server)}</b><span>server answers of 500 or more</span></div>
        <div><b>{num(r.totals.browser)}</b><span>errors in visitors' browsers</span></div>
      </div>
      {r.errors.length ? <div className="tw"><table className="qtt">
        <thead><tr><th className="n">Count</th><th>Where</th><th>Error</th><th>First, last</th></tr></thead>
        <tbody>{r.errors.map((e) => (
          <tr key={e.id}>
            <td className="n">{num(e.count)}</td>
            <td><b>{SOURCE[e.source] || e.source}</b> {e.source === "server" ? `${e.status} ` : ""}<span className="errs-where">{e.route || "—"}</span></td>
            <td><span className="errs-kind">{e.kind}</span> {e.message}{e.where && e.where !== e.route ? <small className="muted errs-place"> {e.where}</small> : null}</td>
            <td className="n">{e.first}{e.last && e.last !== e.first ? `, ${e.last}` : ""}</td>
          </tr>))}</tbody>
      </table></div> : <p className="muted">{picked ? "No errors were counted on this day." : "No errors counted today."}</p>}
      <h3>The last 14 days</h3>
      <div className="tw"><table className="qtt">
        <thead><tr><th>Day</th><th className="n">Server</th><th className="n">Browser</th><th className="n">Kinds</th></tr></thead>
        <tbody>{r.recent.map((d, i) => (
          <tr key={d.day}>
            <td><button type="button" className="errs-day" aria-pressed={r.day === d.day} onClick={() => setPicked(i === 0 ? "" : d.day)}>{i === 0 ? "Today" : day(d.day)}</button></td>
            <td className="n">{num(d.server)}</td><td className="n">{num(d.browser)}</td><td className="n">{num(d.kinds)}</td>
          </tr>))}</tbody>
      </table></div>
    </section>
  );
}
