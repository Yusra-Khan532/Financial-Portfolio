// Console > Driver rules (Global Desk Part 9, docs/WORLD.md, task #580). The channel rule base behind the driver library (/world/drivers): pick a
// driver, edit its library card (what "rises" means, a note, the market reading, two or more dated sources), mark it reviewed, and add or edit the
// rules that say which NSE sector, industry or basic industry it reaches, through which channel, which way it tends to push it and why; plus the
// company notes (importer, exporter, overseas plant, business). Every line is checked as you type (POST /api/world/admin/rules/check): the sentence
// a reader will see and any problem (advice words, a target that does not exist, a missing source). A rule with a problem can be kept as a draft but
// not published. The server checks role, sign-in code, Origin and CSRF, keeps every version (immutable) and writes the audit log
// (finlit/world/channels_api.py). Styles: styles/world-drivers.css (wdl-ed- classes).
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import { EFFECT_MARK, type Effect, type Source, type Strength } from "../../lib/worldDrivers";
import "../../styles/world-drivers.css";

type Status = "active" | "draft" | "retired";
type Level = "sector" | "industry" | "basic_industry";
type Basis = "exporter" | "importer" | "overseas" | "business";
interface Base { id: number; driver: string; channel: string; effect: Effect; tends: string; why: string; strength: Strength; caveat: string; sources: Source[];
  status: Status; version: number; origin: "seed" | "editor"; edited: boolean; updatedBy: string | null; updatedAt: string | null; line: string | null; problems: string[] }
export interface AdminRule extends Base { level: Level; code: string; name: string | null; sector: string | null }
export interface AdminCompany extends Base { symbol: string; basis: Basis; name: string | null }
export interface AdminCard { code: string; name: string; familyLabel: string; what: string; move: string | null; note: string; series: string | null; sources: Source[];
  version: number | null; edited: boolean | null; reviewedBy: string | null; reviewedAt: string | null; problems: string[]; rules: Record<Status, number> }
interface Target { code: string; level: Level; name: string; sector: string; industry: string | null }
export interface AdminView { drivers: AdminCard[]; channels: { code: string; name: string; mechanism: string; line: string }[]; rules: AdminRule[]; companies: AdminCompany[];
  series: { key: string; label: string }[]; targets: Target[]; reviewDays: number;
  labels: { effect: Record<Effect, string>; strength: Record<Strength, string>; level: Record<Level, string>; basis: Record<Basis, string> } }
interface Version { version: number; action: string; actor: string; at: string; reason: string; snapshot: Record<string, unknown> }

const KEY = ["world-driver-rules"];
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const probsOf = (e: unknown): string[] => (e instanceof ApiError && Array.isArray((e.body as { problems?: unknown }).problems) ? (e.body as { problems: string[] }).problems : []);
const day = (s: string | null) => (s ? dateFormat({ day: "numeric", month: "short", year: "numeric" }).format(new Date(s)) : "never");
const STATUS_WORD: Record<Status, string> = { active: "Published", draft: "Draft", retired: "Retired" };
const n = (k: number, one: string) => `${k.toLocaleString("en-IN")} ${one}${k === 1 ? "" : "s"}`;
const blankSource = (): Source => ({ title: "", url: "", publisher: "", date: "" });

function useDebounced<T>(v: T, ms = 350): T {
  const [d, setD] = useState(v);
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t); }, [v, ms]);
  return d;
}

/** Days since the card was last reviewed; null when never. */
export function reviewAge(at: string | null, now: number = Date.now()): number | null {
  return at ? Math.floor((now - new Date(at).getTime()) / 86_400_000) : null;
}

