// Console > Data health > Offloaded work (Global Desk Part 24, docs/WORLD.md): heavy batch work that runs on free machines (GitHub Actions first;
// Kaggle and an optional Oracle helper on the same contract) instead of this server. For each offloaded task: where it runs, its state (the same row
// /api/jobs/status shows), the results held now, every run in the ledger with its reason, and two buttons: send it to its runner now, or run the
// reduced version on the server now (both in the audit log; the server checks role, sign-in code, Origin and CSRF in finlit/world/offload/api.py).
// Styles: styles/world.css (wd-off- classes).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import type { JobRow } from "../../lib/jobsStatus";
import { ago } from "./WorldSourcesAdmin";
import "../../styles/world.css";

export type OffloadRun = { runId: string; runner: string; runnerLabel: string; scope: "full" | "reduced"; status: string; statusText: string; createdAt: string | null;
  dispatchedAt: string | null; deadlineAt: string | null; exportedAt: string | null; inputs: number | null; finishedAt: string | null; rows: number | null;
  computeSeconds: number | null; error: string; note: string };
type Pair = { symbol: string; beta: number; corr: number; n: number };
/** Part 14b's analog-stats: each trigger's episodes and each event kind's events in the newest snapshot, with how many figures have N of at least 8. */
export type AnalogTrigger = { key: string; label: string; episodes: number; open: number; first: string | null; last: string | null; figures: number };
export type AnalogKind = { key: string; label: string; events: number; used: number; first: string | null; last: string | null; figures: number; identification: string };
export type AnalogSummary = { triggers: AnalogTrigger[]; events: AnalogKind[]; sectors: number; episodes?: number; eventCount?: number };
/** Task #814 (FinLit AI F6): our own writer's answers of the last run, kept or dropped (by reason), its score against outside mode and the live gate. */
export type WriterSummary = { ownWriter: true; packs: number; toWrite: number; kept: number; dropped: Record<string, number>; writer: "model" | "facts" | null;
  model: string; licence: string; score: { day: string; own: number | null; outside: number | null; gap: number | null; overlap: number } | null;
  live: { ready: boolean; daysPassed: number; daysNeeded: number } };
type Results = Partial<WriterSummary> & { rows: number; companies: number; asOf: string | null; computedAt: string | null; fullCompanies: number; reducedCompanies: number;
  factors: Record<string, string>; windows: number[]; examples: { factor: string; label: string; highest: Pair[]; lowest: Pair[] }[]; note: string; error?: string;
  snapshotId?: string; scope?: "full" | "reduced"; nTooSmall?: number; analogs?: AnalogSummary };
export type OffloadTask = { name: string; title: string; what: string; runner: string; runnerLabel: string; workflow: string | null; deadlineMin: number; everyH: number;
  freshH: number; staleH: number; fallback: string; when?: string; dispatchJob?: string; job: JobRow & { lastScope?: string | null; rows?: number | null }; runs: OffloadRun[]; results: Results };
export type OffloadView = { asOf: string; tasks: OffloadTask[]; setup: { secret: boolean; dispatchKey: boolean; repo: string; ref: string } };
type Action = { status: string; error?: string; tasks: Record<string, { action: string; runId?: string; sent?: boolean; why?: string; fallback?: { status: string; rows?: number; detail?: string } }> };

/** Each task says when it is sent and by which job (Part 14a's factor statistics: weekday nights, the impact-stats job); this is the Part 24 default. */
export const DEFAULT_WHEN = "Sent in the NIGHT window (from 23:00 IST) by the offload-dispatch job";
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const ts = (s: string | null) => (s ? dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(s)) : "—");
const num = (n: number | null | undefined) => (n == null ? "—" : n.toLocaleString("en-IN"));
const span = (a: string | null, b: string | null) => (a ? `${a} to ${b ?? a}` : "—");

/** The results held, in one line: companies and figures (the betas), or episodes, events and figures (Part 14b's analogs). */
export function heldText(r: Results): string {
  const when = `Data to ${r.asOf ?? "—"} · Stored ${ago(r.computedAt)}`;
  if (r.ownWriter) {
    const dropped = Object.values(r.dropped ?? {}).reduce((a, b) => a + b, 0);
    return `${num(r.kept ?? 0)} answers kept · ${num(dropped)} dropped · ${num(r.packs ?? 0)} packs (${num(r.toWrite ?? 0)} sent to the model) · ${when}` +
      `${r.writer === "facts" ? " · the server's facts-only version (no model)" : ""}`;
  }
  if (r.analogs) {
    const a = r.analogs;
    return `${num(a.episodes ?? 0)} episodes · ${num(a.eventCount ?? 0)} events · ${num(a.sectors)} sectors · ${num(r.rows)} figures` +
      `${r.nTooSmall ? ` (${num(r.nTooSmall)} with N too small)` : ""} · ${when}${r.scope === "reduced" ? " · from the server's reduced run" : ""}`;
  }
  return `${num(r.companies)} companies · ${num(r.rows)} figures · ${when}${r.reducedCompanies ? ` · ${num(r.reducedCompanies)} from the server's reduced run` : ""}`;
}

