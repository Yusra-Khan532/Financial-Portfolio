// Console > Data source (Part 13, 30 Nov 2026): the switch from FinEdge to the FinLit Data Platform (finlit/data_source_api.py, administrators only).
// The main switch moves every dataset at once; each dataset also has its own switch. Every switch is logged and undone in one click. The compare
// view asks both sources for one company and shows them side by side (differences over 0.5% marked), with a CSV download. Styles: styles/data-source-admin.css (ds-).
// Task #899: a dataset's own switch to FinLit Data or Frozen asks first when the dataset is not ready (Cancel / Switch anyway); the server answers
// 409 without confirmNotReady. Shadow still serves FinEdge (the platform is only compared), so it never asks; nor does FinEdge, the way back.
import { useEffect, useId, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend, apiUrl, csrfToken } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import "../../styles/data-source-admin.css";

type Mode = "finedge" | "shadow" | "platform" | "frozen";
type Dataset = { dataset: string; label: string; mode: Mode; live: string; changedBy: string | null; changedAt: string | null };
type Ready = { dataset: string; label: string; cleanNights: number; needed: number; ready: boolean; lastNight: string | null; lastSlice?: string | null; matchRate: number | null;
  compared: number; failed: number; liveMatchRate: number | null };
type LogRow = { id: number; at: string; actor: string | null; dataset: string; from_mode: string; to_mode: string; via: string; undo_of: number | null };
type Diff = { night: string; source: string; req_key: string; symbol: string | null; field: string; finedge: string | null; platform: string | null; diff_pct: number | null };
export type DataSourceState = { datasets: Dataset[]; live: string; refused: { since?: string; status?: number } | null; platformKeySet: boolean; platformUrl: string;
  readyNights: number; readiness: Ready[]; log: LogRow[]; worstDiffs: Record<string, Diff[]>; replaces: { job: string; what: string }[];
  priority?: { night: string; periods: PriorityRow[] } | null;
  sources?: { night: string; datasets: Record<string, { source: string | null; status: number | null; path: string | null; note?: string }> } | null };
// For #899 (22 Dec 2026): copied periods (served blank) asked of the platform first each night: is the platform's figure the same copy, different, or absent?
type PriorityRow = { symbol: string; statement: string; part: string; period: string; copies: string | null; verdict: string; same: number | null; shared: number;
  ties: boolean | null; storedCopy: boolean };
// Part 13R: each row's category (same / differs / missing on our side / only on our side / lagging) and its reason, each part's newest period on
// both sides, the section grid and the parts where the platform lags (finlit/compare_classify.py). Optional: an answer without them still renders.
type Category = "same" | "differs" | "missing_ours" | "only_ours" | "lagging";
type CompareRow = { part: string; dataset: string; field: string; finedge: unknown; platform: unknown; diffPct: number | null; off: boolean; finedgeSource: string; platformSource: string;
  category?: Category; reasonCode?: string | null; reason?: string | null; explained?: boolean; section?: string; period?: string | null };
type SectionCounts = { fields: number; same: number; differs: number; differsUnexplained: number; missing_ours: number; missingExplained?: number; only_ours: number; lagging: number };
type Lag = { part: string; finedgeNewest: string | null; platformNewest: string | null; finedgeAgeDays: number | null; platformAgeDays: number | null; behindPeriods: number };
type Compare = { symbol: string; statement: string; fields: number; off: number; rows: CompareRow[];
  parts: { part: string; dataset: string; finedgeSource: string; platformSource: string; fields: number; off: number; fdpSource?: string | null }[];
  categories?: Record<Category, number>; sections?: Record<string, SectionCounts>; lagging?: Lag[]; asOf?: string };
type ReportStatus = { symbol: string; state: "none" | "queued" | "running" | "done" | "failed"; files?: string[]; run?: string; generatedAt?: string; error?: string | null;
  notes?: string[]; position?: number; platformKeySet?: boolean };

