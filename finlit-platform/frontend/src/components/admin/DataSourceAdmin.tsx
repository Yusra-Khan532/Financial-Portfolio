// Console > Data source (Part 13, 30 Nov 2026): the switch from FinEdge to the FinLit Data Platform (finlit/data_source_api.py, administrators only).
// The main switch moves every dataset at once; each dataset also has its own switch. Every switch is logged and undone in one click. The compare
// view asks both sources for one company and shows them side by side (differences over 0.5% marked), with a CSV download. Styles: styles/data-source-admin.css (ds-).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend, apiUrl, csrfToken } from "../../lib/api";
import "../../styles/data-source-admin.css";

type Mode = "finedge" | "shadow" | "platform" | "frozen";
type Dataset = { dataset: string; label: string; mode: Mode; live: string; changedBy: string | null; changedAt: string | null };
type Ready = { dataset: string; label: string; cleanNights: number; needed: number; ready: boolean; lastNight: string | null; matchRate: number | null;
  compared: number; failed: number; liveMatchRate: number | null };
type LogRow = { id: number; at: string; actor: string | null; dataset: string; from_mode: string; to_mode: string; via: string; undo_of: number | null };
type Diff = { night: string; source: string; req_key: string; symbol: string | null; field: string; finedge: string | null; platform: string | null; diff_pct: number | null };
export type DataSourceState = { datasets: Dataset[]; live: string; refused: { since?: string; status?: number } | null; platformKeySet: boolean; platformUrl: string;
  readyNights: number; readiness: Ready[]; log: LogRow[]; worstDiffs: Record<string, Diff[]>; replaces: { job: string; what: string }[] };
type CompareRow = { part: string; dataset: string; field: string; finedge: unknown; platform: unknown; diffPct: number | null; off: boolean; finedgeSource: string; platformSource: string };
type Compare = { symbol: string; statement: string; fields: number; off: number; rows: CompareRow[];
  parts: { part: string; dataset: string; finedgeSource: string; platformSource: string; fields: number; off: number; fdpSource?: string | null }[] };

export const MODE_LABEL: Record<Mode, string> = { finedge: "FinEdge", shadow: "Shadow", platform: "FinLit Data", frozen: "Frozen" };
const MODES: Mode[] = ["finedge", "shadow", "platform", "frozen"];
const when = (s: string | null) => (s ? new Date(s).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "—");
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
  const one = useMutation({ mutationFn: (v: { dataset: string; mode: Mode }) => apiSend<DataSourceState>("POST", "/api/admin/data-source/mode", v), onSuccess: done,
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
  return (
    <>
      <section className="card acct-c ds">
        <h2>Data source</h2>
        <p className="muted">Where FinLit's company data comes from. FinEdge ends on 20 Dec 2026; the FinLit Data platform answers the same requests. A switch takes effect within a minute, without a deploy, for the site and its jobs. The Prism service (site-api) follows FINEDGE_ROUTE on the server and moves to the platform by itself if FinEdge refuses its key.</p>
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
                            onClick={() => one.mutate({ dataset: d.dataset, mode: m })}>{MODE_LABEL[m]}</button>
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
      </section>

      <Readiness r={r} />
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

function Readiness({ r }: { r: DataSourceState }) {
  return (
    <section className="card acct-c ds">
      <h2>Ready to switch</h2>
      <p className="muted">Each night (00:00-07:00 IST), every dataset in Shadow is compared for every company FinLit holds: FinLit's stored FinEdge answer against the platform's. A night is clean when at least 99.5% of the answers match within 0.5% on every figure. A dataset is ready after {r.readyNights} clean nights in a row.</p>
      <div className="tablewrap">
        <table className="ds-table">
          <thead><tr><th scope="col">Dataset</th><th scope="col">Last night</th><th scope="col">Match rate</th><th scope="col">Compared</th><th scope="col">Not on platform</th><th scope="col">Visitors' sample</th><th scope="col">Clean nights</th><th scope="col">Worst differences</th></tr></thead>
          <tbody>
            {r.readiness.map((x) => {
              const worst = r.worstDiffs[x.dataset] ?? [];
              return (
                <tr key={x.dataset}>
                  <th scope="row">{x.label}</th>
                  <td>{x.lastNight ?? "—"}</td>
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
  const rows = d ? (onlyOff ? d.rows.filter((x) => x.off) : d.rows) : [];
  return (
    <section className="card acct-c ds">
      <h2>Compare a company</h2>
      <p className="muted">Asks FinEdge and the FinLit Data platform now, whichever is live, and puts every figure side by side. Differences over 0.5% are marked.</p>
      <form className="ds-cmp" onSubmit={(e) => { e.preventDefault(); if (symbol.trim()) { setAsked({ symbol: symbol.trim().toUpperCase(), statement }); cmp.mutate(symbol.trim().toUpperCase()); } }}>
        <label>Company symbol <input value={symbol} onChange={(e) => setSymbol(e.target.value)} placeholder="TCS" maxLength={32} required /></label>
        <label>Basis <select value={statement} onChange={(e) => setStatement(e.target.value as "consolidated" | "standalone")}><option value="consolidated">Consolidated</option><option value="standalone">Standalone</option></select></label>
        <button type="submit" disabled={cmp.isPending}>{cmp.isPending ? "Asking both…" : "Compare"}</button>
        {d && <button type="button" onClick={csv}>Download as CSV</button>}
      </form>
      {cmp.isError && <div className="formerr" role="alert">{(cmp.error.body?.detail as string) || "The comparison did not go through."}</div>}
      {csvErr && <div className="formerr" role="alert">{csvErr}</div>}
      {d && (
        <>
          <p>{d.symbol}: {d.off.toLocaleString("en-IN")} of {d.fields.toLocaleString("en-IN")} figures differ by more than 0.5% (or are missing on one side).</p>
          <ul className="ds-parts">{d.parts.map((p) => <li key={p.part}>{p.part}: {p.off} of {p.fields} differ. FinEdge: {p.finedgeSource}. Platform: {p.platformSource}.
            {" "}<span className="ds-fdp" data-testid={`fdp-${p.part}`}>X-FDP-Source: {p.fdpSource ?? "not sent"}</span></li>)}</ul>
          <label className="ds-tick"><input type="checkbox" checked={onlyOff} onChange={(e) => setOnlyOff(e.target.checked)} /> only the differences</label>
          <div className="tablewrap">
            <table className="ds-table ds-cmp-table">
              <thead><tr><th scope="col">Part</th><th scope="col">Field</th><th scope="col">FinEdge</th><th scope="col">FinLit Data platform</th><th scope="col">Difference</th></tr></thead>
              <tbody>
                {rows.slice(0, 1500).map((x, i) => (
                  <tr key={i} className={x.off ? "ds-off" : undefined}>
                    <td>{x.part}</td><td className="ds-field">{x.field}</td><td>{show(x.finedge)}</td><td>{show(x.platform)}</td>
                    <td>{x.diffPct == null ? (x.off ? "missing" : "—") : `${x.diffPct}%`}</td>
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
