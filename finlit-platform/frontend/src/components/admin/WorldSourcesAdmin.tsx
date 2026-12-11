// Console > World sources (Global Desk Part 22, docs/WORLD.md): every fallback group the desk reads, the source serving it now and since when, what
// the last check tried, the newest items, and each source's health, last success, newest item, last error and rest, with a switch to turn a source
// off (the group is then served by the next source on the next job run, or at once with "Check now"). The server checks role, sign-in code,
// Origin and CSRF (finlit/world/api.py); switches are kept in the audit log. Styles: styles/world.css (wd- classes).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import { healthText, type SourceHealth } from "../../lib/world";
import "../../styles/world.css";

type Tried = { id: string; outcome: string; detail: string };
type Item = { source_id: string; kind: string; key: string; title: string; value?: number | null; unit?: string; url?: string; as_of: string; extra?: { prev?: number; prevDate?: string } };
type Src = { id: string; name: string; priority: number; status: "planned" | "active"; part: number; method: string; endpoint: string | null; relay: boolean;
  keyEnv: string | null; keySet: boolean | null; refresh: string; delay: string; maxAgeH: number; enabled: boolean; health: SourceHealth; adapter: string | null;
  lastSuccess: string | null; lastError: string | null; lastErrorAt: string | null; lastAttempt: string | null; newestItem: string | null; items: number | null;
  failCount: number; retryAt: string | null; backoffS: number; attribution: string };
type Group = { group: string; topic?: string; area?: string; sources: Src[]; serving: string | null; servingSince: string | null; checkedAt: string | null; newestAt: string | null; note: string;
  tried: Tried[]; items: Item[]; itemCount: number; built: boolean; active: boolean; byJob: boolean };
type View = { groups: Group[]; asOf: string; counts: { groups: number; byJob: number; sources: number; withAdapter: number; off: number } };
type Check = { group: string; serving: string | null; answered: boolean; switched: boolean; note: string };

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const ts = (s: string | null) => (s ? dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(s)) : "—");

/** "12 min ago", "5 h ago", "3 days ago" (or "in 10 min" for a time ahead). */
export function ago(iso: string | null, now = Date.now()): string {
  if (!iso) return "—";
  const ms = now - new Date(iso).getTime();
  if (Math.abs(ms) < 60_000) return "just now";
  const a = Math.round(Math.abs(ms) / 60_000), unit = a < 60 ? `${a} min` : a < 48 * 60 ? `${Math.round(a / 60)} h` : `${Math.round(a / 1440)} days`;
  return ms < 0 ? `in ${unit}` : `${unit} ago`;
}

const OUTCOME: Record<string, string> = { ok: "answered", stale: "answered, but old", failed: "failed", off: "switched off", resting: "resting",
  "no-adapter": "no adapter yet", "no-key": "key not set" };

function Health({ s }: { s: Src }) {
  const h = s.health === "waiting" ? { label: s.adapter ? "Not checked yet" : "No adapter yet", tone: "idle" } : healthText(s);
  return <span className={`wd-state wd-${h.tone}`}>{s.health === "off" ? "Switched off" : h.label}</span>;
}

function ItemLine({ i }: { i: Item }) {
  const text = i.kind === "value" ? `${i.title}: ${i.value}${i.unit === "%" ? "%" : ` ${i.unit ?? ""}`}` + (i.extra?.prev != null ? ` (previous ${i.extra.prev}${i.unit === "%" ? "%" : ""})` : "") : i.title;
  return <li>{i.url && i.kind === "story" ? <a href={i.url} target="_blank" rel="noopener noreferrer">{text}</a> : text} <span className="muted">· {ts(i.as_of)} · {i.source_id}</span></li>;
}

