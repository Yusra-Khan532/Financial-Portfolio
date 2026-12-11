// Console > World health (Global Desk Part 12, task #637, docs/WORLD.md D77 to D80). Administrators only. One page for the desk's quality:
//   * each world lane's freshness (the same states as /api/jobs/status, with the full detail) and the offloaded tasks' last results;
//   * the gold set: its version, the last scores with the floors, the runs, the stories the last run got wrong, "Score now";
//   * the labelling view: a second label for each story, written blind (the first label shows only once this person's own is saved), and the
//     agreement between the two as figures;
//   * the corrections log: add an entry (what was wrong, what changed, when, the story or item) or withdraw one added in error;
//   * the AI router's counts for today: calls, fallbacks and calls left per provider, and the calls that ended on the facts-only result. Counts
//     only: key names and model ids stay in Console > AI quotas.
// Backend: finlit/world/quality_api.py (role, sign-in code, Origin and CSRF checked; every change audited). Styles: styles/world-quality.css (wq-).
import { useMemo, useState, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { fmtDateTime } from "../../lib/format";
import {
  PARTS, PART_NAME, labellerLine, labellerName, laneState, share, type Agreement, type Correction, type GoldSummary, type LaneState, type LiveRun, type Part,
} from "../../lib/worldQuality";
import "../../styles/world.css";
import "../../styles/world-quality.css";

type Offload = { name: string; title: string; runner: string; state: string; reason: string; lastSuccessAt: string | null; ageHours: number | null;
  slaHours: number; late: boolean; lastStatus: string | null; lastScope: string | null; rows: number | null };
type AiRow = { id: string; label: string; kind: string; state: string; stateWord: string; used: number | null; ok: number | null; fallbacks: number | null;
  quota: number | null; errors: number | null; invalid: number | null; cap: number | null; left: number | null; day: string | null; nextReset: string | null; counters: boolean };
export type Health = {
  asOf: string; freshness: { checkedAt: string | null; lanes: LaneState[] };
  gold: GoldSummary & { runs: LiveRun[]; misses: LiveRun["misses"]; agreement: Record<Part, Agreement>; secondLabels: { rows: number; people: string[]; stories: number } };
  corrections: Correction[]; kinds: { code: string; name: string }[];
  ai: { asOf: string; istDay: string; providers: AiRow[]; factsOnly: Record<string, number> | null; factsOnlyTotal: number | null; calls: number; fallbacks: number };
  offload: Offload[];
  flags?: ReleaseFlag[];
  retention?: { rules: RetentionRule[]; last: RetentionRun | null };
};
/** Part 16 (task #645): one release switch of the desk, with what it releases in plain words. */
export type ReleaseFlag = { name: string; label: string; releases: string; enabled: boolean; known: boolean; updatedAt: string | null };
export type RetentionRule = { table: string; days: number; kind: string; keeps: string };
export type RetentionRun = { status: string; at: string; deleted: Record<string, number>; skipped: Record<string, string>; problems: string[]; seconds?: number };
type Story = { id: string; title: string; indiaOutlet: boolean; source: string; mine: Partial<Record<Part, string[]>>; first: Partial<Record<Part, string[]>>;
  firstBy: Partial<Record<Part, string>>; others: number };
type Board = { version: string; taxonomyVersion: string; stories: Story[]; drivers: { code: string; name: string }[]; done: number; agreement: Record<Part, Agreement> };

const KEY = ["admin", "world-health"];
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const n = (v: number | null | undefined) => (v == null ? "—" : v.toLocaleString("en-IN"));

/** "2026-12-09T09:30" typed in IST -> an ISO time; "" stays empty. Pure: tested. */
export function istInput(v: string): string | null {
  return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(v) ? `${v}:00+05:30` : null;
}

/** One agreement line: "exact 92.0% · overlap 95.1% · kappa 0.81 · N = 25". Pure: tested. */
export function agreementLine(a: Agreement | undefined): string {
  if (!a || !a.n) return "no second labels yet";
  return [`exact ${share(a.exact)}`, a.overlap != null ? `overlap ${share(a.overlap)}` : "", a.kappa != null ? `kappa ${a.kappa.toFixed(2)}` : "", `N = ${a.n}`]
    .filter(Boolean).join(" · ");
}

function Box({ id, title, children, aside }: { id: string; title: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <section className="card acct-c wd-box wq-sec" aria-labelledby={id}>
      <div className="wq-adm-head"><h3 id={id}>{title}</h3>{aside}</div>
      {children}
    </section>
  );
}

function Lanes({ h }: { h: Health }) {
  return (
    <Box id="wq-a-lanes" title="Lanes" aside={<span className="wq-asof">{h.freshness.checkedAt ? `Checked ${fmtDateTime(h.freshness.checkedAt)}` : "Not checked yet"}</span>}>
      <table className="wq-t wq-t-lanes">
        <thead><tr><th scope="col">Lane</th><th scope="col">Promise</th><th scope="col">Late / behind after</th><th scope="col">Job</th><th scope="col">State</th><th scope="col">Last good read</th></tr></thead>
        <tbody>
          {h.freshness.lanes.map((l) => {
            const st = laneState(l.status);
            return (
              <tr key={l.key}>
                <th scope="row" data-l="Lane" className="wq-c-name">{l.lane} <code>{l.key}</code>{l.detail && <span className="wq-detail">{l.detail}</span>}</th>
                <td data-l="Promise">{l.promise}</td>
                <td data-l="Late / behind after">{l.freshH} h / {l.staleH} h</td>
                <td data-l="Job">{l.jobs.join(", ")}</td>
                <td data-l="State"><span className={`wd-pill wd-pill-s ${st.tone}`}><i aria-hidden="true" />{st.word}</span></td>
                <td data-l="Last good read">{l.actual || "—"}</td>
              </tr>);
          })}
        </tbody>
      </table>
      <h4 className="wq-h3">Offloaded tasks: last results</h4>
      <table className="wq-t">
        <thead><tr><th scope="col">Task</th><th scope="col">Runner</th><th scope="col">State</th><th scope="col">Last results</th><th scope="col">Rows</th></tr></thead>
        <tbody>
          {h.offload.map((o) => (
            <tr key={o.name}>
              <th scope="row" data-l="Task" className="wq-c-name">{o.title}<span className="wq-detail">{o.reason}</span></th>
              <td data-l="Runner">{o.runner}</td>
              <td data-l="State"><span className={`wd-pill wd-pill-s ${o.state === "failed" ? "wd-t-bad" : o.late || o.state === "degraded" ? "wd-t-warn" : "wd-t-ok"}`}><i aria-hidden="true" />{o.state}{o.late ? ", late" : ""}</span></td>
              <td data-l="Last results">{o.lastSuccessAt ? fmtDateTime(o.lastSuccessAt) : "none yet"}{o.lastScope ? ` (${o.lastScope})` : ""}</td>
              <td data-l="Rows" className="wq-num">{n(o.rows)}</td>
            </tr>))}
        </tbody>
      </table>
    </Box>
  );
}

function GoldPanel({ h }: { h: Health }) {
  const qc = useQueryClient();
  const g = h.gold;
  const last = g.runs[0];
  const run = useMutation({ mutationFn: () => apiSend<Health>("POST", "/api/world/admin/gold/check"), onSuccess: (d) => qc.setQueryData(KEY, d) });
  return (
    <Box id="wq-a-gold" title={`Gold set ${g.version}`} aside={<button className="btn sm" disabled={run.isPending} onClick={() => run.mutate()}>{run.isPending ? "Scoring…" : "Score now"}</button>}>
      <p className="wq-asof">{g.stories} stories · {g.drivers} drivers (taxonomy {g.taxonomyVersion}) · rules now {g.rulesVersion} · nightly job world-gold at 21:40 IST</p>
      {run.isError && <p className="wq-msg wq-msg-bad" role="alert">{msg(run.error)}</p>}
      <div className="wq-scores">
        {PARTS.map((p) => {
          const sc = last ? last.metrics[p] : g.measured[p];
          const fl = g.floors[p];
          return (
            <article key={p} className="wq-score">
              <h3>{PART_NAME[p]}</h3>
              <dl>
                <div><dt>Precision</dt><dd className={sc.precision < fl.precision ? "wq-below" : undefined}>{share(sc.precision)}</dd></div>
                <div><dt>Recall</dt><dd className={sc.recall < fl.recall ? "wq-below" : undefined}>{share(sc.recall)}</dd></div>
              </dl>
              <p>tp {sc.tp} · fp {sc.fp} · fn {sc.fn} · floors {share(fl.precision)} / {share(fl.recall)}</p>
              <p className="wq-floor">Second labels: {agreementLine(g.agreement[p])}</p>
            </article>);
        })}
      </div>
      <p className="wq-asof">{last ? `Last run ${fmtDateTime(last.runAt)} by ${last.startedBy}, rules ${last.rulesVersion}, ${n(last.dictionary)} names in the dictionary${last.below.length ? `; under the floor: ${last.below.join(", ")}` : "; every floor held"}`
        : `No run on the server yet: the figures above were measured in CI on ${g.measured.on} (rules ${g.measured.rules}).`}</p>
      <p className="wq-asof">First labels by {labellerLine(g.labellers.drivers)} (drivers), {labellerLine(g.labellers.entities)} (names), {labellerLine(g.labellers.india)} (India).
        Second labels: {g.secondLabels.rows} on {g.secondLabels.stories} stories{g.secondLabels.people.length ? ` by ${g.secondLabels.people.join(", ")}` : ""}.</p>
      {g.runs.length > 1 && (
        <table className="wq-t">
          <thead><tr><th scope="col">Run</th><th scope="col">Drivers P / R</th><th scope="col">Names P / R</th><th scope="col">India P / R</th><th scope="col">Under a floor</th></tr></thead>
          <tbody>
            {g.runs.map((r) => (
              <tr key={r.id}>
                <th scope="row" data-l="Run" className="wq-c-name">{fmtDateTime(r.runAt)}<span className="wq-detail">{r.startedBy} · rules {r.rulesVersion}</span></th>
                {PARTS.map((p) => <td key={p} data-l={PART_NAME[p]} className="wq-num">{share(r.metrics[p].precision)} / {share(r.metrics[p].recall)}</td>)}
                <td data-l="Under a floor">{r.below.length ? r.below.join(", ") : "none"}</td>
              </tr>))}
          </tbody>
        </table>)}
      {!!g.misses?.length && (
        <details>
          <summary>{g.misses.length >= 60 ? "The first 60 stories the last run got wrong (the run keeps 60)" : `The ${g.misses.length} stories the last run got wrong`}</summary>
          <ul className="wq-misses">
            {g.misses.map((m) => (
              <li key={m.id}><b>{m.id}</b> {m.title}
                {m.drivers && <> · drivers expected <code>{m.drivers.expected.join(" ") || "none"}</code>, got <code>{m.drivers.got.join(" ") || "none"}</code></>}
                {m.entities && <> · names expected <code>{m.entities.expected.join(" ") || "none"}</code>, got <code>{m.entities.got.join(" ") || "none"}</code></>}
                {m.india && <> · India expected {m.india.expected ? "yes" : "no"}, got {m.india.got ? "yes" : "no"}</>}
              </li>))}
          </ul>
        </details>)}
    </Box>
  );
}

function Labeller() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "world-gold"], queryFn: () => apiGet<Board>("/api/world/admin/gold"), retry: false });
  const [i, setI] = useState(0);
  const [draft, setDraft] = useState<Partial<Record<Part, string[]>>>({});
  const [ents, setEnts] = useState<string | null>(null);
  const b = q.data;
  const s = b?.stories[Math.min(i, (b?.stories.length || 1) - 1)];
  const go = (k: number) => { setI(k); setDraft({}); setEnts(null); };
  const nextOpen = useMemo(() => (b ? b.stories.findIndex((x, k) => k > i && Object.keys(x.mine).length < PARTS.length) : -1), [b, i]);
  const save = useMutation({
    mutationFn: (p: Part) => apiSend<{ story: Story; done: number; agreement: Record<Part, Agreement> }>("POST", `/api/world/admin/gold/${s!.id}/label`,
      { field: p, value: p === "entities" ? (ents ?? (s!.mine.entities || []).join(" ")).split(/[\s,]+/).filter(Boolean) : (draft[p] ?? s!.mine[p] ?? []) }),
    onSuccess: (r) => {
      qc.setQueryData<Board>(["admin", "world-gold"], (old) => old && { ...old, done: r.done, agreement: r.agreement, stories: old.stories.map((x) => (x.id === r.story.id ? r.story : x)) });
      qc.invalidateQueries({ queryKey: KEY });
    },
  });
  if (q.isLoading) return <div className="skeleton" style={{ height: 180 }} />;
  if (q.isError || !b || !s) return <p className="formerr" role="alert">{msg(q.error)}</p>;
  const cur = (p: Part) => draft[p] ?? s.mine[p] ?? [];
  const toggle = (code: string) => {
    const now = cur("drivers");
    setDraft({ ...draft, drivers: now.includes(code) ? now.filter((c) => c !== code) : [...now, code] });
  };
  const first = (p: Part) => (s.first[p] ? <p className="wq-first">First label ({labellerName(s.firstBy[p])}): <code>{s.first[p]!.join(" ") || "none"}</code></p> : null);
  return (
    <Box id="wq-a-label" title="Label the gold set" aside={<span className="wq-asof">{b.done} of {b.stories.length} stories fully labelled by you</span>}>
      <p className="wq-asof">Label each part by the rules at the top of finlit/world/gold_set.txt. The first label is shown only after you save your own, so the two stay independent.</p>
      <div className="wq-nav">
        <button className="btn sm" disabled={i === 0} onClick={() => go(i - 1)}>Previous</button>
        <span>{s.id} ({i + 1} of {b.stories.length})</span>
        <button className="btn sm" disabled={i >= b.stories.length - 1} onClick={() => go(i + 1)}>Next</button>
        <button className="btn sm" disabled={nextOpen < 0} onClick={() => go(nextOpen)}>Next not labelled</button>
      </div>
      <div className="wq-label">
        <p className="wq-label-t">{s.title}</p>
        <p className="wq-label-meta">{s.indiaOutlet ? "Indian outlet" : "Outlet outside India"}{s.source ? ` · publisher ${s.source}` : ""}{s.others ? ` · ${s.others} labels by others` : ""}</p>
        <fieldset className="wq-label"><legend>Drivers</legend>
          <div className="wq-chips">{b.drivers.map((d) => <button key={d.code} type="button" className="wq-chip" aria-pressed={cur("drivers").includes(d.code)} title={d.code} onClick={() => toggle(d.code)}>{d.name}</button>)}</div>
          <div className="wq-nav"><button className="btn sm primary" disabled={save.isPending} onClick={() => save.mutate("drivers")}>{s.mine.drivers ? "Save again" : "Save drivers"}</button>
            <span className="wq-asof">{cur("drivers").length ? cur("drivers").join(" ") : "none chosen: saves as no driver"}</span></div>
          {first("drivers")}
        </fieldset>
        <fieldset className="wq-label"><legend>Names (entity ids)</legend>
          <label className="fld"><span>Ids from Console &gt; World names, space separated (cty:US, cb:rbi, ...)</span>
            <input value={ents ?? (s.mine.entities || []).join(" ")} onChange={(e) => setEnts(e.target.value)} maxLength={400} /></label>
          <div className="wq-nav"><button className="btn sm primary" disabled={save.isPending} onClick={() => save.mutate("entities")}>{s.mine.entities ? "Save again" : "Save names"}</button></div>
          {first("entities")}
        </fieldset>
        <fieldset className="wq-label"><legend>About India</legend>
          <div className="wq-chips">{["yes", "no"].map((v) => <button key={v} type="button" className="wq-chip" aria-pressed={cur("india")[0] === v} onClick={() => setDraft({ ...draft, india: [v] })}>{v === "yes" ? "Yes" : "No"}</button>)}</div>
          <div className="wq-nav"><button className="btn sm primary" disabled={save.isPending || !cur("india").length} onClick={() => save.mutate("india")}>{s.mine.india ? "Save again" : "Save India"}</button></div>
          {first("india")}
        </fieldset>
        {save.isError && <p className="wq-msg wq-msg-bad" role="alert">{msg(save.error)}</p>}
      </div>
      <p className="wq-asof">Agreement with the first label so far: {PARTS.map((p) => `${PART_NAME[p]}: ${agreementLine(b.agreement[p])}`).join("; ")}</p>
    </Box>
  );
}

