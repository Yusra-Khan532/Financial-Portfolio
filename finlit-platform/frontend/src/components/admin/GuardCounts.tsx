// Console > Monitoring: readers turned away by the company limit (task #720; finlit/guardcount.py, GET /api/admin/model-guard, administrators only).
// By kind of reader and reason, with an estimate of how many addresses; never which. Read-only: the switch is in Feature switches.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";

export type Refused = { day: number; minute: number; addresses: number };
export type GuardReport = { days: { date: string; refused: Record<string, Refused> }[]; room: boolean };

const DAYS = 7;
const READER: Record<string, string> = { visitor4: "Visitors, address that can be shared (IPv4)", visitor6: "Visitors, address of their own (IPv6)", member: "Signed in", bot: "Named bots", flagged: "Held after asking a trap address" };
const num = (n: number) => n.toLocaleString("en-IN");
const msg = (e: unknown) => (e instanceof ApiError ? e.message : "The counts could not be loaded.");

export function GuardCounts() {
  const q = useQuery({ queryKey: ["admin-model-guard", DAYS], queryFn: () => apiGet<GuardReport>(`/api/admin/model-guard?days=${DAYS}`), retry: false, refetchInterval: 60_000 });
  const rows = (q.data?.days ?? []).flatMap((d) => Object.entries(d.refused).map(([reader, r]) => ({ date: d.date, reader, ...r })));
  return (
    <section className="card acct-c">
      <h2>Turned away by the company limit (last {DAYS} days)</h2>
      {q.isError ? <div className="formerr">{msg(q.error)}</div>
        : !q.data ? <div className="skeleton" style={{ height: 80 }} role="status" aria-label="Loading the counts" />
        : <>
          <p className="muted">Pages refused because one address opened many different companies. Many refusals from few addresses is a copier; refusals from many visitor addresses is a crowd. More room for visitors: <b>{q.data.room ? "on" : "off"}</b> (Feature switches).</p>
          {rows.length ? <div className="tw"><table className="qtt">
            <thead><tr><th>Day</th><th>Reader</th><th className="n">Addresses, about</th><th className="n">Refused: a day's limit</th><th className="n">Refused: a minute's limit</th></tr></thead>
            <tbody>{rows.map((r) => <tr key={r.date + r.reader}><td>{r.date}</td><td>{READER[r.reader] || r.reader}</td><td className="n">{num(r.addresses)}</td><td className="n">{num(r.day)}</td><td className="n">{num(r.minute)}</td></tr>)}</tbody>
          </table></div> : <p className="muted">Nobody has been turned away in this period.</p>}
        </>}
    </section>
  );
}