/** The state pill: the same state the jobs page has, in words. */
export function stateText(j: Pick<JobRow, "state" | "late" | "overdue">): { label: string; tone: "ok" | "warn" | "bad" | "idle" } {
  if (j.overdue) return { label: "Overdue", tone: "bad" };
  if (j.state === "failed") return { label: "Last run failed", tone: "bad" };
  if (j.state === "degraded") return { label: "Reduced (on the server)", tone: "warn" };
  if (j.state === "running") return { label: "Running", tone: "warn" };
  if (j.late) return { label: "Late", tone: "warn" };
  return { label: "Up to date", tone: "ok" };
}

/** What the last action did, in one sentence. */
export function actionText(a: Action, task: string): string {
  const t = a.tasks[task];
  if (!t) return "Nothing to do.";
  if (t.action === "outstanding") return "A run is already on its way; it is left to finish (or to miss its deadline).";
  const sent = t.action === "dispatch" && t.sent ? `Sent to the runner as ${t.runId}.` : t.why ? `Not sent: ${t.why}.` : "";
  const fb = t.fallback ? ` The server computed the reduced version: ${t.fallback.status === "stored" ? `${num(t.fallback.rows ?? 0)} figures stored` : t.fallback.detail || t.fallback.status}.` : "";
  return (sent + fb).trim() || "Nothing to do.";
}

function TaskCard({ t }: { t: OffloadTask }) {
  const qc = useQueryClient();
  const done = () => { qc.invalidateQueries({ queryKey: ["offload-admin"] }); qc.invalidateQueries({ queryKey: ["jobs-status"] }); };
  const act = useMutation({ mutationFn: (what: "dispatch" | "fallback") => apiSend<Action>("POST", `/api/world/admin/offload/${encodeURIComponent(t.name)}/${what}`), onSuccess: done });
  const s = stateText(t.job), r = t.results;
  return (
    <section className="card acct-c wd-off-task" aria-labelledby={`wo-${t.name}`}>
      <div className="wd-adm-head">
        <h3 id={`wo-${t.name}`}>{t.title}</h3>
        <span className={`wd-state wd-${s.tone}`}>{s.label}</span>
      </div>
      <p className="muted wd-off-what">{t.what.charAt(0).toUpperCase() + t.what.slice(1)}. Task <span className="mono">{t.name}</span>.</p>
      <dl className="wd-off-facts">
        <div><dt>Runs on</dt><dd>{t.runnerLabel}{t.workflow ? <> · <span className="mono">{t.workflow}</span></> : null}</dd></div>
        <div><dt>When</dt><dd>{t.when || DEFAULT_WHEN}; results due within {+(t.deadlineMin / 60).toFixed(1)} h, or the server computes {t.fallback}.</dd></div>
        <div><dt>Now</dt><dd>{t.job.reason || "—"}</dd></div>
        <div><dt>Results held</dt><dd>{r.error ? `could not be read (${r.error})` : r.rows ? heldText(r) : "none yet"}</dd></div>
      </dl>
      <div className="wd-off-actions">
        <button className="btn" disabled={act.isPending} onClick={() => act.mutate("dispatch")}>{act.isPending && act.variables === "dispatch" ? "Sending…" : `Send to ${t.runnerLabel} now`}</button>
        <button className="btn" disabled={act.isPending} onClick={() => act.mutate("fallback")}>{act.isPending && act.variables === "fallback" ? "Computing…" : "Run the reduced version here now"}</button>
      </div>
      {act.data && <p className="muted" role="status">{actionText(act.data, t.name)}</p>}
      {act.error && <div className="formerr" role="alert">{msg(act.error)}</div>}
      <h4 className="wd-adm-sub">Runs</h4>
      {t.runs.length === 0 ? <p className="muted">No run yet: the first one is sent in the NIGHT window.</p> : (
        <div className="tw"><table className="qtt wd-adm-table wd-off-runs">
          <thead><tr><th>Run</th><th>State</th><th>Started</th><th>Finished</th><th className="n">{r.analogs ? "Sectors in" : "Companies in"}</th><th className="n">Figures out</th><th className="n">Compute</th><th>Reason</th></tr></thead>
          <tbody>{t.runs.map((x) => (
            <tr key={x.runId}>
              <td><span className="mono">{x.runId}</span><div className="muted">{x.runnerLabel} · {x.scope === "full" ? "Full" : "Reduced"}</div></td>
              <td><span className={`wd-state wd-${x.status === "ok" ? "ok" : x.status === "dispatched" || x.status === "running" || x.status === "skipped" ? "idle" : "bad"}`}>{x.statusText}</span></td>
              <td>{ts(x.dispatchedAt || x.createdAt)}{x.deadlineAt && (x.status === "dispatched" || x.status === "running") ? <div className="muted">due by {ts(x.deadlineAt)}</div> : null}</td>
              <td>{ts(x.finishedAt)}</td>
              <td className="n">{num(x.inputs)}</td>
              <td className="n">{num(x.rows)}</td>
              <td className="n">{x.computeSeconds == null ? "—" : `${x.computeSeconds} s`}</td>
              <td className="wd-off-why">{x.error || x.note || "—"}</td>
            </tr>))}</tbody>
        </table></div>
      )}
      {r.examples?.length > 0 && <>
        <h4 className="wd-adm-sub">A look at the results: highest and lowest 250-session correlation</h4>
        <div className="tw"><table className="qtt wd-off-examples">
          <thead><tr><th>World series</th><th>Highest</th><th>Lowest</th></tr></thead>
          <tbody>{r.examples.map((e) => (
            <tr key={e.factor}><td>{e.label}</td>
              <td>{e.highest.length ? e.highest.map((p) => <div key={p.symbol}>{`${p.symbol} ${p.corr.toFixed(2)} (beta ${p.beta.toFixed(2)})`}</div>) : "—"}</td>
              <td>{e.lowest.length ? e.lowest.map((p) => <div key={p.symbol}>{`${p.symbol} ${p.corr.toFixed(2)} (beta ${p.beta.toFixed(2)})`}</div>) : "—"}</td></tr>))}</tbody>
        </table></div>
        <p className="muted wd-off-note">{r.note}</p>
      </>}
      {r.ownWriter && <>
        <h4 className="wd-adm-sub">Our own writer: checks and score</h4>
        <ul className="wd-off-writer">
          <li>Dropped by reason: {Object.keys(r.dropped ?? {}).length ? Object.entries(r.dropped ?? {}).map(([k, v]) => `${k} ${num(v)}`).join(" · ") : "none"}</li>
          <li>Against the outside model (the bank's code checks): {r.score && r.score.own != null && r.score.outside != null
            ? `${r.score.own} against ${r.score.outside} on ${num(r.score.overlap)} questions (${r.score.day})` : "not scored yet"}</li>
          <li>Shown to members: {r.live?.ready ? "ready (at least equal for every one of the last days)" : `not yet: ${num(r.live?.daysPassed ?? 0)} of ${num(r.live?.daysNeeded ?? 14)} days at least equal`}</li>
          <li>Model: {r.model} ({r.licence})</li>
        </ul>
        <p className="muted wd-off-note">{r.note}</p>
      </>}
      {r.analogs && r.rows > 0 && <>
        <h4 className="wd-adm-sub">A look at the results: episodes and events in the newest snapshot</h4>
        <div className="tw"><table className="qtt wd-off-examples wd-off-analogs">
          <thead><tr><th>Episode rule</th><th className="n">Episodes</th><th>First start to last end</th><th className="n">Sector figures (N of 8 or more, t+5)</th></tr></thead>
          <tbody>{r.analogs.triggers.map((x) => (
            <tr key={x.key}><td>{x.label}</td><td className="n">{num(x.episodes)}{x.open ? ` (+${x.open} still open)` : ""}</td><td>{span(x.first, x.last)}</td><td className="n">{num(x.figures)}</td></tr>))}</tbody>
        </table></div>
        <div className="tw"><table className="qtt wd-off-examples wd-off-events">
          <thead><tr><th>Event kind</th><th className="n">Found</th><th className="n">Measured</th><th>Published</th><th className="n">Figures (N of 8 or more, [0,+5])</th></tr></thead>
          <tbody>{r.analogs.events.map((x) => (
            <tr key={x.key}><td>{x.label}{x.identification !== "checked" ? <div className="muted">matching rule not yet checked by hand</div> : null}</td>
              <td className="n">{num(x.events)}</td><td className="n">{num(x.used)}</td><td>{span(x.first, x.last)}</td><td className="n">{num(x.figures)}</td></tr>))}</tbody>
        </table></div>
        <p className="muted wd-off-note">{r.note}</p>
      </>}
    </section>
  );
}