function Sources({ value, onChange, label }: { value: Source[]; onChange: (s: Source[]) => void; label: string }) {
  const set = (i: number, k: keyof Source, v: string) => onChange(value.map((s, j) => (j === i ? { ...s, [k]: v } : s)));
  return (
    <fieldset className="wdl-ed-srcs">
      <legend>{label}</legend>
      {value.map((s, i) => (
        <div key={i} className="wdl-ed-src">
          <label className="fld"><span>Title</span><input value={s.title} onChange={(e) => set(i, "title", e.target.value)} maxLength={300} /></label>
          <label className="fld"><span>Link (https)</span><input value={s.url} onChange={(e) => set(i, "url", e.target.value)} maxLength={600} inputMode="url" /></label>
          <label className="fld"><span>Publisher</span><input value={s.publisher} onChange={(e) => set(i, "publisher", e.target.value)} maxLength={200} /></label>
          <label className="fld"><span>Date (YYYY-MM-DD)</span><input value={s.date} onChange={(e) => set(i, "date", e.target.value)} maxLength={10} placeholder="2026-12-07" /></label>
          <button type="button" className="btn" onClick={() => onChange(value.filter((_, j) => j !== i))} aria-label={`Remove source ${i + 1}`}>Remove</button>
        </div>))}
      <button type="button" className="btn" onClick={() => onChange([...value, blankSource()])}>Add a source</button>
    </fieldset>
  );
}

type Draft = { kind: "sector" | "company"; id: number | null; driver: string; channel: string; level: Level; code: string; symbol: string; basis: Basis; effect: Effect;
  tends: string; why: string; strength: Strength; caveat: string; sources: Source[]; status: Status; reason: string };

const fromRule = (r: AdminRule): Draft => ({ kind: "sector", id: r.id, driver: r.driver, channel: r.channel, level: r.level, code: r.code, symbol: "", basis: "business",
  effect: r.effect, tends: r.tends, why: r.why, strength: r.strength, caveat: r.caveat, sources: r.sources, status: r.status, reason: "" });
const fromCompany = (c: AdminCompany): Draft => ({ kind: "company", id: c.id, driver: c.driver, channel: c.channel, level: "sector", code: "", symbol: c.symbol, basis: c.basis,
  effect: c.effect, tends: c.tends, why: c.why, strength: c.strength, caveat: c.caveat, sources: c.sources, status: c.status, reason: "" });
const blank = (kind: Draft["kind"], driver: string, channel: string): Draft => ({ kind, id: null, driver, channel, level: "industry", code: "", symbol: "", basis: "importer",
  effect: "headwind", tends: "", why: "", strength: "moderate", caveat: "", sources: [], status: "draft", reason: "" });

function body(d: Draft) {
  const common = { driver: d.driver, channel: d.channel, effect: d.effect, tends: d.tends, why: d.why, strength: d.strength, caveat: d.caveat,
    sources: d.sources.filter((s) => s.title.trim() || s.url.trim()), status: d.status, reason: d.reason };
  return d.kind === "sector" ? { ...common, level: d.level, code: d.code } : { ...common, symbol: d.symbol.trim().toUpperCase(), basis: d.basis };
}

