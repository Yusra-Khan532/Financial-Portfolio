// Console > AI quotas (Global Desk Part 23, docs/WORLD.md): the free-quota AI router's panel. Calls used and left per provider in its own quota
// day, the 20% morning reserve, the per-minute count and the next reset (IST); the current order per task with the provider in use now; the daily
// canary's scores; and the provider table editor (model id, caps, reset clock, data class, priority per task, on/off, note), each save kept in
// the audit log. Model ids are typed here only: they are Console data, never in code. Key NAMES are shown, never values. The server checks
// role, sign-in code, Origin and CSRF (backend finlit/ai/api.py). Styles: styles/ai-quotas.css (aqp- classes).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import { useUI } from "../../lib/ui";
import "../../styles/ai-quotas.css";

export type Usage = { day: string; nextReset: string; cap: number; minuteCap: number; reserve: number; reserveHeld: boolean; used: number | null; left: number | null;
  leftNow?: number | null; minuteUsed?: number; outcomes?: Record<string, number>; headers?: { remaining: number; limit: number | null; resetAt: string | null } | null; counters: boolean };
export type Provider = { id: string; provider: string; providerLabel: string; label: string; modelId: string; dailyCap: number; minuteCap: number; resetClock: string;
  dataClass: "public" | "member"; memberAllowed: boolean; kindNote: string; priorities: Record<string, number>; enabled: boolean; note: string; keyEnv: string[]; keySet: boolean;
  built: boolean; state: string; stateDetail: string; usage: Usage; demoted: boolean; demotedReason: string; canary: { score: number | null; prev: number | null; at: string | null };
  updatedBy: string | null; updatedAt: string | null };
type OrderItem = { id: string; label: string; priority: number; state: string; demoted: boolean };
type Task = { task: string; label: string; memberData: boolean; order: OrderItem[]; inUse: string | null };
type Run = { run_at: string; provider_id: string | null; score: number | null; passed: number | null; total: number | null; demoted: boolean; note: string };
export type QuotaState = { asOf: string; nowIst: string; providers: Provider[]; tasks: Task[]; clocks: Record<string, string>; taskLabels: Record<string, string>;
  brief: { lastRun: string | null; reserveShare: number }; canary: { runs: Run[]; lastRun: string | null }; cache: { cards: number; factsOnly: number };
  counts: { providers: number; ready: number; keys: string[] } };

/** How a provider's state reads, and its tone. Pure: tested. */
export const STATE: Record<string, [string, "ok" | "warn" | "off" | "idle"]> = {
  ready: ["Ready", "ok"], off: ["Switched off", "off"], "not-built": ["Client not built", "idle"], "no-key": ["Key not set", "idle"], "no-model": ["No model id", "idle"],
  exhausted: ["Day's calls used", "warn"], reserve: ["Reserve held for the brief", "warn"], minute: ["Minute cap reached", "warn"], resting: ["Resting after a 429", "warn"],
  "public-only": ["Public text only", "off"],
};
export const stateText = (s: string) => STATE[s] ?? [s, "idle" as const];

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const ist = (iso: string | null) => (iso ? dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(iso)) : "—");
const pct = (n: number | null) => (n == null ? "—" : `${Math.round(n * 100)}%`);

/** "412 of 1,000" / "412 (no cap)" / "—" when the counters cannot be read. Pure: tested. */
export function usedText(u: Usage): string {
  if (u.used == null) return "—";
  return u.cap ? `${u.used.toLocaleString("en-IN")} of ${u.cap.toLocaleString("en-IN")}` : `${u.used.toLocaleString("en-IN")} (no cap)`;
}

/** What is left now for every task, and the part held for the brief ("" when none is held). Pure: tested. */
export function leftText(u: Usage): [string, string] {
  if (u.used == null || u.left == null) return [u.cap ? "—" : "No cap", ""];
  if (u.reserveHeld && u.reserve) return [(u.leftNow ?? 0).toLocaleString("en-IN"), `+ ${Math.min(u.reserve, u.left)} held for the brief`];
  return [u.left.toLocaleString("en-IN"), ""];
}

function State({ s, detail }: { s: string; detail?: string }) {
  const [label, tone] = stateText(s);
  return <span className={`aqp-state aqp-${tone}`} title={detail || undefined}>{label}</span>;
}

