// Console > FinLit AI > Deep reports written by the pipeline (task #862, FinLit AI plan A3-auto; docs/finlit-ai/A3-AUTO.md). The switch
// (deep_auto_publish, off until the shadow numbers pass: it is turned on in Console > Features), the queue of docs the pipeline may write next
// (never a rank an A3 session holds), each doc's latest version (written, held with its reasons, published) and the shadow scores beside the
// sessions' reports. Read from /api/admin/learn/deep-auto.
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";

export type DeepAutoScores = { audit_pass?: boolean; audit_errors?: number; untraced?: number; aspects?: string; prose_words?: number; slots?: number; held?: number };
export type DeepAutoDoc = { docId: string; version: number; mode: "shadow" | "new" | "rewrite"; status: "written" | "held" | "published" | "superseded";
  scores: DeepAutoScores; held: { slot: string; why: string[] }[]; model: string | null; writtenAt: string | null; publishedAt: string | null };
export type DeepAutoQueueRow = { rank: number; queue: string; doc_id: string; name: string; level: string };
export type DeepAutoData = { switch: boolean; queue: { total: number; next: DeepAutoQueueRow[]; sessionRanks: Record<string, number> } | null;
  docs: DeepAutoDoc[]; shadow: { docs: number; audit_pass: number; untraced: number; held_slots: number; slots: number } | null;
  counts: Record<string, number>; note?: string;
  rewrites?: { due: { doc_id: string; age_days: number; late: boolean }[]; late: { doc_id: string; age_days: number }[]; rewriteDays: number; maxDays: number;
    sessionReportsLate: { doc_id: string; as_of: string; age_days: number }[] } };

const n = (v: number | undefined) => (v ?? 0).toLocaleString("en-IN");
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const STATUS: Record<DeepAutoDoc["status"], string> = { written: "Written, every check passed", held: "Held", published: "Published", superseded: "Replaced by a newer version" };

/** "3 of 56 slots held: overview.intro (digits typed outside a handle)" for a held doc; "" otherwise. Pure: tested. */
export function heldLine(d: DeepAutoDoc): string {
  if (!d.held.length && !d.scores.audit_errors) return "";
  const first = d.held[0];
  const slots = d.held.length ? `${d.scores.held ?? d.held.length} of ${d.scores.slots ?? "?"} slots held` : "";
  const audit = d.scores.audit_errors ? `${d.scores.audit_errors} audit errors` : "";
  const why = first ? `: ${first.slot} (${first.why[0] ?? "no reason"})` : "";
  return [slots, audit].filter(Boolean).join(", ") + why;
}

export function DeepAutoAdmin() {
  const q = useQuery({ queryKey: ["deep-auto"], queryFn: () => apiGet<DeepAutoData>("/api/admin/learn/deep-auto"), retry: false });
  const c = q.data;
  return (
    <section className="card acct-c deepauto" aria-busy={q.isLoading}>
      <h2>Deep reports written by the pipeline</h2>
      <p className="muted">Code fills every table and figure from the fact file; FinLit's own writer on a free machine writes only the words between them,
        and a slot it gets wrong is held. Each report is audited again here before it is kept. Nothing is published while the switch is off.</p>
      {q.isError && <p className="error" role="alert">{msg(q.error)}</p>}
      {c && <>
        <p><b>Publishing:</b> {c.switch ? "on" : "off"} <span className="muted">(Console &gt; Features, deep_auto_publish; turned on only after the shadow numbers pass)</span></p>
        {c.note && <p className="muted">{c.note}</p>}
        {c.shadow && <p><b>Shadow run:</b> {n(c.shadow.docs)} reports written beside the sessions'; {n(c.shadow.audit_pass)} pass the audit; untraced figures {n(c.shadow.untraced)};
          {" "}{n(c.shadow.held_slots)} of {n(c.shadow.slots)} slots held.</p>}
        {c.rewrites && <p><b>Never older than {c.rewrites.maxDays} days:</b> {n(c.rewrites.due.length)} rewrites due (written {c.rewrites.rewriteDays} or more days ago);
          {" "}{c.rewrites.late.length || c.rewrites.sessionReportsLate.length
            ? <span className="error">past {c.rewrites.maxDays} days: {[...c.rewrites.late.map((d) => d.doc_id), ...c.rewrites.sessionReportsLate.map((d) => `${d.doc_id} (a session's)`)].join(", ")}</span>
            : `none past ${c.rewrites.maxDays} days`}.</p>}
        <p className="muted">{["written", "held", "published"].map((s) => `${s} ${n(c.counts[s])}`).join(" · ")}</p>
        {c.docs.length > 0 && <div className="tw"><table className="acct-t">
          <caption>Each doc's latest version</caption>
          <thead><tr><th scope="col">Doc</th><th scope="col">Mode</th><th scope="col">Status</th><th scope="col">Aspects</th><th scope="col">Words</th><th scope="col">Why held</th></tr></thead>
          <tbody>{c.docs.map((d) => <tr key={d.docId}><th scope="row">{d.docId} <span className="muted">v{d.version}</span></th><td>{d.mode}</td>
            <td>{STATUS[d.status]}</td><td>{d.scores.aspects ?? "—"}</td><td>{n(d.scores.prose_words)}</td><td>{heldLine(d) || "—"}</td></tr>)}</tbody>
        </table></div>}
        {c.queue && <div className="tw"><table className="acct-t">
          <caption>Next in the queue ({n(c.queue.total)} docs; the A3 sessions hold odd ranks to {c.queue.sessionRanks.odd} and even ranks to {c.queue.sessionRanks.even})</caption>
          <thead><tr><th scope="col">Rank</th><th scope="col">Doc</th><th scope="col">Level</th></tr></thead>
          <tbody>{c.queue.next.slice(0, 15).map((r) => <tr key={r.doc_id}><td>{r.rank}</td><th scope="row">{r.name}</th><td>{r.level}</td></tr>)}</tbody>
        </table></div>}
      </>}
    </section>
  );
}