function GroupCard({ g }: { g: Group }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const refresh = () => qc.invalidateQueries({ queryKey: ["world-admin"] });
  const check = useMutation({ mutationFn: () => apiSend<Check>("POST", `/api/world/admin/groups/${encodeURIComponent(g.group)}/check`), onSuccess: refresh });
  const flip = useMutation({ mutationFn: (s: Src) => apiSend("PUT", `/api/world/admin/sources/${encodeURIComponent(s.id)}`, { enabled: !s.enabled, note }), onSuccess: refresh });
  const serving = g.sources.find((s) => s.id === g.serving);
  return (
    <section className="card acct-c wd-adm-group" aria-labelledby={`wg-${g.group}`}>
      <div className="wd-adm-head">
        <h3 id={`wg-${g.group}`}>{g.topic || g.group}{g.topic && g.topic !== g.group && <code className="wd-adm-code">{g.group}</code>}</h3>   {/* task #572: the topic's plain name, its code beside it */}
        <span className="muted">{g.byJob ? "Served by the world-sources job" : g.built ? "Not in use yet (check by hand)" : "No adapter yet"}</span>
        {g.built && <button className="btn" disabled={check.isPending} onClick={() => check.mutate()}>{check.isPending ? "Checking…" : "Check now"}</button>}
      </div>
      {g.built && (
        <p className="wd-adm-serving">
          {serving ? <>In use: <b>{serving.name}</b> since {ts(g.servingSince)}</> : <>No source has served this group yet.</>}
          {g.checkedAt && <span className="muted"> · Last checked {ago(g.checkedAt)}</span>}
          {g.note && !g.note.startsWith("served by") && <span className="muted"> · {g.note}</span>}
        </p>
      )}
      {check.data && <p className="muted" role="status">Checked: {check.data.answered ? `served by ${check.data.serving}` : "no source answered"}{check.data.switched ? " (switched)" : ""}.</p>}
      {(check.error || flip.error) && <div className="formerr" role="alert">{msg(check.error || flip.error)}</div>}
      {g.tried.length > 0 && <p className="wd-adm-tried">Last check: {g.tried.map((t, n) => <span key={t.id + n} className="wd-adm-try" title={t.detail}>{t.id}: {OUTCOME[t.outcome] ?? t.outcome}</span>)}</p>}
      <div className="tw"><table className="qtt wd-adm-table">
        <thead><tr><th>#</th><th>Source</th><th>State</th><th>Last success</th><th>Newest item</th><th>Last error</th><th>Read by</th><th>Switch</th></tr></thead>
        <tbody>{g.sources.map((s) => (
          <tr key={s.id} className={s.id === g.serving ? "wd-adm-in" : undefined}>
            <td>{s.priority}</td>
            <td><b>{s.name}</b><div className="muted mono">{s.id}{s.status === "planned" ? ` · Part ${s.part}` : ""}{s.relay ? " · Relay" : ""}{s.keyEnv ? ` · ${s.keyEnv} ${s.keySet ? "set" : "not set"}` : ""}</div>
              <div className="muted">{s.refresh} · {s.delay} · Old after {s.maxAgeH} h</div></td>
            <td><Health s={s} />{s.id === g.serving && <div className="wd-adm-now">In use now</div>}</td>
            <td>{ago(s.lastSuccess)}{s.items != null && s.lastSuccess && <div className="muted">{s.items} item(s)</div>}</td>
            <td>{ago(s.newestItem)}</td>
            <td>{s.lastError ? <><span>{s.lastError}</span><div className="muted">{ago(s.lastErrorAt)}{s.failCount ? ` · ${s.failCount} in a row` : ""}{s.retryAt && new Date(s.retryAt).getTime() > Date.now() ? ` · Next try ${ago(s.retryAt)}` : ""}</div></> : "—"}</td>
            <td>{s.adapter ?? <span className="muted">not built yet</span>}</td>
            <td><button className="btn" aria-pressed={!s.enabled} disabled={flip.isPending} onClick={() => flip.mutate(s)}
              aria-label={`${s.enabled ? "Switch off" : "Switch on"} ${s.name}`}>{s.enabled ? "Switch off" : "Switch on"}</button></td>
          </tr>))}</tbody>
      </table></div>
      {g.items.length > 0 && <><h4 className="wd-adm-sub">Newest items ({g.itemCount} kept)</h4><ul className="wd-adm-items">{g.items.map((i) => <ItemLine key={i.source_id + i.key} i={i} />)}</ul></>}
      {g.built && <label className="fld wd-adm-note"><span>Reason for a switch (kept in the audit log)</span><input value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} placeholder="e.g. drill: primary off" /></label>}
    </section>
  );
}

export function WorldSourcesAdmin() {
  const q = useQuery({ queryKey: ["world-admin"], queryFn: () => apiGet<View>("/api/world/admin/sources"), retry: false, refetchInterval: 60_000 });
  if (q.isError) return <div className="formerr">{msg(q.error)}</div>;
  if (!q.data) return <div className="skeleton" style={{ height: 160 }} />;
  const { groups, counts } = q.data;
  const built = groups.filter((g) => g.built), rest = groups.filter((g) => !g.built);
  return (
    <div className="wd-adm">
      <section className="card acct-c">
        <h2>World sources</h2>
        <p className="muted">The Global Desk reads every source through one adapter, and serves each group from its first healthy source. {counts.byJob} group(s) are
          served by the world-sources job every 15 minutes; {counts.withAdapter} of {counts.sources} sources have an adapter; {counts.off} switched off.
          A source that fails rests (15 minutes, doubling up to 6 hours) and the next one in its group serves. Public list: <a href="/world/sources">/world/sources</a>.</p>
      </section>
      {built.map((g) => <GroupCard key={g.group} g={g} />)}
      <details className="card acct-c wd-adm-rest">
        <summary>Groups without an adapter yet ({rest.length})</summary>
        <div className="tw"><table className="qtt"><thead><tr><th>Group</th><th>Sources, in fallback order</th></tr></thead>
          <tbody>{rest.map((g) => <tr key={g.group}><td className="mono">{g.group}</td><td>{g.sources.map((s) => `${s.name} (Part ${s.part}${s.status === "active" ? ", in use by its own job" : ""}${s.enabled ? "" : ", switched off"})`).join(" → ")}</td></tr>)}</tbody>
        </table></div>
      </details>
    </div>
  );
}
