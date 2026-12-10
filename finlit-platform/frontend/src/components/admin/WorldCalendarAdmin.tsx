// Console > World calendar (Global Desk Part 8, docs/WORLD.md D49-D52, task #582). The economic calendar's editor: the rows of the coming weeks
// (fetched from Nasdaq and the official pages, or entered by an editor), one row added or changed at a time (an official date such as the RBI MPC,
// a global peer's results date, a survey median), and the yearly list (CSV), checked as a whole and saved only when every row is sound. A row an
// editor changed is the editor's: the job never overwrites what the editor wrote, only fills what the editor left blank. The server checks role,
// sign-in code, Origin and CSRF, runs the no-advice word check on the title, angle and note, and keeps every change in the audit log
// (world_calendar_*). Backend: finlit/world/calendar_api.py. Styles: styles/world-calendar.css (wdc-adm).
import { useState, type ChangeEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import type { CalEvent } from "../../lib/worldCalendar";
import "../../styles/world-calendar.css";

type Catalogue = { codes: string[]; official: string[]; categories: Record<string, string>; drivers: Record<string, string>; countries: Record<string, string>;
  zones: string[]; sources: { id: string; name: string }[]; forecastSources: { id: string; name: string }[]; peers: { symbol: string; name: string; driver: string }[]; csvHeader: string };
type AdminView = { from: string; to: string; events: CalEvent[]; counts: { total: number; edited: number; ahead: number; last: string | null }; ran: string | null;
  problems: string[]; catalogue: Catalogue };
type ImportResult = { ok: boolean; saved: number; rows: number; problems: string[]; preview?: { key: string; title: string; date: string; time: string; country: string }[] };

export type Draft = { country: string; title: string; date: string; time: string; tz: string; code: string; importance: number; category: string; driver: string;
  event_type: string; india_angle: string; source_id: string; source_url: string; note: string; actual: string; consensus: string; prior: string; forecast: string;
  forecast_kind: string; forecast_source: string; forecast_as_of: string; forecast_url: string; status: string; reason: string };
export const EMPTY: Draft = { country: "IN", title: "", date: "", time: "", tz: "Asia/Kolkata", code: "", importance: 2, category: "other", driver: "", event_type: "",
  india_angle: "", source_id: "rbi-mpc-schedule", source_url: "", note: "", actual: "", consensus: "", prior: "", forecast: "", forecast_kind: "", forecast_source: "",
  forecast_as_of: "", forecast_url: "", status: "scheduled", reason: "" };

const msg = (e: unknown) => {
  if (!(e instanceof ApiError)) return "Could not reach the server.";
  const p = (e.body as { problems?: string[] }).problems;
  return p?.length ? p.join("; ") : e.body.detail || e.body.status || "Failed";
};

/** A stored row as the form's draft, in its own time zone's wall clock (IST unless the row was entered in another). */
export function draftOf(e: CalEvent): Draft {
  const at = new Date(e.at), ist = new Date(at.getTime() + 5.5 * 3600_000).toISOString();
  return { ...EMPTY, country: e.country, title: e.title, date: ist.slice(0, 10), time: e.allDay ? "" : ist.slice(11, 16), tz: "Asia/Kolkata", code: e.code || "",
    importance: e.importance, category: e.category, driver: e.driver || "", event_type: e.eventType || "", india_angle: e.angle || "", source_id: e.source.id,
    source_url: e.source.url || "", note: e.note || "", actual: e.actual || "", prior: e.prior || "",
    consensus: e.forecast?.kind === "consensus" ? e.forecast.value : "", status: e.status };
}

function Field({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return <label className={`fld wdc-adm-f${wide ? " wdc-adm-wide" : ""}`}><span>{label}</span>{children}</label>;
}

function Editor({ cat, draft, setDraft, editing, done }: { cat: Catalogue; draft: Draft; setDraft: (d: Draft) => void; editing: number | null; done: () => void }) {
  const on = (k: keyof Draft) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
    setDraft({ ...draft, [k]: k === "importance" ? Number(e.target.value) : e.target.value });
  const save = useMutation({
    mutationFn: () => apiSend<{ event: CalEvent }>(editing ? "PUT" : "POST", editing ? `/api/world/admin/calendar/${editing}` : "/api/world/admin/calendar", draft),
    onSuccess: done,
  });
  const srcs = [...cat.sources];
  return (
    <section className="card acct-c wdc-adm-ed" aria-labelledby="wdc-adm-ed-h">
      <h3 id="wdc-adm-ed-h">{editing ? "Change this row" : "Add one event"}</h3>
      <p className="muted">From an official page: the RBI's MPC schedule, MoSPI's release calendar, BLS's schedule, a company's investor-relations page. The time is the
        local time in the zone chosen; leave it blank for a date-only event. An official meeting (RBI, Fed, ECB, BoJ) takes Nasdaq's figures when Nasdaq lists it.</p>
      <div className="wdc-adm-grid">
        <Field label="Country"><select value={draft.country} onChange={on("country")}>{Object.entries(cat.countries).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Title" wide><input value={draft.title} onChange={on("title")} maxLength={160} placeholder="e.g. RBI repo rate decision (MPC)" /></Field>
        <Field label="Date"><input type="date" value={draft.date} onChange={on("date")} /></Field>
        <Field label="Time (local, optional)"><input type="time" value={draft.time} onChange={on("time")} /></Field>
        <Field label="Time zone"><select value={draft.tz} onChange={on("tz")}>{cat.zones.map((z) => <option key={z}>{z}</option>)}</select></Field>
        <Field label="Catalogue code"><select value={draft.code} onChange={on("code")}><option value="">From the title</option>{cat.codes.map((c) => <option key={c}>{c}</option>)}</select></Field>
        <Field label="Importance for India"><select value={draft.importance} onChange={on("importance")}><option value={3}>High</option><option value={2}>Medium</option><option value={1}>Low</option></select></Field>
        <Field label="Category"><select value={draft.category} onChange={on("category")}>{Object.entries(cat.categories).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Driver"><select value={draft.driver} onChange={on("driver")}><option value="">From the catalogue</option>{Object.entries(cat.drivers).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></Field>
        <Field label="Source"><select value={draft.source_id} onChange={on("source_id")}>{srcs.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
        <Field label="Source page (https)" wide><input value={draft.source_url} onChange={on("source_url")} maxLength={400} placeholder="https://" /></Field>
        <Field label="India angle (optional; the catalogue's when blank)" wide><textarea value={draft.india_angle} onChange={on("india_angle")} maxLength={300} rows={2} /></Field>
        <Field label="Note (optional)" wide><input value={draft.note} onChange={on("note")} maxLength={300} /></Field>
        <Field label="Actual"><input value={draft.actual} onChange={on("actual")} maxLength={24} /></Field>
        <Field label="Consensus"><input value={draft.consensus} onChange={on("consensus")} maxLength={24} /></Field>
        <Field label="Prior"><input value={draft.prior} onChange={on("prior")} maxLength={24} /></Field>
        <Field label="Survey or nowcast figure"><input value={draft.forecast} onChange={on("forecast")} maxLength={24} placeholder="e.g. 4.1%" /></Field>
        <Field label="Its kind"><select value={draft.forecast_kind} onChange={on("forecast_kind")}><option value="">None</option><option value="survey">Survey median</option><option value="nowcast">Nowcast</option></select></Field>
        <Field label="Its source"><select value={draft.forecast_source} onChange={on("forecast_source")}><option value="">None</option>{cat.forecastSources.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
        <Field label="Its as-of date"><input type="date" value={draft.forecast_as_of} onChange={on("forecast_as_of")} /></Field>
        <Field label="Its page (https)"><input value={draft.forecast_url} onChange={on("forecast_url")} maxLength={400} /></Field>
        <Field label="Status"><select value={draft.status} onChange={on("status")}><option value="scheduled">Scheduled</option><option value="released">Released</option><option value="cancelled">Cancelled</option></select></Field>
        <Field label="Reason (kept in the audit log)" wide><input value={draft.reason} onChange={on("reason")} maxLength={200} placeholder="e.g. RBI MPC schedule 2027-28" /></Field>
      </div>
      {save.error && <div className="formerr" role="alert">{msg(save.error)}</div>}
      {save.isSuccess && <p className="muted" role="status">Saved.</p>}
      <div className="wdc-adm-act">
        <button type="button" className="btn primary" disabled={save.isPending || !draft.title || !draft.date} onClick={() => save.mutate()}>{save.isPending ? "Saving…" : editing ? "Save the change" : "Add the event"}</button>
        {editing && <button type="button" className="btn" onClick={() => { setDraft(EMPTY); done(); }}>Cancel</button>}
      </div>
    </section>
  );
}

function YearlyList({ header, done }: { header: string; done: () => void }) {
  const [csv, setCsv] = useState("");
  const [reason, setReason] = useState("");
  const run = useMutation({ mutationFn: (dry: boolean) => apiSend<ImportResult>("POST", "/api/world/admin/calendar/import", { csv, dry_run: dry, reason }),
    onSuccess: (r, dry) => { if (!dry && r.ok) done(); } });
  const r = run.data;
  return (
    <section className="card acct-c wdc-adm-ed" aria-labelledby="wdc-adm-imp-h">
      <h3 id="wdc-adm-imp-h">The yearly list (CSV)</h3>
      <p className="muted">One row per event, at most 400. Every row is checked; nothing is saved unless every row is sound. The same list saved again updates its rows.
        Columns: <code>{header}</code>.</p>
      <label className="fld wdc-adm-f wdc-adm-wide"><span>Rows</span><textarea value={csv} onChange={(e) => setCsv(e.target.value)} rows={6} spellCheck={false} placeholder={header} /></label>
      <label className="fld wdc-adm-f wdc-adm-wide"><span>Reason (kept in the audit log)</span><input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={200} /></label>
      <div className="wdc-adm-act">
        <button type="button" className="btn" disabled={!csv.trim() || run.isPending} onClick={() => run.mutate(true)}>Check the list</button>
        <button type="button" className="btn primary" disabled={!csv.trim() || run.isPending || !r?.ok} onClick={() => run.mutate(false)}>Save every row</button>
      </div>
      {run.error && <div className="formerr" role="alert">{msg(run.error)}</div>}
      {r && (r.problems.length ? <ul className="formerr wdc-adm-probs" role="alert">{r.problems.map((p) => <li key={p}>{p}</li>)}</ul>
        : <p className="muted" role="status">{r.saved ? `Saved ${r.saved} rows.` : `${r.rows} rows checked; nothing wrong found. Save to keep them.`}</p>)}
    </section>
  );
}

export function WorldCalendarAdmin() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["world-calendar-admin"], queryFn: () => apiGet<AdminView>("/api/world/admin/calendar"), retry: false });
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [editing, setEditing] = useState<number | null>(null);
  const refresh = () => { setEditing(null); qc.invalidateQueries({ queryKey: ["world-calendar-admin"] }); qc.invalidateQueries({ queryKey: ["world", "calendar"] }); };
  const remove = useMutation({ mutationFn: (id: number) => apiSend<{ outcome: string }>("DELETE", `/api/world/admin/calendar/${id}`), onSuccess: refresh });
  if (q.isError) return <div className="formerr">{msg(q.error)}</div>;
  if (!q.data) return <div className="skeleton wdc-skel" />;
  const v = q.data;
  return (
    <div className="wdc-adm">
      <section className="card acct-c">
        <h2>World calendar</h2>
        <p className="muted">{v.counts.total} rows stored, {v.counts.ahead} ahead, {v.counts.edited} entered or changed by an editor. The world-calendar job reads Nasdaq's
          calendar and the Fed, ECB and Bank of Japan pages twice a day and again in each release's window{v.ran ? `; it last ran ${dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(v.ran))} IST` : ""}.
          Public page: <a href="/world/calendar">/world/calendar</a>.</p>
        {v.problems.length > 0 && <ul className="wdc-adm-probs">{v.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      </section>
      <Editor cat={v.catalogue} draft={draft} setDraft={setDraft} editing={editing} done={refresh} />
      <YearlyList header={v.catalogue.csvHeader} done={refresh} />
      <section className="card acct-c" aria-labelledby="wdc-adm-rows-h">
        <h3 id="wdc-adm-rows-h">Rows from {v.from} to {v.to}</h3>
        {remove.error && <div className="formerr" role="alert">{msg(remove.error)}</div>}
        <div className="tw"><table className="qtt wdc-adm-t">
          <thead><tr><th>When (IST)</th><th>Country</th><th>Event</th><th>Actual</th><th>Source</th><th>Change</th></tr></thead>
          <tbody>{v.events.map((e) => (
            <tr key={e.id}>
              <td>{e.ist}</td><td>{e.country}</td>
              <td><b>{e.title}</b><div className="muted">{e.importanceLabel} · {e.categoryLabel}{e.edited ? " · Editor's row" : ""}{e.status === "cancelled" ? " · Cancelled" : ""}</div></td>
              <td>{e.actual || "—"}</td><td>{e.source.name}</td>
              <td className="wdc-adm-btns">
                <button type="button" className="btn sm" onClick={() => { setDraft(draftOf(e)); setEditing(e.id); document.getElementById("wdc-adm-ed-h")?.scrollIntoView?.({ behavior: "smooth", block: "start" }); }}>Edit</button>
                <button type="button" className="btn sm" disabled={remove.isPending} onClick={() => { if (window.confirm(e.key.startsWith("editor:") ? "Remove this row?" : "Mark this row cancelled? (A fetched row would come back; it is kept as cancelled.)")) remove.mutate(e.id); }}>
                  {e.key.startsWith("editor:") ? "Remove" : "Cancel"}</button>
              </td>
            </tr>))}</tbody>
        </table></div>
      </section>
    </div>
  );
}
