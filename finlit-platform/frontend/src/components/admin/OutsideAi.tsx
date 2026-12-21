// Console > FinLit AI > Outside AI by feature (task #780, FinLit AI plan F0, docs/finlit-ai/NO-API.md): every outside AI call FinLit makes, measured at
// one choke point (backend ai/ledger.py) and summed per day (ai_cost_daily): per feature, its providers and models, calls and cost today, over 7
// days (with the failed calls) and over 30 days (tokens, seconds a call). FinLit AI's own answers stay in the Cost card above (ask_cost_log).
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { inr } from "./AskCost";

type Span = { calls: number; costUsd: number };
export type OutsideFeature = { feature: string; label: string; providers: string[]; models: string[]; today: Span; week: Span & { failed: number };
  month: Span & { inputTokens: number; outputTokens: number; secondsPerCall: number | null }; updatedAt: string | null };
export type Pairs = { features: { feature: string; pairs: number; today: number; storedMb: number; byVerdict: Record<string, number> }[];
  total: number; storedMb: number; growth: { day: string; pairs: number; storedMb: number }[]; error?: string;
  store?: { tableMb: number; capMb: number; pct: number | null; state: "ok" | "warn" | "over"; note: string } };
export type OutsideAi = { today: string; features: OutsideFeature[]; totalUsd?: { today: number; week: number; month: number }; note?: string; error?: string };

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const n = (v: number) => v.toLocaleString("en-IN");

/** "₹12 ($0.14)" for a dollar amount. Pure: tested. */
export function money(usd: number): string {
  return `${inr(usd)} ($${usd.toFixed(usd < 1 ? 4 : 2)})`;
}

/** "1,200 (1,150 passed) · 40 today" for a feature's kept pairs; "None yet" without. Pure: tested. */
export function pairCell(x?: Pairs["features"][number]): string {
  if (!x || !x.pairs) return "None yet";
  return `${n(x.pairs)} (${n(x.byVerdict.passed ?? 0)} passed) · ${n(x.today)} today`;
}

export function OutsideAiCard() {
  const q = useQuery({ queryKey: ["admin", "ai-costs", "by-feature"], queryFn: () => apiGet<OutsideAi>("/api/admin/ai-costs/by-feature"), staleTime: 60_000 });
  const p = useQuery({ queryKey: ["admin", "ai-costs", "pairs"], queryFn: () => apiGet<Pairs>("/api/admin/ai-costs/pairs"), staleTime: 60_000 });
  const d = q.data;
  const kept = new Map((p.data?.features ?? []).map((x) => [x.feature, x]));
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
              <thead><tr><th scope="col">Feature</th><th scope="col">Provider and model</th><th scope="col">Today</th><th scope="col">7 days</th><th scope="col">30 days</th><th scope="col">Training pairs kept</th></tr></thead>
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
                    <td>{pairCell(kept.get(f.feature))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>}
        {p.data && !p.data.error && <p className="asc-src muted">Training pairs kept (plan F1, for FinLit's own models): {n(p.data.total)} in all,
          {" "}{p.data.storedMb} MB stored{p.data.store ? `; the table is ${p.data.store.tableMb} MB of its ${n(p.data.store.capMb)} MB cap (${p.data.store.pct}%)` : ""};
          export as JSON lines at /api/admin/ai-costs/pairs/export. Public inputs only: no member data.</p>}
        {p.data?.store && p.data.store.state !== "ok" && <p className="aeng-warn" role="alert">{p.data.store.note}</p>}
        {d.note && <p className="asc-src muted">{d.note}</p>}
      </>}
    </section>
  );
}