function RuleForm({ v, start, onClose }: { v: AdminView; start: Draft; onClose: () => void }) {
  const qc = useQueryClient();
  const [d, setD] = useState<Draft>(start);
  const set = <K extends keyof Draft>(k: K, val: Draft[K]) => setD((x) => ({ ...x, [k]: val }));
  const targets = useMemo(() => v.targets.filter((t) => t.level === d.level), [v.targets, d.level]);
  const live = useDebounced(JSON.stringify({ kind: d.kind, rule: body(d) }));
  const sent = JSON.parse(live) as { kind: Draft["kind"]; rule: { code?: string; symbol?: string } };   // what the check would send (debounced)
  const ready = sent.kind === "sector" ? !!sent.rule.code : /^[A-Za-z0-9&][A-Za-z0-9&_.-]{0,29}$/.test(sent.rule.symbol ?? "");   // it needs a target or a symbol
  const check = useQuery({ queryKey: [...KEY, "check", live], queryFn: () => apiSend<{ line: string | null; problems: string[] }>("POST", "/api/world/admin/rules/check", sent),
    retry: false, staleTime: 60_000, enabled: ready });
  const save = useMutation({
    mutationFn: () => apiSend<AdminRule | AdminCompany>(d.id == null ? "POST" : "PUT",
      `/api/world/admin/${d.kind === "sector" ? "rules" : "company-rules"}${d.id == null ? "" : `/${d.id}`}`, body(d)),
    onSuccess: () => { qc.invalidateQueries({ queryKey: KEY }); onClose(); },
  });
  const probs = save.error ? probsOf(save.error) : check.data?.problems ?? [];
  const what = d.kind === "sector" ? "rule" : "company note";
  return (
    <form className="card acct-c wdl-ed-form" aria-label={`${d.id == null ? "Add" : "Edit"} a ${what}`} onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <h3>{d.id == null ? `Add a ${what}` : `Edit ${what} #${d.id}`}</h3>
      <div className="wdl-ed-row">
        <label className="fld"><span>Channel</span><select value={d.channel} onChange={(e) => set("channel", e.target.value)}>
          {v.channels.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}</select></label>
        {d.kind === "sector" ? <>
          <label className="fld"><span>Level</span><select value={d.level} onChange={(e) => setD((x) => ({ ...x, level: e.target.value as Level, code: "" }))}>
            {(Object.keys(v.labels.level) as Level[]).map((l) => <option key={l} value={l}>{v.labels.level[l]}</option>)}</select></label>
          <label className="fld wdl-ed-wide"><span>NSE {v.labels.level[d.level].toLowerCase()}</span><select value={d.code} onChange={(e) => set("code", e.target.value)}>
            <option value="">Choose one</option>
            {targets.map((t) => <option key={t.code} value={t.code}>{t.name}{t.level !== "sector" ? ` (${t.level === "basic_industry" ? t.industry : t.sector})` : ""}</option>)}</select></label>
        </> : <>
          <label className="fld"><span>NSE symbol</span><input value={d.symbol} onChange={(e) => set("symbol", e.target.value)} maxLength={30} placeholder="e.g. RELIANCE" /></label>
          <label className="fld"><span>Basis</span><select value={d.basis} onChange={(e) => set("basis", e.target.value as Basis)}>
            {(Object.keys(v.labels.basis) as Basis[]).map((b) => <option key={b} value={b}>{v.labels.basis[b]}</option>)}</select></label>
        </>}
      </div>
      <div className="wdl-ed-row">
        <label className="fld"><span>Direction</span><select value={d.effect} onChange={(e) => set("effect", e.target.value as Effect)}>
          {(Object.keys(v.labels.effect) as Effect[]).map((k) => <option key={k} value={k}>{EFFECT_MARK[k]} {v.labels.effect[k]}</option>)}</select></label>
        <label className="fld"><span>Strength</span><select value={d.strength} onChange={(e) => set("strength", e.target.value as Strength)}>
          {(Object.keys(v.labels.strength) as Strength[]).map((k) => <option key={k} value={k}>{v.labels.strength[k]}</option>)}</select></label>
        <label className="fld"><span>Status</span><select value={d.status} onChange={(e) => set("status", e.target.value as Status)}>
          {(Object.keys(STATUS_WORD) as Status[]).map((k) => <option key={k} value={k}>{STATUS_WORD[k]}</option>)}</select></label>
      </div>
      <label className="fld"><span>Tends to … (finish the sentence: what companies tend to see, never what anyone should do)</span>
        <input value={d.tends} onChange={(e) => set("tends", e.target.value)} maxLength={300} placeholder="e.g. face higher fuel bills" /></label>
      <label className="fld"><span>Why (one plain line)</span><textarea value={d.why} onChange={(e) => set("why", e.target.value)} maxLength={400} rows={2} /></label>
      <label className="fld"><span>Keep in mind (optional)</span><input value={d.caveat} onChange={(e) => set("caveat", e.target.value)} maxLength={400} /></label>
      <Sources value={d.sources} onChange={(s) => set("sources", s)} label={d.kind === "sector" ? "Sources of this rule (optional; the driver card's sources apply otherwise)" : "Sources (at least one, dated)"} />
      <label className="fld"><span>Reason for the change (kept with the version)</span><input value={d.reason} onChange={(e) => set("reason", e.target.value)} maxLength={300} /></label>
      <div className="wdl-ed-check" aria-live="polite">
        {check.data?.line ? <p><span className="muted">Readers will see: </span><b>{check.data.line}</b></p> : <p className="muted">The sentence appears once the driver, target and “tends to” are set.</p>}
        {probs.length > 0 ? <ul className="wdl-ed-probs" aria-label="Problems">{probs.map((p) => <li key={p}>{p}</li>)}</ul>
          : check.data && <p className="wdl-ed-ok">No problems: it can be published.</p>}
      </div>
      {save.error && <div className="formerr" role="alert">{msg(save.error)}</div>}
      <div className="wdl-ed-acts">
        <button className="btn primary" disabled={save.isPending}>{save.isPending ? "Saving…" : d.status === "active" ? "Save and publish" : "Save"}</button>
        <button type="button" className="btn" onClick={onClose}>Cancel</button>
      </div>
    </form>
  );
}