const EMPTY = { whatWrong: "", whatChanged: "", concernsKind: "story", concernsRef: "", concernsUrl: "", wrongSince: "", byName: "" };

function CorrectionsPanel({ h }: { h: Health }) {
  const qc = useQueryClient();
  const [d, setD] = useState(EMPTY);
  const [why, setWhy] = useState<Record<number, string>>({});
  const add = useMutation({
    mutationFn: () => apiSend<Health>("POST", "/api/world/admin/corrections", { ...d, wrongSince: istInput(d.wrongSince) }),
    onSuccess: (r) => { qc.setQueryData(KEY, r); setD(EMPTY); },
  });
  const pull = useMutation({
    mutationFn: (id: number) => apiSend<Health>("POST", `/api/world/admin/corrections/${id}/withdraw`, { reason: why[id] || "" }),
    onSuccess: (r) => qc.setQueryData(KEY, r),
  });
  const on = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) => setD({ ...d, [k]: e.target.value });
  return (
    <Box id="wq-a-cor" title="Corrections log" aside={<a className="wq-asof" href="/world/methodology#corrections">Public on /world/methodology</a>}>
      <p className="wq-asof">An entry is never edited or deleted: a mistake in an entry is put right by a new one; an entry added in error is withdrawn (it leaves the public page and stays here). The words are checked: they describe, never advise.</p>
      <div className="wq-adm-grid">
        <label className="fld wq-adm-wide"><span>What was wrong</span><textarea value={d.whatWrong} onChange={on("whatWrong")} maxLength={600} /></label>
        <label className="fld wq-adm-wide"><span>What changed</span><textarea value={d.whatChanged} onChange={on("whatChanged")} maxLength={600} /></label>
        <label className="fld"><span>It concerns</span><select value={d.concernsKind} onChange={on("concernsKind")}>{h.kinds.map((k) => <option key={k.code} value={k.code}>{k.name}</option>)}</select></label>
        <label className="fld"><span>Which one (a story number, a driver, a source)</span><input value={d.concernsRef} onChange={on("concernsRef")} maxLength={120} /></label>
        <label className="fld"><span>Link (a FinLit path such as /world/sources, or https://)</span><input value={d.concernsUrl} onChange={on("concernsUrl")} maxLength={400} /></label>
        <label className="fld"><span>Wrong from (IST, if known)</span><input type="datetime-local" value={d.wrongSince} onChange={on("wrongSince")} /></label>
        <label className="fld"><span>By (shown on the public page; your name if blank)</span><input value={d.byName} onChange={on("byName")} maxLength={80} /></label>
      </div>
      <div className="wq-nav">
        <button className="btn primary" disabled={add.isPending || d.whatWrong.trim().length < 8 || d.whatChanged.trim().length < 8} onClick={() => add.mutate()}>{add.isPending ? "Adding…" : "Add to the log"}</button>
        {add.isError && <p className="wq-msg wq-msg-bad" role="alert">{msg(add.error)}</p>}
        {add.isSuccess && <p className="wq-msg" role="status">Added. The public page shows it within a minute.</p>}
      </div>
      {h.corrections.length ? (
        <ol className="wq-cors">
          {h.corrections.map((c) => (
            <li key={c.id} className={`wq-cor${c.withdrawnAt ? " wq-cor-off" : ""}`}>
              <p className="wq-cor-h"><b>#{c.id} · {fmtDateTime(c.createdAt)}</b><span className="wq-kind">{c.concernsName}</span>{c.concernsRef && <span>{c.concernsRef}</span>}{c.concernsUrl && <code>{c.concernsUrl}</code>}</p>
              <dl className="wq-cor-b"><div><dt>What was wrong</dt><dd>{c.whatWrong}</dd></div><div><dt>What changed</dt><dd>{c.whatChanged}</dd></div></dl>
              <p className="wq-label-meta">{c.wrongSince ? `Wrong from ${fmtDateTime(c.wrongSince)} · ` : ""}by {c.byName}{c.withdrawnAt ? ` · withdrawn ${fmtDateTime(c.withdrawnAt)}: ${c.withdrawnReason}` : ""}</p>
              {!c.withdrawnAt && (
                <div className="wq-nav">
                  <label className="fld"><span>Reason to withdraw</span><input value={why[c.id] || ""} onChange={(e) => setWhy({ ...why, [c.id]: e.target.value })} maxLength={300} /></label>
                  <button className="btn sm" disabled={pull.isPending || (why[c.id] || "").trim().length < 4} onClick={() => pull.mutate(c.id)}>Withdraw</button>
                </div>)}
            </li>))}
        </ol>) : <p className="wq-empty">No entries yet.</p>}
      {pull.isError && <p className="wq-msg wq-msg-bad" role="alert">{msg(pull.error)}</p>}
    </Box>
  );
}

