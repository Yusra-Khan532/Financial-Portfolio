// Console > FinLit AI > Outside AI by feature (task #780, FinLit AI plan F0, docs/finlit-ai/NO-API.md): every outside AI call FinLit makes, measured at
// one choke point (backend ai/ledger.py) and summed per day (ai_cost_daily): per feature, its providers and models, calls and cost today, over 7
// days (with the failed calls) and over 30 days (tokens, seconds a call). FinLit AI's own answers stay in the Cost card above (ask_cost_log).
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { inr } from "./AskCost";

type Span = { calls: number; costUsd: number };
export type OutsideFeature = { feature: string; label: string; providers: string[]; models: string[]; today: Span; week: Span & { failed: number };
  month: Span & { inputTokens: number; outputTokens: number; secondsPerCall: number | null }; updatedAt: string | null };
export type OutsideAi = { today: string; features: OutsideFeature[]; totalUsd?: { today: number; week: number; month: number }; note?: string; error?: string };

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const n = (v: number) => v.toLocaleString("en-IN");

/** "₹12 ($0.14)" for a dollar amount. Pure: tested. */
export function money(usd: number): string {
  return `${inr(usd)} ($${usd.toFixed(usd < 1 ? 4 : 2)})`;
}

export function OutsideAiCard() {
  const q = useQuery({ queryKey: ["admin", "ai-costs", "by-feature"], queryFn: () => apiGet<OutsideAi>("/api/admin/ai-costs/by-feature"), staleTime: 60_000 });
  const d = q.data;
  return (
    <section className="card acct-c asc" aria-busy={q.isLoading} aria-labelledby="oai-h">
      <h2 id="oai-h">Outside AI by feature</h2>
      <p className="muted">Every call FinLit makes to an outside AI model, by feature: calls and cost today, this week (with the calls that failed) and this
        month. FinLit AI's own answers are in the Cost card. Plan F0: the measure the move to FinLit's own models is judged by.</p>
      {q.isError && <p className="aeng-warn" role="alert">{msg(q.error)}</p>}
      {d?.error && <p className="aeng-warn" role="alert">{d.error}</p>}
      {q.isLoading && <p className="muted" role="status">Loading…</p>}
      {d && !d.error && <>
        {d.totalUsd && <p className="asc-sum"><b>Today {money(d.totalUsd.today)}</b> <span className="muted">· 7 days {money(d.totalUsd.week)} · 30 days {money(d.totalUsd.month)}</span></p>}
        {d.features.length === 0 ? <p className="muted">No outside call recorded in the last 30 days yet.</p> :
          <div className="oai-wrap">
            <table className="oai-table">
              <caption className="muted">Per feature; the rollup is rewritten every hour</caption>
              <thead><tr><th scope="col">Feature</th><th scope="col">Provider and model</th><th scope="col">Today</th><th scope="col">7 days</th><th scope="col">30 days</th></tr></thead>
              <tbody>
                {d.features.map((f) => (
                  <tr key={f.feature} data-key={f.feature}>
                    <th scope="row">{f.label}</th>
                    <td>{f.providers.join(", ")}<span className="muted"> · {f.models.join(", ") || "—"}</span></td>
                    <td>{n(f.today.calls)} calls<br /><span className="muted">{money(f.today.costUsd)}</span></td>
                    <td>{n(f.week.calls)} calls{f.week.failed ? <span className="oai-fail"> · {n(f.week.failed)} failed</span> : null}<br />
                      <span className="muted">{money(f.week.costUsd)}</span></td>
                    <td>{n(f.month.calls)} calls<br /><span className="muted">{money(f.month.costUsd)} · {n(f.month.inputTokens)} in, {n(f.month.outputTokens)} out
                      {f.month.secondsPerCall != null ? ` · ${f.month.secondsPerCall} s a call` : ""}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>}
        {d.note && <p className="asc-src muted">{d.note}</p>}
      </>}
    </section>
  );
}