function History({ kind, refId }: { kind: "sector" | "company" | "driver"; refId: string }) {
  const h = useQuery({ queryKey: [...KEY, "versions", kind, refId], queryFn: () => apiGet<{ versions: Version[] }>(`/api/world/admin/versions?${new URLSearchParams({ kind, ref: refId })}`), retry: false });
  if (h.isError) return <div className="formerr">{msg(h.error)}</div>;
  if (!h.data) return <div className="skeleton" style={{ height: 40 }} />;
  return (
    <ol className="wdl-ed-hist" aria-label="Versions">{h.data.versions.map((x, i) => (
      <li key={i}><b>v{x.version}</b> {x.action} · {x.actor} · {day(x.at)}{x.reason ? ` · “${x.reason}”` : ""}</li>))}</ol>
  );
}

function RuleRow({ r, v, onEdit }: { r: AdminRule | AdminCompany; v: AdminView; onEdit: () => void }) {
  const [hist, setHist] = useState(false);
  const isCo = "symbol" in r;
  const ch = v.channels.find((c) => c.code === r.channel);
  return (
    <li className={`wdl-ed-rule wdl-ed-${r.status}`}>
      <div className="wdl-ed-rtop">
        <span className={`wdl-eff wdl-eff-${r.effect}`}><i aria-hidden="true">{EFFECT_MARK[r.effect]}</i>{v.labels.effect[r.effect]}</span>
        <b>{isCo ? `${r.name ?? r.symbol} (${r.symbol})` : r.name ?? r.code}</b>
        <span className="muted">{isCo ? v.labels.basis[(r as AdminCompany).basis] : v.labels.level[(r as AdminRule).level]} · {ch?.name ?? r.channel}</span>
        <span className="wdl-ed-tag">{STATUS_WORD[r.status]}</span>
        {r.edited && <span className="wdl-ed-tag">edited v{r.version}</span>}
      </div>
      <p>{r.line ?? <span className="muted">No sentence yet.</span>}</p>
      {r.problems.length > 0 && <ul className="wdl-ed-probs" aria-label={`Problems of #${r.id}`}>{r.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      <div className="wdl-ed-acts">
        <button className="btn" onClick={onEdit} aria-label={`Edit ${isCo ? r.symbol : r.name ?? r.code} (${ch?.name ?? r.channel})`}>Edit</button>
        <button className="btn" aria-expanded={hist} onClick={() => setHist(!hist)}>{hist ? "Hide history" : "History"}</button>
        <span className="muted wdl-ed-by">{r.origin === "seed" && !r.edited ? "From the reviewed seed" : `By ${r.updatedBy ?? "the team"}`} · {day(r.updatedAt)}</span>
      </div>
      {hist && <History kind={isCo ? "company" : "sector"} refId={String(r.id)} />}
    </li>
  );
}

function CardEditor({ c, v }: { c: AdminCard; v: AdminView }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false), [hist, setHist] = useState(false);
  const [move, setMove] = useState(c.move ?? ""), [note, setNote] = useState(c.note), [series, setSeries] = useState(c.series ?? "");
  const [sources, setSources] = useState<Source[]>(c.sources), [reason, setReason] = useState("");
  useEffect(() => { setMove(c.move ?? ""); setNote(c.note); setSeries(c.series ?? ""); setSources(c.sources); setOpen(false); setHist(false); }, [c]);
  const done = () => qc.invalidateQueries({ queryKey: KEY });
  const save = useMutation({ mutationFn: () => apiSend("PUT", `/api/world/admin/drivers/${encodeURIComponent(c.code)}/card`, { move, note, series: series || null, sources, reason }),
    onSuccess: () => { done(); setOpen(false); } });
  const reviewed = useMutation({ mutationFn: () => apiSend("POST", `/api/world/admin/drivers/${encodeURIComponent(c.code)}/reviewed`, { note: "" }), onSuccess: done });
  const age = reviewAge(c.reviewedAt);
  const late = age == null || age > v.reviewDays;
  return (
    <section className="card acct-c wdl-ed-card" aria-labelledby="wdl-ed-card-h">
      <h2 id="wdl-ed-card-h">{c.name} <span className="muted wdl-ed-fam">{c.familyLabel}</span></h2>
      <p className="muted">{c.what}</p>
      <p><span className="muted">The move the rules read from: </span><b>{c.move ? `When ${c.move} …` : "none yet"}</b></p>
      {c.note && <p className="muted">{c.note}</p>}
      <p className="muted">{c.rules.active} published, {c.rules.draft} drafts, {c.rules.retired} retired · {c.sources.length} sources · reading: {v.series.find((s) => s.key === c.series)?.label ?? "none"}</p>
      <p className={late ? "wdl-ed-late" : "muted"}>Last reviewed {day(c.reviewedAt)}{c.reviewedAt && c.reviewedBy ? ` by ${c.reviewedBy}` : ""}{late ? ` · due (every ${v.reviewDays} days)` : ""}</p>
      {c.problems.length > 0 && <ul className="wdl-ed-probs" aria-label="Problems of the card">{c.problems.map((p) => <li key={p}>{p}</li>)}</ul>}
      <div className="wdl-ed-acts">
        <button className="btn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Close" : "Edit the card"}</button>
        <button className="btn" disabled={reviewed.isPending} onClick={() => reviewed.mutate()}>Mark reviewed today</button>
        <button className="btn" aria-expanded={hist} onClick={() => setHist(!hist)}>{hist ? "Hide history" : "History"}</button>
      </div>
      {reviewed.error && <div className="formerr" role="alert">{msg(reviewed.error)}</div>}
      {hist && <History kind="driver" refId={c.code} />}
      {open && (
        <form className="wdl-ed-form" aria-label="Edit the driver card" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <label className="fld"><span>When … (the move, e.g. “crude oil prices rise”)</span><input value={move} onChange={(e) => setMove(e.target.value)} maxLength={200} /></label>
          <label className="fld"><span>Note</span><textarea value={note} onChange={(e) => setNote(e.target.value)} maxLength={400} rows={2} /></label>
          <label className="fld"><span>Market reading on the page</span><select value={series} onChange={(e) => setSeries(e.target.value)}>
            <option value="">None</option>{v.series.map((s) => <option key={s.key} value={s.key}>{s.label}</option>)}</select></label>
          <Sources value={sources} onChange={setSources} label="Sources (at least two, dated)" />
          <label className="fld"><span>Reason for the change</span><input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} /></label>
          {save.error && <><div className="formerr" role="alert">{msg(save.error)}</div>
            {probsOf(save.error).length > 0 && <ul className="wdl-ed-probs">{probsOf(save.error).map((p) => <li key={p}>{p}</li>)}</ul>}</>}
          <div className="wdl-ed-acts"><button className="btn primary" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save the card"}</button></div>
        </form>)}
    </section>
  );
}

