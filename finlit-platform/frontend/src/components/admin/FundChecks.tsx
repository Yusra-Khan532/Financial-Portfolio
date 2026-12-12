// Console > Data health: the nightly fund check (task #656 F, backend finlit/fundcheck.py): every mutual fund and ETF figure compared with its public
// source, and the failures by scheme, figure, source value, site value and days stale. The limits are in the database (fund_check_limits) so they
// can be tuned after the first week of reports.
import { useState } from "react";
import { Link } from "react-router";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { fmtDate, fmtDateTime } from "../../lib/format";
import "../../styles/fundchecks.css";

export type FundCheckRow = { kind: "mf" | "etf"; key: string; figure: string; rule: string; name: string | null; house: string | null; source: string;
  sourceValue: string | null; siteValue: string | null; sourceDate: string | null; siteDate: string | null; daysStale: number | null; note: string | null;
  firstSeen: string | null; link: string };
export type FundChecks = {
  job: { status?: string; at?: string } | null;
  latest: { at: string; findings: number; counts: Record<string, Record<string, number>>; checked: Record<string, Record<string, unknown>>; held: { schemes: number; etfs: number }; seconds: number } | null;
  limits: { param: string; value: number; unit: string; note: string }[];
  labels: Record<string, string>; whenFails: Record<string, string>;
  runs: { at: string; counts: Record<string, Record<string, number>>; seconds: number | null }[];
  byHouse: { house: string; count: number }[];
  total: number; limit: number; offset: number; rows: FundCheckRow[];
};

export const RULE_LABEL: Record<string, string> = { stale: "Behind the source", late: "Not published yet", mismatch: "Differs from the source", missing: "Missing", review: "To review", checked: "Checked, shown with a note" };
const FIGURES = ["nav", "aum", "ter", "r1y", "r3y", "r5y", "ret_1y", "ret_3y", "ret_5y", "price", "premium", "index"];
const PAGE = 200;
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const day = (d: string | null) => (d ? fmtDate(d, { year: true }) : "—");

export function fundChecksUrl(f: { figure: string; rule: string; q: string; limit: number }): string {
  const p = new URLSearchParams();
  if (f.figure) p.set("figure", f.figure);
  if (f.rule) p.set("rule", f.rule);
  if (f.q.trim()) p.set("q", f.q.trim());
  p.set("limit", String(f.limit));
  return `/api/admin/fund-checks?${p.toString()}`;
}

/** Task #656 (F2): an ETF premium to NAV beyond the limit is held back on the site until an administrator checks it here; the note is shown
 * beside the figure on the ETF page ("Checked by our team on <day>: <note>"). A check can be withdrawn. */
export function PremiumCheck({ row }: { row: FundCheckRow }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const path = `/api/admin/fund-checks/premium/${encodeURIComponent(row.key)}`;
  const done = () => { setOpen(false); setNote(""); void qc.invalidateQueries({ queryKey: ["admin-fund-checks"] }); };
  const check = useMutation({ mutationFn: () => apiSend("POST", path, { note: note.trim() }), onSuccess: done });
  const undo = useMutation({ mutationFn: () => apiSend("DELETE", path), onSuccess: done });
  if (row.rule === "checked") return (
    <div className="fc-act">
      <button type="button" className="linkbtn" onClick={() => undo.mutate()} disabled={undo.isPending}>{undo.isPending ? "Withdrawing…" : "Withdraw the check"}</button>
      {undo.isError && <small className="fc-warn" role="alert">{msg(undo.error)}</small>}
    </div>);
  if (row.rule !== "review") return null;
  if (!open) return <div className="fc-act"><button type="button" className="linkbtn" onClick={() => setOpen(true)}>Mark as checked</button></div>;
  const ok = note.trim().length >= 10;
  return (
    <form className="fc-act fc-form" onSubmit={(e) => { e.preventDefault(); if (ok) check.mutate(); }}>
      <label>What was checked (shown on the ETF page with the figure)
        <textarea value={note} maxLength={400} rows={3} onChange={(e) => setNote(e.target.value)}
          placeholder="e.g. The fund house has paused new units because of the overseas investment limit, so the price is above the NAV." /></label>
      <div className="fc-btns"><button type="submit" className="btn primary" disabled={!ok || check.isPending}>{check.isPending ? "Saving…" : "Save the check"}</button>
        <button type="button" className="btn" onClick={() => setOpen(false)}>Cancel</button></div>
      {!ok && note.length > 0 && <small className="muted">At least 10 characters.</small>}
      {check.isError && <small className="fc-warn" role="alert">{msg(check.error)}</small>}
    </form>);
}

