// Console > FinLit AI > Scorecard (task #761; docs/finlit-ai/PLAN.md "The scorecard": every claim that FinLit AI is better is one of these numbers).
// The eight measures in the plan's order, each with its target, where it stands (met, short of the target, part measured, not measured yet, not
// read just now), the number and the lines behind it, its date and where it comes from. Read from what FinLit already records (backend
// ask/scorecard.py, GET /api/admin/ai-scorecard); a measure FinLit does not record yet says so, never a guess.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";

export type ScoreStatus = "met" | "short" | "partial" | "not_measured" | "error";
export type ScoreRow = { key: string; name: string; target: string; status: ScoreStatus; value: string; lines: string[]; asOf: string | null;
  source: string; numbers: Record<string, unknown> };
export type Scorecard = { rows: ScoreRow[]; counts: Record<ScoreStatus, number>; today: string; windowDays: number; freshDays: number; builtAt: string };

export const STATUS_WORD: Record<ScoreStatus, string> = { met: "Target met", short: "Short of the target", partial: "Part measured",
  not_measured: "Not measured yet", error: "Not read just now" };
const ORDER: ScoreStatus[] = ["met", "short", "partial", "not_measured", "error"];
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");

/** The summary line: how many measures stand where, in the plan's words ("2 met, 3 short of the target ..."). Pure: tested. */
export function summary(c: Partial<Record<ScoreStatus, number>>): string {
  const parts = ORDER.filter((s) => (c[s] ?? 0) > 0).map((s) => `${c[s]} ${STATUS_WORD[s].toLowerCase()}`);
  return parts.length ? parts.join(", ") : "No measure read";
}

/** "18 Dec 2026" from an ISO date or time; "" when there is none. Pure: tested. */
export function day(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00Z` : iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" });
}

export type CoverageFamily = { key: string; name: string; read: "yes" | "no"; inDoc: "yes" | "no" | "n/a"; fresh: "yes" | "no" | "n/a";
  lastRun: string | null; freshWindow: string; docs: number | null; rows: number | null; gaps: string[]; note: string; covered: boolean };
const CHECK_WORD = { yes: "Yes", no: "No", "n/a": "Not applicable" } as const;

/** FinLit AI plan A8 (task #823): every data family FinLit holds, checked three ways, each gap said in words. */
export function CoverageTable({ families }: { families: CoverageFamily[] }) {
  return (
    <div className="asc-cov-wrap">
      <table className="asc-cov">
        <caption className="muted">Every data family FinLit holds: can FinLit AI read it, does a Learn document carry it, did its jobs run recently</caption>
        <thead><tr><th scope="col">Data</th><th scope="col">FinLit AI reads it</th><th scope="col">In a document</th><th scope="col">Fresh</th><th scope="col">Gaps</th></tr></thead>
        <tbody>
          {families.map((f) => (
            <tr key={f.key} data-key={f.key} className={f.covered ? "asc-cov-ok" : "asc-cov-gap"}>
              <th scope="row">{f.name}{f.rows != null && <span className="muted"> · about {f.rows.toLocaleString("en-IN")} rows</span>}</th>
              <td className={`asc-cov-${f.read}`}>{CHECK_WORD[f.read]}</td>
              <td className={`asc-cov-${f.inDoc}`}>{CHECK_WORD[f.inDoc]}{f.docs ? <span className="muted"> ({f.docs})</span> : null}</td>
              <td className={`asc-cov-${f.fresh}`}>{CHECK_WORD[f.fresh]}{f.lastRun ? <span className="muted"> · {day(f.lastRun)}</span> : null}</td>
              <td>{f.gaps.length ? f.gaps.join(" ") : "None"}{f.note ? <span className="muted"> {f.note}</span> : null}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AiScorecard() {
  const q = useQuery({ queryKey: ["admin", "ai-scorecard"], queryFn: () => apiGet<Scorecard>("/api/admin/ai-scorecard"), staleTime: 60_000 });
  const c = q.data;
  return (
    <section className="card acct-c asc" aria-busy={q.isLoading} aria-labelledby="asc-h">
      <h2 id="asc-h">FinLit AI scorecard</h2>
      <p className="muted">The eight measures of the FinLit AI plan: every claim that FinLit AI is better is one of these numbers; then the filing
        feed's daily count (after FinEdge ends), and every data family FinLit holds, checked three ways. Each is read from what FinLit records, with its date and where it comes from; a measure not recorded
        yet says so.</p>
      {q.isError && <p className="aeng-warn" role="alert">{msg(q.error)}</p>}
      {q.isLoading && <p className="muted" role="status">Loading…</p>}
      {c && <>
        <p className="asc-sum"><b>{summary(c.counts)}</b> <span className="muted">· cost, speed and figures over the last {c.windowDays} days, freshness over {c.freshDays} days ·
          read {day(c.builtAt)}</span></p>
        <ol className="asc-list">
          {c.rows.map((r) => (
            <li key={r.key} className={`asc-row asc-${r.status}`} data-key={r.key}>
              <div className="asc-head">
                <h3>{r.name}</h3>
                <span className={`asc-chip asc-chip-${r.status}`}>{STATUS_WORD[r.status]}</span>
              </div>
              <p className="asc-value"><b>{r.value}</b></p>
              <p className="asc-target muted">Target: {r.target}</p>
              {r.lines.length > 0 && <ul className="asc-lines">{r.lines.map((l, i) => <li key={i}>{l}</li>)}</ul>}
              {r.key === "families" && Array.isArray(r.numbers.table) && <CoverageTable families={r.numbers.table as CoverageFamily[]} />}
              <p className="asc-src muted">{r.source}{r.asOf ? ` · ${day(r.asOf)}` : ""}</p>
            </li>
          ))}
        </ol>
      </>}
    </section>
  );
}