export function OffloadAdmin() {
  const q = useQuery({ queryKey: ["offload-admin"], queryFn: () => apiGet<OffloadView>("/api/world/admin/offload"), retry: false, refetchInterval: 120_000 });
  if (q.isError) return <div className="formerr">{msg(q.error)}</div>;
  if (!q.data) return <div className="skeleton" style={{ height: 160 }} />;
  const { tasks, setup } = q.data;
  return (
    <div className="wd-adm wd-off">
      <section className="card acct-c">
        <h2>Offloaded work</h2>
        <p className="muted">Heavy batch work runs on free machines, not on this server, and its results come back through one signed upload route. A run that
          fails, is refused or misses its deadline leaves the previous results in place and raises an alert; the server then computes a reduced version.
          These tasks also appear on /api/jobs/status beside every other job.</p>
        <ul className="wd-off-setup">
          <li><b>Shared secret</b> (<span className="mono">OFFLOAD_SECRET</span>, on the server and in the repository's Actions secrets): {setup.secret ? "set" : "not set: runners cannot fetch inputs or send results"}</li>
          <li><b>Dispatch key</b> (<span className="mono">OFFLOAD_GH_TOKEN</span>, on the server): {setup.dispatchKey ? `set, for ${setup.repo} (${setup.ref})` : "not set: nothing is sent to GitHub, and the server computes the reduced version each night"}</li>
        </ul>
      </section>
      {tasks.map((t) => <TaskCard key={t.name} t={t} />)}
    </div>
  );
}