type Form = { modelId: string; dailyCap: string; minuteCap: string; resetClock: string; dataClass: "public" | "member"; priorities: Record<string, string>; enabled: boolean; note: string; reason: string };
const formOf = (p: Provider, tasks: string[]): Form => ({ modelId: p.modelId, dailyCap: String(p.dailyCap), minuteCap: String(p.minuteCap), resetClock: p.resetClock,
  dataClass: p.dataClass, priorities: Object.fromEntries(tasks.map((t) => [t, p.priorities[t] != null ? String(p.priorities[t]) : ""])), enabled: p.enabled, note: p.note, reason: "" });

/** The body the editor sends: only the fields, priorities without the blank tasks. Pure: tested. */
export function bodyOf(f: Form) {
  const priorities: Record<string, number> = {};
  for (const [t, v] of Object.entries(f.priorities)) if (v.trim() !== "") priorities[t] = Number(v);
  return { modelId: f.modelId.trim(), dailyCap: Number(f.dailyCap), minuteCap: Number(f.minuteCap), resetClock: f.resetClock, dataClass: f.dataClass, priorities,
    enabled: f.enabled, note: f.note, reason: f.reason };
}

function Editor({ p, s }: { p: Provider; s: QuotaState }) {
  const qc = useQueryClient(); const { toast } = useUI();
  const tasks = Object.keys(s.taskLabels);
  const [f, setF] = useState<Form>(() => formOf(p, tasks));
  const set = (x: Partial<Form>) => setF({ ...f, ...x });
  const save = useMutation({
    mutationFn: () => apiSend<QuotaState & { changed: string[] }>("PUT", `/api/admin/ai-router/providers/${encodeURIComponent(p.id)}`, bodyOf(f)),
    onSuccess: (d) => { qc.setQueryData(["ai-quotas"], d); toast(d.changed.length ? `Saved ${p.label}: ${d.changed.join(", ")}. Kept in the audit log.` : "Nothing changed."); setF({ ...f, reason: "" }); },
  });
  const id = (k: string) => `aqp-${p.id}-${k}`;
  return (
    <details className="aqp-edit">
      <summary>Edit {p.label}</summary>
      <div className="aqp-grid">
        <label htmlFor={id("model")}>Model id<input id={id("model")} value={f.modelId} maxLength={120} spellCheck={false} placeholder={p.provider === "anthropic" ? "Empty: FinLit AI's model" : "As named by the provider"} onChange={(e) => set({ modelId: e.target.value })} /></label>
        <label htmlFor={id("day")}>Calls a day<input id={id("day")} type="number" min={0} inputMode="numeric" value={f.dailyCap} onChange={(e) => set({ dailyCap: e.target.value })} /></label>
        <label htmlFor={id("min")}>Calls a minute<input id={id("min")} type="number" min={0} inputMode="numeric" value={f.minuteCap} onChange={(e) => set({ minuteCap: e.target.value })} /></label>
        <label htmlFor={id("clock")}>Day resets<select id={id("clock")} value={f.resetClock} onChange={(e) => set({ resetClock: e.target.value })}>
          {Object.entries(s.clocks).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <label htmlFor={id("data")}>Data it may see<select id={id("data")} value={f.dataClass} onChange={(e) => set({ dataClass: e.target.value as Form["dataClass"] })}>
          <option value="public">Public text only</option>
          <option value="member" disabled={!p.memberAllowed}>Member data too{p.memberAllowed ? "" : " (not for this provider)"}</option></select></label>
        <label className="aqp-chk"><input type="checkbox" checked={f.enabled} onChange={(e) => set({ enabled: e.target.checked })} /> On</label>
      </div>
      <fieldset className="aqp-prio"><legend>Place in each task's order (1 goes first; blank: not used for that task)</legend>
        {tasks.map((t) => <label key={t} htmlFor={id(`p-${t}`)}>{t}<input id={id(`p-${t}`)} type="number" min={1} max={20} inputMode="numeric" value={f.priorities[t]}
          onChange={(e) => set({ priorities: { ...f.priorities, [t]: e.target.value } })} aria-label={`Place in the order for ${s.taskLabels[t]}`} /></label>)}
      </fieldset>
      <label className="aqp-wide" htmlFor={id("note")}>Note<input id={id("note")} value={f.note} maxLength={300} onChange={(e) => set({ note: e.target.value })} /></label>
      <label className="aqp-wide" htmlFor={id("why")}>Reason for the change (kept in the audit log)<input id={id("why")} value={f.reason} maxLength={300} placeholder="e.g. new free model" onChange={(e) => set({ reason: e.target.value })} /></label>
      <p className="muted aqp-kind">{p.providerLabel}: {p.kindNote} Key on the server: {p.keyEnv.length ? p.keyEnv.join(", ") : "none"}.</p>
      {save.error && <div className="formerr" role="alert">{msg(save.error)}</div>}
      <div className="aqp-go"><button className="btn primary" disabled={save.isPending} onClick={() => save.mutate()}>{save.isPending ? "Saving…" : "Save"}</button>
        {p.updatedAt && <span className="muted">Last changed {ist(p.updatedAt)} IST{p.updatedBy ? ` by ${p.updatedBy}` : ""}</span>}</div>
    </details>
  );
}

export function AiQuotasAdmin() {
  const qc = useQueryClient(); const { toast } = useUI();
  const q = useQuery({ queryKey: ["ai-quotas"], queryFn: () => apiGet<QuotaState>("/api/admin/ai-router"), retry: false, refetchInterval: 60_000 });
  const canary = useMutation({
    mutationFn: () => apiSend<QuotaState & { result: { status: string; note?: string } }>("POST", "/api/admin/ai-router/canary"),
    onSuccess: (d) => { qc.setQueryData(["ai-quotas"], d); toast(d.result.note ? `Canary: ${d.result.note}.` : `Canary run: ${d.result.status}.`); },
    onError: (e) => toast(msg(e)),
  });
  if (q.isError) return <div className="formerr">{msg(q.error)}</div>;
  const s = q.data;
  if (!s) return <div className="skeleton" style={{ height: 160 }} />;
  const keys = s.providers.flatMap((p) => p.keyEnv.map((k) => [k, p.keySet] as const)).filter(([k], i, a) => a.findIndex(([x]) => x === k) === i);
  return (
    <div className="aqp">
      <section className="card acct-c">
        <h2>AI quotas</h2>
        <p className="muted">Every AI call of the Global Desk goes through one router: the providers below in each task's order, each within its own daily and
          per-minute calls. A 429 or quota error moves the call to the next provider; an answer that fails a check (JSON shape, entities from the candidate list,
          figures from FinLit's data, the no-advice wording check) is tried once on the next provider; when nothing passes, the card shows its facts only. Member
          text only goes to providers marked for member data. {Math.round(s.brief.reserveShare * 100)}% of each provider's day is held until the morning brief has run.</p>
        <ul className="aqp-sum">
          <li><b>{s.counts.ready}</b> of {s.counts.providers} providers ready</li>
          <li>Morning brief: {s.brief.lastRun ? `last run ${ist(s.brief.lastRun)} IST` : "not run yet"}</li>
          <li>Canary: {s.canary.lastRun ? `last run ${ist(s.canary.lastRun)} IST` : "not run yet"}</li>
          <li>Card cache: {s.cache.cards} card(s), {s.cache.factsOnly} facts-only</li>
        </ul>
        <ul className="aqp-keys" aria-label="Keys on the server (names only)">
          {keys.map(([k, ok]) => <li key={k} className={ok ? "aqp-ok" : "aqp-idle"}><code>{k}</code> {ok ? "set" : "not set"}</li>)}
        </ul>
        <div className="aqp-go"><button className="btn" disabled={canary.isPending} onClick={() => canary.mutate()}>{canary.isPending ? "Running the canary…" : "Run the canary now"}</button>
          <span className="muted">As of {s.nowIst} IST · refreshes every minute</span></div>
      </section>

      <section className="card acct-c" aria-labelledby="aqp-calls">
        <h3 id="aqp-calls">Calls in each provider's day</h3>
        <div className="tw"><table className="qtt aqp-t">
          <thead><tr><th>Provider</th><th>State</th><th>Used</th><th>Left</th><th>This minute</th><th>Day resets (IST)</th><th>Canary</th></tr></thead>
          <tbody>{s.providers.map((p) => (
            <tr key={p.id} className={p.demoted ? "aqp-dem" : undefined}>
              <td><b>{p.label}</b><div className="muted mono">{p.id} · {p.modelId || (p.provider === "anthropic" ? "FinLit AI's model" : "no model id")} · {p.dataClass === "member" ? "member data too" : "public text only"}</div></td>
              <td><State s={p.state} detail={p.stateDetail} />{p.stateDetail && p.state !== "ready" && <div className="muted aqp-why">{p.stateDetail}</div>}</td>
              <td>{usedText(p.usage)}{p.usage.outcomes && (p.usage.outcomes.quota || p.usage.outcomes.error || p.usage.outcomes.invalid)
                ? <div className="muted aqp-why">{p.usage.outcomes.quota} quota · {p.usage.outcomes.error} failed · {p.usage.outcomes.invalid} failed a check</div> : null}</td>
              <td>{leftText(p.usage)[0]}{leftText(p.usage)[1] && <div className="muted aqp-why">{leftText(p.usage)[1]}</div>}{p.usage.headers && <div className="muted aqp-why">provider says {p.usage.headers.remaining} left</div>}</td>
              <td>{p.usage.minuteCap ? `${p.usage.minuteUsed ?? 0} of ${p.usage.minuteCap}` : "No cap"}</td>
              <td>{ist(p.usage.nextReset)}<div className="muted aqp-why">{s.clocks[p.resetClock]}</div></td>
              <td>{pct(p.canary.score)}{p.canary.prev != null && <span className="muted"> (was {pct(p.canary.prev)})</span>}
                {p.demoted && <div className="aqp-demtxt">Demoted: {p.demotedReason}</div>}</td>
            </tr>))}</tbody>
        </table></div>
      </section>

      <section className="card acct-c" aria-labelledby="aqp-order">
        <h3 id="aqp-order">Order per task</h3>
        <ul className="aqp-tasks">{s.tasks.map((t) => (
          <li key={t.task}>
            <div className="aqp-task"><b>{t.label}</b>{t.memberData && <span className="aqp-tag">member data</span>}
              <span className="muted"> · {t.inUse ? <>in use now: <b>{t.order.find((o) => o.id === t.inUse)?.label}</b></> : "no provider ready: facts only"}</span></div>
            <ol className="aqp-chain">{t.order.map((o) => (
              <li key={o.id} className={o.id === t.inUse ? "aqp-now" : undefined}><span className="aqp-n">{o.priority}</span> {o.label} <State s={o.state} />{o.demoted && <span className="aqp-demtxt"> demoted</span>}</li>))}
            </ol>
          </li>))}</ul>
      </section>

      <section className="card acct-c" aria-labelledby="aqp-canary">
        <h3 id="aqp-canary">Canary runs</h3>
        <p className="muted">Daily from 14:10 IST: five fixed public headlines through each ready provider in one call. Below 60%, or 40 points below its last run,
          a provider is moved to the end of every order until it scores 80% again.</p>
        {s.canary.runs.length === 0 ? <p className="muted">No run yet.</p> : (
          <div className="tw"><table className="qtt aqp-t"><thead><tr><th>When (IST)</th><th>Provider</th><th>Score</th><th>Right</th><th>Note</th></tr></thead>
            <tbody>{s.canary.runs.map((r, n) => <tr key={n}><td>{ist(r.run_at)}</td><td>{r.provider_id ?? "—"}</td><td>{pct(r.score)}</td>
              <td>{r.total ? `${r.passed} of ${r.total}` : "—"}</td><td>{r.note || (r.demoted ? "demoted" : "—")}</td></tr>)}</tbody></table></div>)}
      </section>

      <section className="card acct-c" aria-labelledby="aqp-table">
        <h3 id="aqp-table">Provider table</h3>
        <p className="muted">The address and key of each provider are fixed in the code; the model id, caps, reset clock, data class, order and switch are set here.
          Every save is kept in the audit log.</p>
        {s.providers.map((p) => <Editor key={`${p.id}:${p.updatedAt}`} p={p} s={s} />)}
      </section>
    </div>
  );
}