/** Part 16 (task #645, D106-D108): the desk's release switches, each with what it releases, and how long its records are kept. */
function Releases({ h }: { h: Health }) {
  const qc = useQueryClient();
  const [err, setErr] = useState("");
  const set = useMutation({
    mutationFn: (v: { name: string; enabled: boolean }) => apiSend("PUT", `/api/admin/features/${v.name}`, { enabled: v.enabled }),
    onSuccess: () => { setErr(""); qc.invalidateQueries({ queryKey: KEY }); qc.invalidateQueries({ queryKey: ["admin-features"] }); qc.invalidateQueries({ queryKey: ["world"] }); },
    onError: (e) => setErr(msg(e)),
  });
  const flags = h.flags ?? [];
  const r = h.retention;
  return (
    <Box id="wq-a-rel" title="Release switches">
      <p className="wq-asof">Each switch is off until you turn it on. While it is off, what it releases is left out for members and visitors; administrators
        still see it, so it can be checked on the live site first. The same switches are in Data health &gt; Feature switches.</p>
      <ul className="wq-rel" aria-label="Global Desk release switches">
        {flags.map((f) => (
          <li key={f.name} className="wq-rel-row" data-flag={f.name}>
            <div className="wq-rel-text">
              <div className="wq-rel-name"><b>{f.label}</b> <code>{f.name}</code></div>
              <p>{f.releases}</p>
              <div className="wq-rel-state">
                <span className={`wd-pill wd-pill-s ${f.enabled ? "wd-t-ok" : "wd-t-warn"}`}><i aria-hidden="true" />{f.enabled ? "On for everyone" : "Off: administrators only"}</span>
                {f.updatedAt && <span className="wq-asof">Last set {fmtDateTime(f.updatedAt)}</span>}
              </div>
            </div>
            <button type="button" className={"btn" + (f.enabled ? "" : " primary")} disabled={set.isPending || !f.known}
              aria-label={`${f.enabled ? "Switch off" : "Switch on"}: ${f.label}`} onClick={() => set.mutate({ name: f.name, enabled: !f.enabled })}>
              {f.enabled ? "Switch off" : "Switch on for everyone"}</button>
          </li>))}
      </ul>
      {err && <p className="formerr" role="alert">{err}</p>}
      {r && (
        <>
          <h4 className="wq-h3">How long the desk keeps its records</h4>
          <table className="wq-t">
            <thead><tr><th scope="col">Table</th><th scope="col">Kept for</th><th scope="col">Never deleted</th><th scope="col">Last night</th></tr></thead>
            <tbody>
              {r.rules.map((x) => (
                <tr key={x.table}>
                  <th scope="row" data-l="Table" className="wq-c-name">{x.table}<span className="wq-detail">{x.kind}</span></th>
                  <td data-l="Kept for" className="wq-num">{x.days} days</td>
                  <td data-l="Never deleted">{x.keeps}</td>
                  <td data-l="Last night" className="wq-num">{!r.last ? "—" : r.last.skipped?.[x.table] ? "skipped" : `${n(r.last.deleted?.[x.table] ?? 0)} removed`}</td>
                </tr>))}
            </tbody>
          </table>
          <p className="wq-asof">{r.last
            ? `Last housekeeping ${fmtDateTime(r.last.at)} (the world-gold job, 21:40 IST): ${r.last.status}${r.last.problems?.length ? `; ${r.last.problems.join("; ")}` : ""}.`
            : "Housekeeping runs in the world-gold job every night at 21:40 IST; it has not run here yet."}</p>
        </>)}
    </Box>
  );
}