export function DriverRulesAdmin() {
  const v = useQuery({ queryKey: KEY, queryFn: () => apiGet<AdminView>("/api/world/admin/rules"), retry: false });
  const [driver, setDriver] = useState(""), [show, setShow] = useState<Status | "all">("all");
  const [form, setForm] = useState<Draft | null>(null);
  const data = v.data;
  const code = driver || data?.drivers[0]?.code || "";
  const card = data?.drivers.find((c) => c.code === code);
  const rules = (data?.rules ?? []).filter((r) => r.driver === code && (show === "all" || r.status === show));
  const cos = (data?.companies ?? []).filter((r) => r.driver === code && (show === "all" || r.status === show));
  const total = data ? { rules: data.rules.filter((r) => r.status === "active").length, cos: data.companies.filter((r) => r.status === "active").length,
    probs: data.rules.filter((r) => r.status === "active" && r.problems.length).length + data.companies.filter((r) => r.status === "active" && r.problems.length).length,
    due: data.drivers.filter((c) => { const a = reviewAge(c.reviewedAt); return a == null || a > data.reviewDays; }).length } : null;
  return (
    <div className="wdl-ed">
      <section className="card acct-c">
        <h2>Driver rules</h2>
        <p className="muted">How each world driver reaches Indian sectors and companies: the channel, the NSE sector, industry or basic industry, the direction it tends to
          push it and why. Members read them on the <Link to="/world/drivers">Driver library</Link> once the Global Desk is on. Each line describes a tendency, never advice;
          a line with a problem can be saved as a draft but not published. Every change keeps a version and goes in the audit log.</p>
        {total && <p>{n(total.rules, "published rule")} and {n(total.cos, "company note")} across {n(data!.drivers.length, "driver")} · {total.probs} published with a problem · {n(total.due, "card")} due a review.</p>}
      </section>
      {v.isError && <div className="formerr">{msg(v.error)}</div>}
      {!data && !v.isError && <div className="skeleton" style={{ height: 160 }} />}
      {data && card && <>
        <div className="wdl-ed-bar">
          <label className="fld"><span>Driver</span><select value={code} onChange={(e) => { setDriver(e.target.value); setForm(null); }}>
            {data.drivers.map((c) => <option key={c.code} value={c.code}>{c.name} ({c.rules.active})</option>)}</select></label>
          <div className="seg" role="group" aria-label="Show">
            {(["all", "active", "draft", "retired"] as const).map((k) => (
              <button key={k} aria-pressed={show === k} onClick={() => setShow(k)}>{k === "all" ? "All" : STATUS_WORD[k]}</button>))}
          </div>
        </div>
        <CardEditor c={card} v={data} />
        <section className="card acct-c" aria-labelledby="wdl-ed-rules-h">
          <div className="wdl-ed-head">
            <h2 id="wdl-ed-rules-h">Sector rules ({rules.length})</h2>
            <button className="btn" onClick={() => setForm(blank("sector", code, data.channels[0]?.code ?? ""))}>Add a rule</button>
          </div>
          {form?.kind === "sector" && form.id == null && <RuleForm v={data} start={form} onClose={() => setForm(null)} />}
          {rules.length === 0 ? <p className="muted">No rules {show === "all" ? "yet" : "with this status"}.</p> : (
            <ul className="wdl-ed-list">{rules.map((r) => form?.kind === "sector" && form.id === r.id
              ? <li key={r.id}><RuleForm v={data} start={form} onClose={() => setForm(null)} /></li>
              : <RuleRow key={r.id} r={r} v={data} onEdit={() => setForm(fromRule(r))} />)}</ul>)}
        </section>
        <section className="card acct-c" aria-labelledby="wdl-ed-cos-h">
          <div className="wdl-ed-head">
            <h2 id="wdl-ed-cos-h">Company notes ({cos.length})</h2>
            <button className="btn" onClick={() => setForm(blank("company", code, data.channels[0]?.code ?? ""))}>Add a company note</button>
          </div>
          <p className="muted">Only where FinLit has the data (an importer or exporter, a plant overseas, a business tied to the driver), each with its own dated source.</p>
          {form?.kind === "company" && form.id == null && <RuleForm v={data} start={form} onClose={() => setForm(null)} />}
          {cos.length === 0 ? <p className="muted">No company notes {show === "all" ? "for this driver" : "with this status"}.</p> : (
            <ul className="wdl-ed-list">{cos.map((r) => form?.kind === "company" && form.id === r.id
              ? <li key={r.id}><RuleForm v={data} start={form} onClose={() => setForm(null)} /></li>
              : <RuleRow key={r.id} r={r} v={data} onEdit={() => setForm(fromCompany(r))} />)}</ul>)}
        </section>
      </>}
    </div>
  );
}