/** Total failures of one run, all figures and rules together. */
export const runTotal = (c: Record<string, Record<string, number>>) => Object.values(c).reduce((a, r) => a + Object.values(r).reduce((x, y) => x + y, 0), 0);

export function FundChecksAdmin() {
  const [figure, setFigure] = useState("");
  const [rule, setRule] = useState("");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const url = fundChecksUrl({ figure, rule, q, limit });
  const res = useQuery({ queryKey: ["admin-fund-checks", url], queryFn: () => apiGet<FundChecks>(url), retry: false, placeholderData: (p) => p });
  const d = res.data;
  const label = (f: string) => d?.labels[f] ?? f;
  const pick = (f: string, r: string) => { setFigure(f); setRule(r); setLimit(PAGE); };
  return (
    <section className="card acct-c fc-adm" aria-labelledby="fc-h">
      <h2 id="fc-h">Fund figures checked against their sources</h2>
      <p className="muted">Each night, after the NAV, fund facts and portfolio jobs, every mutual fund and ETF figure is compared with its public source: NAV with
        AMFI's NAV file, fund size with AMFI and the fund house, expense ratio with AMFI's TER file, returns worked out again from the stored history, ETF
        prices with the last trading day, premium to NAV and the index each ETF follows. A return that cannot be worked out again is hidden on the list
        until it matches. A premium to NAV beyond the limit is held back on the ETF pages until it is marked as checked here.</p>
      {res.isError && <div className="formerr" role="alert">{msg(res.error)}</div>}
      {!d && !res.isError && <div className="skeleton" style={{ height: 160 }} />}
      {d && !d.latest && <p className="muted">The check has not run yet. It runs each night with the fund jobs (worker command <span className="mono">check-funds</span>).</p>}
      {d?.latest && (
        <>
          <p><b>Last run</b> {fmtDateTime(d.latest.at, { year: true })} · {d.latest.findings.toLocaleString("en-IN")} failures · returns held back on {d.latest.held.schemes} {d.latest.held.schemes === 1 ? "scheme" : "schemes"} and {d.latest.held.etfs} {d.latest.held.etfs === 1 ? "ETF" : "ETFs"}
            {d.job?.status && d.job.status !== "ok" && <> · <span className="fc-warn">last job: {d.job.status}</span></>}</p>
          {d.latest.checked.nav?.why ? <p className="fc-warn" role="status">NAV not checked in this run: {String(d.latest.checked.nav.why)}</p> : null}
          <div className="tw"><table className="qtt fc-counts">
            <caption className="sr-only">Failures by figure and rule; choose a number to list them</caption>
            <thead><tr><th>Figure</th>{Object.keys(RULE_LABEL).map((r) => <th key={r} className="num">{RULE_LABEL[r]}</th>)}<th>When it fails</th></tr></thead>
            <tbody>{FIGURES.filter((f) => d.latest!.counts[f]).map((f) => (
              <tr key={f}><th scope="row">{label(f)}</th>
                {Object.keys(RULE_LABEL).map((r) => { const n = d.latest!.counts[f]?.[r] ?? 0; return (
                  <td key={r} className="num">{n ? <button type="button" className="linkbtn" aria-label={`${label(f)}: ${RULE_LABEL[r]}, ${n}`} onClick={() => pick(f, r)}>{n.toLocaleString("en-IN")}</button> : "—"}</td>); })}
                <td><small>{d.whenFails[f.startsWith("r") && f !== "price" ? "returns" : f] ?? ""}</small></td></tr>))}
            </tbody></table></div>
          <div className="fc-filters" role="search" aria-label="Filter the failures">
            <label>Figure <select value={figure} onChange={(e) => { setFigure(e.target.value); setLimit(PAGE); }}>
              <option value="">All</option>{FIGURES.map((f) => <option key={f} value={f}>{label(f)}</option>)}</select></label>
            <label>Rule <select value={rule} onChange={(e) => { setRule(e.target.value); setLimit(PAGE); }}>
              <option value="">All</option>{Object.entries(RULE_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
            <label>Scheme, fund house or code <input value={q} maxLength={80} onChange={(e) => { setQ(e.target.value); setLimit(PAGE); }} placeholder="e.g. Mirae" /></label>
            {(figure || rule || q) && <button type="button" className="btn" onClick={() => { setFigure(""); setRule(""); setQ(""); setLimit(PAGE); }}>Clear</button>}
          </div>
          <p className="muted" aria-live="polite">{d.total.toLocaleString("en-IN")} {d.total === 1 ? "failure" : "failures"}{d.rows.length < d.total ? `, the first ${d.rows.length} shown (longest behind first)` : ""}</p>
          <div className="tw"><table className="qtt fc-rows">
            <thead><tr><th>Scheme</th><th>Figure</th><th>Rule</th><th>Source</th><th className="num">Source value</th><th className="num">Site value</th><th className="num">Days stale</th><th>Since</th></tr></thead>
            <tbody>{d.rows.map((r) => (
              <tr key={`${r.kind}|${r.key}|${r.figure}|${r.rule}`}>
                <td><Link to={r.link}><b>{r.name ?? r.key}</b></Link><br /><small className="muted">{r.kind === "etf" ? `ETF ${r.key}` : `Code ${r.key}`}{r.house ? ` · ${r.house}` : ""}</small></td>
                <td>{label(r.figure)}</td>
                <td>{RULE_LABEL[r.rule] ?? r.rule}{r.note && <><br /><small className="muted">{r.note}</small></>}{r.kind === "etf" && r.figure === "premium" && <PremiumCheck row={r} />}</td>
                <td><small>{r.source}</small></td>
                <td className="num">{r.sourceValue ?? "—"}{r.sourceDate && <><br /><small className="muted">{day(r.sourceDate)}</small></>}</td>
                <td className="num">{r.siteValue ?? "—"}{r.siteDate && <><br /><small className="muted">{day(r.siteDate)}</small></>}</td>
                <td className="num">{r.daysStale ?? "—"}</td>
                <td>{day(r.firstSeen)}</td>
              </tr>))}
            </tbody></table></div>
          {d.rows.length < d.total && <button type="button" className="btn" onClick={() => setLimit((n) => Math.min(n + PAGE, 1000))} disabled={limit >= 1000 || res.isFetching}>
            {limit >= 1000 ? "First 1,000 shown: narrow the filters" : "Show more"}</button>}
          {d.byHouse.length > 0 && <p className="muted fc-houses"><b>Most failures by fund house:</b> {d.byHouse.map((h) => `${h.house} ${h.count}`).join(" · ")}</p>}
          <details className="fc-more"><summary>Limits in use and the last runs</summary>
            <ul>{d.limits.map((l) => <li key={l.param}><span className="mono">{l.param}</span> = {l.value} {l.unit}: {l.note}</li>)}</ul>
            <ul>{d.runs.map((r) => <li key={r.at}>{fmtDateTime(r.at, { year: true })}: {runTotal(r.counts).toLocaleString("en-IN")} failures{r.seconds != null ? ` in ${r.seconds} s` : ""}</li>)}</ul>
          </details>
        </>
      )}
    </section>
  );
}
