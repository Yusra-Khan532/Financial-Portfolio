// Console > FinLit AI > Industry KPIs (task #763, FinLit AI plan A2): what the doc-kpis job has read and kept. Per industry: the companies NSE
// classifies in it, their kept results filings, presentations and call transcripts, how many have been read and gave values, the values kept and the
// newest period; and the cash flow, capex and net debt rows made for every company from the yearly statements. The table itself is at
// /api/kpis/company/<symbol> and /api/kpis/industry/<key> (banks, cement, it, pharma, autos).
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";

export type KpiIndustry = { industry: string; key: string; companies: number; documents: number; read: number; withValues: number; values: number;
  companiesWithValues: number; newest: string | null };
export type KpiCoverageData = { industries: KpiIndustry[]; statements: { values: number; companies: number; at: string | null }; documentsRead: number; spentUsd: number };

const n = (v: number) => v.toLocaleString("en-IN");
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");

/** "Q2 FY27" from the newest period end ("2026-09-30"), "—" without one. Pure: tested. */
export function quarterOf(end: string | null): string {
  const m = /^(\d{4})-(\d{2})-\d{2}$/.exec(end ?? "");
  if (!m) return "—";
  const y = Number(m[1]), mo = Number(m[2]);
  const q = mo <= 3 ? 4 : mo <= 6 ? 1 : mo <= 9 ? 2 : 3;
  const fy = mo >= 4 ? y + 1 : y;
  return `Q${q} FY${String(fy % 100).padStart(2, "0")}`;
}

export function KpiCoverage() {
  const q = useQuery({ queryKey: ["kpi-coverage"], queryFn: () => apiGet<KpiCoverageData>("/api/admin/kpis/coverage"), retry: false });
  const c = q.data;
  return (
    <section className="card acct-c kpic" aria-busy={q.isLoading}>
      <h2>Industry KPIs from filings</h2>
      <p className="muted">Each value is copied from a company's own results filing, presentation or call transcript, and kept only when its quote and its
        figure are on the cited page. Cash flow, capex and net debt come from every company's yearly statements. Read by FinLit AI with the documents and
        the Learn industry docs.</p>
      {q.isError && <p className="error" role="alert">{msg(q.error)}</p>}
      {c && <>
        <div className="tw"><table className="acct-t">
          <caption>By industry</caption>
          <thead><tr><th scope="col">Industry</th><th scope="col">Companies</th><th scope="col">Documents</th><th scope="col">Read</th>
            <th scope="col">With values</th><th scope="col">Values kept</th><th scope="col">Companies with values</th><th scope="col">Newest period</th></tr></thead>
          <tbody>{c.industries.map((r) => <tr key={r.key}><th scope="row">{r.industry}</th><td>{n(r.companies)}</td><td>{n(r.documents)}</td><td>{n(r.read)}</td>
            <td>{n(r.withValues)}</td><td>{n(r.values)}</td><td>{n(r.companiesWithValues)}</td><td>{quarterOf(r.newest)}</td></tr>)}</tbody>
        </table></div>
        <p className="muted">Statements: {n(c.statements.values)} values for {n(c.statements.companies)} companies
          {c.statements.at ? `, made ${new Date(c.statements.at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" })} IST` : ", not made yet"}.
          {" "}Documents read so far: {n(c.documentsRead)}, ${c.spentUsd.toFixed(2)} in all.</p>
      </>}
    </section>
  );
}