export const CATEGORY_LABEL: Record<Category, string> = { same: "Same", differs: "Differs", missing_ours: "Missing on our side", only_ours: "Only on our side", lagging: "Lagging" };
const CATEGORIES: Category[] = ["same", "differs", "missing_ours", "only_ours", "lagging"];
const SECTION_LABEL: Record<string, string> = { summary: "Summary", financials: "Financials", segments: "Segments", ratios: "Ratios", events: "Dividends & actions",
  ownership: "Shareholding", peers: "Peers" };

export const MODE_LABEL: Record<Mode, string> = { finedge: "FinEdge", shadow: "Shadow", platform: "FinLit Data", frozen: "Frozen" };
const MODES: Mode[] = ["finedge", "shadow", "platform", "frozen"];
const NEEDS_READY: Mode[] = ["platform", "frozen"];
type Ask = { dataset: string; label: string; mode: Mode; readiness: string };
const when = (s: string | null) => (s ? dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(s)) : "—");
const show = (v: unknown) => (v === null || v === undefined || v === "" ? "—" : String(v));
const errText = (e: unknown, fallback: string) => (e instanceof ApiError ? (e.body?.detail as string) || fallback : fallback);

export function DataSourceAdmin() {
  const qc = useQueryClient();
  const q = useQuery<DataSourceState, ApiError>({ queryKey: ["admin-data-source"], queryFn: () => apiGet("/api/admin/data-source"), retry: false, refetchInterval: 60_000 });
  const [includeNotReady, setIncludeNotReady] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const done = (r: DataSourceState & { changed?: string[]; skippedNotReady?: string[] }) => {
    qc.setQueryData(["admin-data-source"], r);
    const skipped = r.skippedNotReady?.length ? ` Not switched (not ready): ${r.skippedNotReady.length}.` : "";
    setMsg(`${r.changed?.length ?? 0} dataset${r.changed?.length === 1 ? "" : "s"} switched.${skipped}`);
  };
  const main = useMutation({ mutationFn: (target: "finedge" | "platform") => apiSend<DataSourceState>("POST", "/api/admin/data-source/main", { target, includeNotReady }), onSuccess: done,
    onError: (e) => setMsg(errText(e, "The switch did not go through."))});
  const [ask, setAsk] = useState<Ask | null>(null);
  const one = useMutation({ mutationFn: (v: { dataset: string; mode: Mode; confirmNotReady?: boolean }) => apiSend<DataSourceState>("POST", "/api/admin/data-source/mode", v), onSuccess: done,
    onError: (e) => setMsg(errText(e, "The switch did not go through."))});
  const undo = useMutation({ mutationFn: (id: number) => apiSend<DataSourceState>("POST", "/api/admin/data-source/undo", { id }), onSuccess: done,
    onError: (e) => setMsg(errText(e, "Nothing to undo."))});
  const ok = useMutation({ mutationFn: () => apiSend<DataSourceState>("POST", "/api/admin/data-source/finedge-ok"), onSuccess: (r) => { qc.setQueryData(["admin-data-source"], r); setMsg("FinEdge is used again where datasets are on FinEdge."); },
    onError: (e) => setMsg(errText(e, "That did not go through."))});

  if (q.isError) return <div className="formerr" role="alert">{(q.error.body?.detail as string) || "The data source settings could not be read."}</div>;
  const r = q.data;
  if (!r) return <div className="skeleton" style={{ height: 240 }} aria-label="Loading data source" />;
  const ready = Object.fromEntries(r.readiness.map((x) => [x.dataset, x]));
  const switchAll = (target: "finedge" | "platform") => {
    const name = target === "finedge" ? "FinEdge data" : "FinLit Data platform";
    const extra = target === "platform" && !includeNotReady ? " Datasets not ready yet stay where they are." : "";
    if (window.confirm(`Switch all datasets to ${name}?${extra}`)) main.mutate(target);
  };
  const switchOne = (d: Dataset, m: Mode) => {
    const rd = ready[d.dataset];
    if (NEEDS_READY.includes(m) && !rd?.ready) {
      setAsk({ dataset: d.dataset, label: d.label, mode: m, readiness: rd ? `${rd.cleanNights} of ${rd.needed} clean nights` : "no readiness figures yet" });
      return;
    }
    one.mutate({ dataset: d.dataset, mode: m });
  };
  return (
    <>
      <section className="card acct-c ds">
        <h2>Data source</h2>
        <p className="muted">Where FinLit's company data comes from. FinEdge access ends on 26 Dec 2026 at 23:59 IST (the owner, 21 Dec); by then every dataset must be on the FinLit Data platform or frozen (FinLit's stored copy, FinEdge never asked). The platform answers the same requests. A switch takes effect within a minute, without a deploy, for the site and its jobs. The Prism service (site-api) follows FINEDGE_ROUTE on the server and moves to the platform by itself if FinEdge refuses its key.</p>
        <div className="hstat">
          <div><b data-testid="ds-live">{r.live}</b><span>live now</span></div>
          <div><b>{r.platformKeySet ? "Set" : "Not set"}</b><span>platform key (DATA_PLATFORM_API_KEY)</span></div>
          <div><b>{r.readiness.filter((x) => x.ready).length} of {r.readiness.length}</b><span>datasets ready ({r.readyNights} clean shadow nights)</span></div>
        </div>
        {r.refused && (
          <div className="ds-alert" role="alert">
            FinEdge refused the key (HTTP {r.refused.status}, since {when(r.refused.since ?? null)}). Datasets on FinEdge now use the FinLit Data platform, then FinLit's stored copy. Visitors see no error page.
            <button type="button" onClick={() => ok.mutate()} disabled={ok.isPending}>FinEdge answers again</button>
          </div>
        )}
        <div className="ds-main" role="group" aria-label="Main switch">
          <button type="button" className="ds-big" aria-pressed={r.live === "FinEdge"} onClick={() => switchAll("finedge")} disabled={main.isPending}>FinEdge data</button>
          <button type="button" className="ds-big" aria-pressed={r.live === "FinLit Data platform"} onClick={() => switchAll("platform")} disabled={main.isPending}>FinLit Data platform</button>
          <label className="ds-tick"><input type="checkbox" checked={includeNotReady} onChange={(e) => setIncludeNotReady(e.target.checked)} /> include not-ready datasets</label>
        </div>
        {msg && <p className="ds-msg" role="status">{msg}</p>}
      </section>

      <section className="card acct-c ds">
        <h2>Datasets</h2>
        <div className="tablewrap">
          <table className="ds-table">
            <thead><tr><th scope="col">Dataset</th><th scope="col">Mode</th><th scope="col">Source live now</th><th scope="col">Ready</th><th scope="col">Changed</th></tr></thead>
            <tbody>
              {r.datasets.map((d) => {
                const rd = ready[d.dataset];
                return (
                  <tr key={d.dataset}>
                    <th scope="row">{d.label}</th>
                    <td>
                      <div className="ds-seg" role="group" aria-label={`${d.label} mode`}>
                        {MODES.map((m) => (
                          <button key={m} type="button" aria-pressed={d.mode === m} disabled={one.isPending || d.mode === m}
                            onClick={() => switchOne(d, m)}>{MODE_LABEL[m]}</button>
                        ))}
                      </div>
                    </td>
                    <td>{d.live}</td>
                    <td>{rd?.ready ? <span className="ds-ok">Ready</span> : <span className="muted">{rd ? `${rd.cleanNights} of ${rd.needed} clean nights` : "—"}</span>}</td>
                    <td className="muted">{d.changedBy ? `${d.changedBy}, ${when(d.changedAt)}` : "never"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        {ask && <NotReadyAsk ask={ask} onCancel={() => setAsk(null)}
          onSwitch={() => { one.mutate({ dataset: ask.dataset, mode: ask.mode, confirmNotReady: true }); setAsk(null); }} />}
      </section>

      <Readiness r={r} />
      <PriorityPeriods p={r.priority} />
      <SourcesPerDataset s={r.sources} labels={Object.fromEntries(r.datasets.map((d) => [d.dataset, d.label]))} />
      <CompareView />

      <section className="card acct-c ds">
        <h2>Switch log</h2>
        {r.log.length === 0 ? <p className="muted">No switch yet: every dataset is on FinEdge.</p> : (
          <div className="tablewrap">
            <table className="ds-table">
              <thead><tr><th scope="col">When</th><th scope="col">Who</th><th scope="col">Dataset</th><th scope="col">From</th><th scope="col">To</th><th scope="col">How</th><th scope="col"><span className="sr-only">Undo</span></th></tr></thead>
              <tbody>
                {r.log.map((l) => (
                  <tr key={l.id}>
                    <td>{when(l.at)}</td><td>{l.actor ?? "—"}</td><td>{l.dataset === "*" ? "all (safety net)" : l.dataset}</td>
                    <td>{MODE_LABEL[l.from_mode as Mode] ?? l.from_mode}</td><td>{MODE_LABEL[l.to_mode as Mode] ?? l.to_mode}</td><td>{l.via}</td>
                    <td>{l.dataset !== "*" && <button type="button" disabled={undo.isPending} onClick={() => {
                      if (l.via !== "main" || window.confirm("Undo the whole main switch (every dataset it moved)?")) undo.mutate(l.id);
                    }}>Undo</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="card acct-c ds">
        <h2>FinLit jobs the platform will replace</h2>
        <p className="muted">Marked only: these keep running until the platform takes them over.</p>
        <ul>{r.replaces.map((j) => <li key={j.job}><b>{j.job}</b>: {j.what}</li>)}</ul>
      </section>
    </>
  );
}

/** Task #899: the question before a not-ready dataset leaves FinEdge's live answers. Cancel has the focus; Escape or a click outside cancels. */
function NotReadyAsk({ ask, onCancel, onSwitch }: { ask: Ask; onCancel: () => void; onSwitch: () => void }) {
  const cancel = useRef<HTMLButtonElement>(null), id = useId();
  useEffect(() => {
    const back = document.activeElement as HTMLElement | null;
    cancel.current?.focus();
    return () => back?.focus?.();
  }, []);
  return (
    <div className="ds-back" onMouseDown={(e) => { if (e.target === e.currentTarget) onCancel(); }}>
      <div className="ds-dlg" role="alertdialog" aria-modal="true" aria-labelledby={id + "t"} aria-describedby={id + "d"}
        onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onCancel(); } }}>
        <h3 id={id + "t"}>Switch {ask.label} to {MODE_LABEL[ask.mode]}?</h3>
        <p id={id + "d"}>{ask.label} is not ready: {ask.readiness}. Switch it to {MODE_LABEL[ask.mode]} anyway?</p>
        <div className="ds-dlg-row">
          <button ref={cancel} type="button" onClick={onCancel}>Cancel</button>
          <button type="button" className="ds-dlg-go" onClick={onSwitch}>Switch anyway</button>
        </div>
      </div>
    </div>
  );
}

const PART_LABEL: Record<string, string> = { pl_quarterly: "Quarterly profit and loss", pl_annual: "Yearly profit and loss", bs_annual: "Balance sheet", cf_annual: "Cash flow" };

export function PriorityPeriods({ p }: { p: DataSourceState["priority"] }) {
  if (!p || p.periods.length === 0) return null;
  return (
    <section className="card acct-c ds">
      <h2>Copied periods asked of the platform</h2>
      <p className="muted">Periods the data provider copied from an earlier period are shown blank on the site. Each night, before its slice, the comparison asks the FinLit Data platform for them first. Night of {p.night}. Nothing is refilled from here.</p>
      <div className="tablewrap">
        <table className="ds-table">
          <thead><tr><th scope="col">Company</th><th scope="col">Statement</th><th scope="col">Period</th><th scope="col">Copies</th><th scope="col">On the platform</th><th scope="col">Its lines add up</th></tr></thead>
          <tbody>
            {p.periods.map((x, i) => (
              <tr key={i} data-testid={`prio-${x.symbol}-${x.part}`}>
                <th scope="row">{x.symbol} <span className="muted">({x.statement})</span></th>
                <td>{PART_LABEL[x.part] ?? x.part}</td><td>{x.period}</td><td>{x.copies ?? "—"}</td>
                <td>{x.verdict === "platform = copy" ? "the same copied figures" : x.verdict === "platform differs" ? "different figures (possibly the real ones)" : "not on the platform"}</td>
                <td>{x.ties == null ? "—" : x.ties ? "yes" : "no"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const SOURCE_WORDS: Record<string, string> = { platform: "its own sources", "finedge-copy": "its stored copy of FinEdge", mixed: "partly each", "not sent": "not said" };

export function SourcesPerDataset({ s, labels }: { s: DataSourceState["sources"]; labels: Record<string, string> }) {
  if (!s) return null;
  const rows = Object.entries(s.datasets);
  return (
    <section className="card acct-c ds">
      <h2>Where the platform's answers come from</h2>
      <p className="muted">Each night one stored request per dataset is asked again of the FinLit Data platform, which says where its answer came from (X-FDP-Source). A dataset answered from its stored copy of FinEdge stops at that copy when FinEdge ends. Night of {s.night}.</p>
      <div className="tablewrap">
        <table className="ds-table">
          <thead><tr><th scope="col">Dataset</th><th scope="col">The platform answers from</th><th scope="col">Answer</th></tr></thead>
          <tbody>
            {rows.map(([ds, v]) => (
              <tr key={ds} data-testid={`src-${ds}`}>
                <th scope="row">{labels[ds] ?? ds}</th>
                <td>{v.source == null ? (v.note ?? "no answer") : (SOURCE_WORDS[v.source] ?? v.source)}</td>
                <td>{v.status == null ? "—" : v.status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Readiness({ r }: { r: DataSourceState }) {
  return (
    <section className="card acct-c ds">
      <h2>Ready to switch</h2>
      <p className="muted">Each night (00:00-07:00 IST), every dataset in Shadow is compared for one slice of the companies FinLit holds (the slices rotate night by night, so consecutive nights together cover every company; each night shows which slice it compared): FinLit's stored FinEdge answer against the platform's. A night is clean when at least 99.5% of the answers match within 0.5% on every figure. A dataset is ready after {r.readyNights} clean nights in a row.</p>
      <div className="tablewrap">
        <table className="ds-table">
          <thead><tr><th scope="col">Dataset</th><th scope="col">Last night</th><th scope="col">Match rate</th><th scope="col">Compared</th><th scope="col">Not on platform</th><th scope="col">Visitors' sample</th><th scope="col">Clean nights</th><th scope="col">Worst differences</th></tr></thead>
          <tbody>
            {r.readiness.map((x) => {
              const worst = r.worstDiffs[x.dataset] ?? [];
              return (
                <tr key={x.dataset}>
                  <th scope="row">{x.label}</th>
                  <td>{x.lastNight ?? "—"}{x.lastSlice ? <span className="muted"> ({x.lastSlice})</span> : null}</td>
                  <td>{x.matchRate == null ? "—" : `${x.matchRate}%`}</td>
                  <td>{x.compared.toLocaleString("en-IN")}</td>
                  <td>{x.failed.toLocaleString("en-IN")}</td>
                  <td>{x.liveMatchRate == null ? "—" : `${x.liveMatchRate}%`}</td>
                  <td>{x.ready ? <span className="ds-ok">Ready ({x.cleanNights})</span> : `${x.cleanNights} of ${x.needed}`}</td>
                  <td>{worst.length === 0 ? "—" : (
                    <details><summary>{worst.length}</summary>
                      <ul className="ds-diffs">{worst.map((w, i) => <li key={i}>{w.symbol ?? "market"} {w.field}: FinEdge {show(w.finedge)}, platform {show(w.platform)}{w.diff_pct != null ? ` (${w.diff_pct}%)` : ""}</li>)}</ul>
                    </details>)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function CompareView() {
  const [symbol, setSymbol] = useState("");
  const [statement, setStatement] = useState<"consolidated" | "standalone">("consolidated");
  const [onlyOff, setOnlyOff] = useState(true);
  const [cat, setCat] = useState<Category | "all">("all");
  const cmp = useMutation<Compare, ApiError, string>({ mutationFn: (s) => apiSend<Compare>("POST", "/api/admin/data-source/compare", { symbol: s, statement }) });
  const [asked, setAsked] = useState<{ symbol: string; statement: string } | null>(null);
  const [csvErr, setCsvErr] = useState<string | null>(null);
  const csv = async () => {
    setCsvErr(null);
    const headers: Record<string, string> = { "Content-Type": "application/json", Accept: "text/csv" };
    const t = csrfToken();
    if (t) headers["X-CSRF-Token"] = t;
    const res = await fetch(apiUrl("/api/admin/data-source/compare"), { method: "POST", credentials: "include", headers, body: JSON.stringify({ symbol: asked?.symbol ?? symbol.trim().toUpperCase(), statement: asked?.statement ?? statement, format: "csv" }) });
    if (!res.ok) { setCsvErr("The CSV could not be made."); return; }
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = `finedge-vs-platform-${asked?.symbol ?? symbol.trim().toUpperCase()}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  };
  const d = cmp.data;
  const rows = d ? d.rows.filter((x) => (cat === "all" ? !onlyOff || x.off : x.category === cat)) : [];
  const hasCats = !!d?.categories;
  return (
    <section className="card acct-c ds">
      <h2>Compare a company</h2>
      <p className="muted">Asks FinEdge and the FinLit Data platform now, whichever is live, and puts every figure side by side. Differences over 0.5% are marked, each figure gets its category and, where one is known, the reason.</p>
      <form className="ds-cmp" onSubmit={(e) => { e.preventDefault(); if (symbol.trim()) { setAsked({ symbol: symbol.trim().toUpperCase(), statement }); cmp.mutate(symbol.trim().toUpperCase()); } }}>
        <label>Company symbol <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="TCS" maxLength={32} required /></label>
        <label>Basis <select value={statement} onChange={(e) => setStatement(e.target.value as "consolidated" | "standalone")}><option value="consolidated">Consolidated</option><option value="standalone">Standalone</option></select></label>
        <button type="submit" disabled={cmp.isPending}>{cmp.isPending ? "Asking both…" : "Compare"}</button>
        {d && <button type="button" onClick={csv}>Download as CSV</button>}
      </form>
      <ReportPdfs symbol={symbol.trim().toUpperCase()} />
      {cmp.isError && <div className="formerr" role="alert">{(cmp.error.body?.detail as string) || "The comparison did not go through."}</div>}
      {csvErr && <div className="formerr" role="alert">{csvErr}</div>}
      {d && (
        <>
          <p>{d.symbol}: {d.off.toLocaleString("en-IN")} of {d.fields.toLocaleString("en-IN")} figures differ by more than 0.5% (or are missing on one side).
            {d.categories && <> <b>{d.categories.same.toLocaleString("en-IN")} of {d.fields.toLocaleString("en-IN")} figures the same.</b></>}</p>
          {d.sections && <SectionGrid sections={d.sections} />}
          {d.lagging && d.lagging.length > 0 && (
            <div className="ds-lag"><b>Lagging: the platform's newest period is older than FinEdge's</b>
              <ul className="ds-parts">{d.lagging.map((l) => <li key={l.part} data-testid={`lag-${l.part}`}>{l.part}: FinEdge {l.finedgeNewest ?? "—"}{l.finedgeAgeDays != null ? ` (${l.finedgeAgeDays} days old)` : ""}, platform {l.platformNewest ?? "none"}{l.platformAgeDays != null ? ` (${l.platformAgeDays} days old)` : ""}; {l.behindPeriods} period{l.behindPeriods === 1 ? "" : "s"} behind.</li>)}</ul>
            </div>
          )}
          <ul className="ds-parts">{d.parts.map((p) => <li key={p.part}>{p.part}: {p.off} of {p.fields} differ. FinEdge: {p.finedgeSource}. Platform: {p.platformSource}.
            {" "}<span className="ds-fdp" data-testid={`fdp-${p.part}`}>X-FDP-Source: {p.fdpSource ?? "not sent"}</span></li>)}</ul>
          <div className="ds-cmp">
            <label className="ds-tick"><input type="checkbox" checked={onlyOff} disabled={cat !== "all"} onChange={(e) => setOnlyOff(e.target.checked)} /> only the differences</label>
            {hasCats && <label>Category <select aria-label="Category" value={cat} onChange={(e) => setCat(e.target.value as Category | "all")}>
              <option value="all">Every category</option>{CATEGORIES.map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]} ({(d.categories?.[c] ?? 0).toLocaleString("en-IN")})</option>)}</select></label>}
          </div>
          <div className="tablewrap">
            <table className="ds-table ds-cmp-table">
              <thead><tr><th scope="col">Part</th><th scope="col">Field</th>{hasCats && <th scope="col">Period</th>}<th scope="col">FinEdge</th><th scope="col">FinLit Data platform</th><th scope="col">Difference</th>
                {hasCats && <><th scope="col">Category</th><th scope="col">Reason</th></>}</tr></thead>
              <tbody>
                {rows.slice(0, 1500).map((x, i) => (
                  <tr key={i} className={x.off ? "ds-off" : undefined}>
                    <td>{x.part}</td><td className="ds-field">{x.field}</td>{hasCats && <td>{x.period ?? "—"}</td>}<td>{show(x.finedge)}</td><td>{show(x.platform)}</td>
                    <td>{x.diffPct == null ? (x.off ? "missing" : "—") : `${x.diffPct}%`}</td>
                    {hasCats && <><td>{x.category ? CATEGORY_LABEL[x.category] : "—"}</td><td>{x.reason ?? "—"}{x.reason && x.explained === false ? " (not explained)" : ""}</td></>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {rows.length > 1500 && <p className="muted">The first 1,500 rows are shown; the CSV has all {rows.length.toLocaleString("en-IN")}.</p>}
        </>
      )}
    </section>
  );
}

/** Part 13R: counts per report section and category (the comparison PDF's page 1). */
function SectionGrid({ sections }: { sections: Record<string, SectionCounts> }) {
  const order = ["summary", "financials", "segments", "ratios", "events", "ownership", "peers"];
  const keys = [...order.filter((k) => sections[k]), ...Object.keys(sections).filter((k) => !order.includes(k))];
  return (
    <div className="tablewrap">
      <table className="ds-table" aria-label="Figures per section and category">
        <thead><tr><th scope="col">Section</th><th scope="col">Figures</th><th scope="col">Same</th><th scope="col">Differs (unexplained)</th><th scope="col">Missing on our side (explained)</th><th scope="col">Only on our side</th><th scope="col">Lagging</th></tr></thead>
        <tbody>{keys.map((k) => { const v = sections[k]; return (
          <tr key={k}><td>{SECTION_LABEL[k] ?? k}</td><td>{v.fields}</td><td>{v.same}</td><td>{v.differs} ({v.differsUnexplained})</td><td>{v.missing_ours} ({v.missingExplained ?? 0})</td><td>{v.only_ours}</td><td>{v.lagging}</td></tr>); })}</tbody>
      </table>
    </div>
  );
}

/** Part 13R: the company report PDFs (FinEdge, the FinLit Data Platform, the comparison) for the company typed in the box. "Download PDFs" asks the
 *  server's report-pdfs job for new ones (both bases; it asks FinEdge and the platform again), follows them and offers the zip; "Latest PDFs" only
 *  shows the ones already made, asking neither source. Administrators only, like the whole page. */
export function ReportPdfs({ symbol }: { symbol: string }) {
  const [watch, setWatch] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const valid = /^[A-Z0-9&-]{1,20}$/.test(symbol);
  const st = useQuery<ReportStatus, ApiError>({
    queryKey: ["admin-report-pdfs", watch], queryFn: () => apiGet<ReportStatus>(`/api/admin/data-source/reports/${encodeURIComponent(watch as string)}`), enabled: !!watch, retry: false,
    refetchInterval: (q) => (q.state.data && (q.state.data.state === "queued" || q.state.data.state === "running") ? 10_000 : false),
  });
  const ask = useMutation<ReportStatus, ApiError, string>({ mutationFn: (s) => apiSend<ReportStatus>("POST", "/api/admin/data-source/reports", { symbol: s, statement: "both" }),
    onSuccess: (_r, s) => { setErr(null); setWatch(s); st.refetch(); } });
  const save = async () => {
    setErr(null);
    const res = await fetch(apiUrl(`/api/admin/data-source/reports/${encodeURIComponent(watch as string)}/zip`), { credentials: "include" });
    if (!res.ok) { setErr("The PDFs could not be downloaded."); return; }
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = `${watch}-report-pdfs.zip`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  };
  const s = st.data && st.data.symbol === watch ? st.data : undefined;
  return (
    <div className="ds-pdfs">
      <button type="button" disabled={!valid || ask.isPending} onClick={() => ask.mutate(symbol)}>{ask.isPending ? "Asking…" : "Download PDFs"}</button>
      <button type="button" disabled={!valid} onClick={() => { setErr(null); if (watch === symbol) st.refetch(); else setWatch(symbol); }}>Latest PDFs</button>
      <span className="muted"> The FinEdge report, the same report from the FinLit Data Platform and the comparison, both bases, made by the server's report-pdfs job (it starts within about 5 minutes; a company takes 1–3 minutes).</span>
      {ask.isError && <div className="formerr" role="alert">{(ask.error.body?.detail as string) || "The PDFs could not be asked for."}</div>}
      {err && <div className="formerr" role="alert">{err}</div>}
      {s && (
        <p role="status" data-testid="pdf-status">
          {s.state === "queued" && <>{s.symbol}: waiting for the report-pdfs job{s.position && s.position > 1 ? ` (${s.position - 1} ahead)` : ""}.{s.error ? ` ${s.error}` : ""}</>}
          {s.state === "running" && <>{s.symbol}: making the PDFs now…</>}
          {s.state === "failed" && <>{s.symbol}: the PDFs could not be made: {s.error}</>}
          {s.state === "done" && <>{s.symbol}: {s.files?.length ?? 0} files made {s.generatedAt ? when(s.generatedAt) : ""}. {(s.files?.length ?? 0) > 0 && <button type="button" onClick={save}>Save the zip</button>}</>}
          {s.state === "none" && <>{s.symbol}: no PDFs yet. Press Download PDFs to have them made.</>}
          {s.notes?.map((n) => <span key={n} className="muted"> {n}</span>)}
          {s.platformKeySet === false && <span className="muted"> The platform key is not set on the server, so only the FinEdge report can be made.</span>}
        </p>
      )}
    </div>
  );
}