function AiUsage({ h }: { h: Health }) {
  const a = h.ai;
  const fo = a.factsOnly ? Object.entries(a.factsOnly).sort((x, y) => y[1] - x[1]) : [];
  return (
    <Box id="wq-a-ai" title="AI usage today" aside={<span className="wq-asof">As of {fmtDateTime(a.asOf)} · each provider's own day</span>}>
      <p className="wq-asof">{n(a.calls)} calls, {n(a.fallbacks)} moved on to the next provider, {a.factsOnlyTotal == null ? "—" : n(a.factsOnlyTotal)} ended on the facts-only result (IST day {a.istDay}).
        Counts only; key names and model ids are in Console &gt; AI quotas.</p>
      <table className="wq-t">
        <thead><tr><th scope="col">Provider</th><th scope="col">State</th><th scope="col">Calls</th><th scope="col">Fallbacks</th><th scope="col">Free calls left</th><th scope="col">Day resets</th></tr></thead>
        <tbody>
          {a.providers.map((p) => (
            <tr key={p.id}>
              <th scope="row" data-l="Provider" className="wq-c-name">{p.label}<span className="wq-detail">{p.kind}</span></th>
              <td data-l="State">{p.stateWord}</td>
              <td data-l="Calls" className="wq-num">{n(p.used)}{p.ok != null ? ` (${n(p.ok)} ok)` : ""}</td>
              <td data-l="Fallbacks" className="wq-num" title={p.counters ? `quota ${p.quota ?? 0}, errors ${p.errors ?? 0}, refused answers ${p.invalid ?? 0}` : undefined}>{n(p.fallbacks)}</td>
              <td data-l="Free calls left" className="wq-num">{p.cap ? `${n(p.left)} of ${n(p.cap)}` : "no daily cap"}</td>
              <td data-l="Day resets">{p.nextReset ? fmtDateTime(p.nextReset) : "—"}</td>
            </tr>))}
        </tbody>
      </table>
      <p className="wq-asof">Facts-only today by task: {fo.length ? fo.map(([t, v]) => `${t} ${v}`).join(" · ") : "none"}</p>
    </Box>
  );
}

export function WorldHealthAdmin() {
  const q = useQuery({ queryKey: KEY, queryFn: () => apiGet<Health>("/api/world/admin/health"), retry: false, refetchInterval: 120_000 });
  if (q.isLoading) return <div className="skeleton" style={{ height: 320 }} />;
  if (q.isError || !q.data) return <p className="formerr" role="alert">{msg(q.error)}</p>;
  const h = q.data;
  return (
    <div className="wq-adm">
      <p className="muted">The Global Desk's quality in one place, as of {fmtDateTime(h.asOf)}: each lane's freshness, the gold set and its labels, the corrections log, the AI router's counts and the offloaded tasks. The public view is <a href="/world/methodology">/world/methodology</a>.</p>
      <Lanes h={h} />
      <GoldPanel h={h} />
      <Labeller />
      <CorrectionsPanel h={h} />
      <AiUsage h={h} />
      <Releases h={h} />
    </div>
  );
}
