// Console > Company exposure (Global Desk Part 13a, docs/WORLD.md D61-D64, task #589). The review queue of company exposure figures (revenue by
// region, exports, customer concentration, imported inputs, hedging, US FDA sites, foreign-currency debt, how prices are set): each with the quoted
// text and the page of the company's report it came from, whether that quote is on the page FinLit stores, and the page text around it. Accept makes
// a figure a company fact; Correct changes it (with a reason) and accepts it; Reject keeps it out (with a reason). A figure becomes a fact only when
// its quote is found on the stored page: the server refuses anything else. A figure can also be added by hand from a stored report; it waits for
// review like any other. The Stress Lab's industry defaults are listed, labelled as the team's judgement. The server checks role, sign-in code,
// Origin and CSRF and keeps every change (finlit/world/exposure_api.py). Styles: styles/world-exposure.css (wex- classes).
// Part 13b (D81-D84, task #638): figures read from the stored annual reports by the exposure-extract job arrive here as waiting figures, each with the
// provider that read it, its run and why its page was chosen; the Extraction block shows the last run, the totals, the queue of reports and the free
// calls each provider has left (key names only, never a value).
import { useState, type ChangeEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { dateFormat } from "../../lib/format";
import "../../styles/world-exposure.css";

type Status = "pending" | "verified" | "rejected" | "superseded";
type Unit = "pct" | "inr_cr" | "inr_mn" | "inr_lakh" | "usd_mn" | "count" | "text";
type QuoteState = "found" | "not_found" | "no_document" | "no_page" | "no_quote" | "not_checked";
type Context = { before: string; quote: string; after: string } | null;
export interface Figure { id: number; symbol: string; name: string; fy: number; fyLabel: string; type: string; typeLabel: string; metric: string; label: string;
  value: number | null; valueText: string | null; unit: Unit; shown: string; line: string;
  source: { url: string | null; title: string | null; page: number | null; pages: number | null; quote: string | null };
  quoteCheck: QuoteState; quoteLabel: string; context: Context; figureInQuote: boolean | null; note: string; extractedBy: string; extractedAt: string | null;
  confidence: number | null; verifiedBy: string | null; verifiedAt: string | null; status: Status | "default"; statusLabel: string; reason: string; version: number; changes: number;
  extraction?: { provider: string; providerLabel: string; run: number | null; held: boolean; why: string | null } | null }
interface Catalogue { types: { type: string; label: string; line: string; open: boolean; openUnits: Unit[]; metrics: { metric: string; label: string; units: Unit[] }[] }[];
  units: Record<Unit, string>; statuses: Record<string, string>; quote: Record<QuoteState, string> }
export interface QueueView { status: Status; symbol: string; rows: Figure[]; limit: number; counts: Record<string, number>; companies: number;
  defaults: { level: string; levelLabel: string; name: string; note: string; values: { label: string; shown: string }[] }[]; catalogue: Catalogue; labels: { fact: string; default: string } }
interface Doc { link: string; kind: string; title: string | null; filed: string | null; pages: number }
interface Check { quoteCheck: QuoteState; quoteLabel: string; context: Context; pages: number | null; symbol: string | null; figureInQuote: boolean | null }
export interface Run { id: number; startedAt: string; finishedAt: string | null; status: "running" | "ok" | "waiting" | "failed"; waiting: string; reportsRead: number;
  reportsSent: number; noPages: number; calls: number; tokensIn: number; tokensOut: number; proposed: number; held: number; rejected: number; duplicates: number;
  providers: Record<string, number>; note: string | null }
export interface Provider { id: string; label: string; priority: number; state: string; detail: string; keys: { name: string; set: boolean }[]; used: number | null;
  cap: number | null; leftNow: number | null; nextReset: string | null; spareFloor: number; extractCallsToday: number; demoted: boolean }
export interface ExtractionView { lastRun: Run | null; runs: Run[];
  totals: { reportsDone: number; reportsNoPages: number; reportsFailed: number; calls: number; tokensIn: number; tokensOut: number; proposed: number; held: number;
    rejected: number; duplicates: number; accepted: number; waitingReview: number; rejectedByReviewer: number };
  rejectReasons: { reason: string; n: number }[]; queue: { waiting: number; newWaiting: number; late: number; newDays: number; oldestNew: string | null };
  providers: Provider[]; window: { text: string; nextStart: string; openNow: boolean }; rules: { promptVersion: string; ruleVersion: string; maxPages: number; spareShare: number; storedPages: number };
  offload: string }
interface Change { id: number; action: string; reason: string; actor: string; at: string; old: Record<string, unknown> | null; new: Record<string, unknown> | null }

const KEY = "world-exposure-admin";
const TABS: [Status, string][] = [["pending", "Waiting"], ["verified", "Accepted"], ["rejected", "Rejected"], ["superseded", "Replaced"]];
const ACTION: Record<string, string> = { propose: "Added", accept: "Accepted", correct: "Corrected and accepted", reject: "Rejected", supersede: "Replaced",
  seed: "Seeded", seed_update: "Seed changed", seed_remove: "Seed removed" };
const msg = (e: unknown) => {
  if (!(e instanceof ApiError)) return "Could not reach the server.";
  const p = (e.body as { problems?: string[] }).problems;
  return e.body.detail || (p?.length ? p.join("; ") : e.body.status || "Failed");
};
const when = (s: string | null) => (s ? dateFormat({ day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Asia/Kolkata" }).format(new Date(s)) : "—");
const num = (v: string) => (v.trim() === "" ? null : Number(v.replace(/,/g, "")));
const n0 = (n: number | null | undefined) => (n == null ? "—" : n.toLocaleString("en-IN"));
const plural = (n: number, one: string, many: string) => `${n0(n)} ${n === 1 ? one : many}`;
const STATE: Record<string, string> = { ready: "Ready", off: "Switched off", "not-built": "Not built", "no-key": "No key", "no-model": "No model id" };

function Extraction() {
  const q = useQuery({ queryKey: [KEY, "extraction"], queryFn: () => apiGet<ExtractionView>("/api/world/admin/exposure/extraction"), retry: false });
  if (q.isError) return <section className="card acct-c"><h3>Extraction from annual reports</h3><div className="formerr">{msg(q.error)}</div></section>;
  if (!q.data) return <section className="card acct-c"><h3>Extraction from annual reports</h3><p className="wex-empty">Loading the extraction status…</p></section>;
  const x = q.data, r = x.lastRun, t = x.totals;
  return (
    <section className="card acct-c wex-x" aria-labelledby="wex-x-h">
      <h3 id="wex-x-h">Extraction from annual reports</h3>
      <p className="muted">The exposure-extract job reads the annual reports FinLit stores (the first {x.rules.storedPages} pages of each), picks at most {x.rules.maxPages} pages
        by keyword and table cues, and asks the AI router for each figure with the exact quote and page. Only a figure whose quote is on the page it names arrives in
        the queue; a figure not written in its quote is held with a note. {x.window.text}; {x.window.openNow ? "the window is open now" : `next window from ${when(x.window.nextStart)} IST`}.</p>
      <div className="wex-last" role="status">
        {r ? <>
          <p className="wex-note"><b>Last run</b> {when(r.startedAt)} IST{r.status === "waiting" ? " (waiting for the next window)" : r.status === "running" ? " (running)" : ""}:
            {" "}{plural(r.reportsRead, "report", "reports")} read ({n0(r.reportsSent)} sent, {n0(r.noPages)} with no page to send), {plural(r.proposed, "figure", "figures")} proposed,
            {" "}{n0(r.held)} held, {n0(r.rejected)} rejected by the quote check; {plural(r.calls, "call", "calls")}, {n0(r.tokensIn)} tokens in and {n0(r.tokensOut)} out.</p>
          {r.waiting && <p className="wex-wait">{r.waiting}</p>}
        </> : <p className="wex-empty">No run yet: the job runs on weekday nights.</p>}
      </div>
      <dl className="wex-stats" aria-label="All runs of the current prompt and rules">
        <div><dt>Reports read</dt><dd>{n0(t.reportsDone)}</dd></div>
        <div><dt>Figures proposed</dt><dd>{n0(t.proposed)}</dd></div>
        <div><dt>Held</dt><dd>{n0(t.held)}</dd></div>
        <div><dt>Rejected by the quote check</dt><dd>{n0(t.rejected)}</dd></div>
        <div><dt>Accepted by a reviewer</dt><dd>{n0(t.accepted)}</dd></div>
        <div><dt>Waiting for review</dt><dd>{n0(t.waitingReview)}</dd></div>
      </dl>
      <p className="wex-note">Reports to read: {n0(x.queue.waiting)}, of which {n0(x.queue.newWaiting)} stored in the last {x.queue.newDays} days
        {x.queue.oldestNew ? ` (the oldest stored ${when(x.queue.oldestNew)} IST)` : ""}{x.queue.late ? `; ${plural(x.queue.late, "report", "reports")} stored more than ${x.queue.newDays} days ago not read yet` : ""}.
        {" "}{n0(t.reportsNoPages)} with no page to send, {n0(t.reportsFailed)} whose answers failed the checks (asked again after a day, three times in all).</p>
      <h4 className="wex-sub">Free calls of the providers serving extraction</h4>
      <ul className="wex-provs">
        {x.providers.map((p) => (
          <li key={p.id}>
            <span className="wex-pname"><b>{p.label}</b> · {STATE[p.state] || p.state}{p.demoted ? " · demoted by the canary" : ""}</span>
            <span>{p.cap ? `${n0(p.used)} of ${n0(p.cap)} calls used today, ${n0(p.leftNow)} left now; the last ${n0(p.spareFloor)} are kept for classification and cards` : "No daily count kept"}
              {"; "}{plural(p.extractCallsToday, "extraction call", "extraction calls")} today{p.nextReset ? `; resets ${when(p.nextReset)} IST` : ""}</span>
            {p.detail && p.state !== "no-key" && <span className="wex-detail">{p.detail}</span>}
            <span className="wex-keys">Keys on the server: {p.keys.length ? p.keys.map((k) => `${k.name} (${k.set ? "set" : "not set"})`).join(", ") : "none needed"}</span>
          </li>
        ))}
      </ul>
      {x.rejectReasons.length > 0 && (
        <details className="wex-why">
          <summary>Why figures were rejected ({n0(t.rejected)})</summary>
          <ul className="wex-deflist">{x.rejectReasons.map((w) => <li key={w.reason}>{w.reason} ({n0(w.n)})</li>)}</ul>
        </details>
      )}
      <p className="wex-note">{x.offload} Prompt version {x.rules.promptVersion}, rule version {x.rules.ruleVersion}: the same pages are never sent twice for the same
        versions.</p>
    </section>
  );
}

function Field({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return <label className={`wex-f${wide ? " wex-wide" : ""}`}><span>{label}</span>{children}</label>;
}

function QuoteBlock({ quote, context }: { quote: string | null; context: Context }) {
  if (!quote) return <p className="wex-empty">No quoted text: this figure cannot be accepted until the line it comes from is quoted.</p>;
  if (!context) return <blockquote className="wex-quote">“{quote}”</blockquote>;
  return (
    <blockquote className="wex-quote" aria-label="The quote on the stored page, with the text around it">
      {context.before ? "…" + context.before : ""}<mark>{context.quote}</mark>{context.after ? context.after + "…" : ""}
    </blockquote>
  );
}

function CheckLine({ state, label, figure, note }: { state: QuoteState; label: string; figure: boolean | null; note?: boolean }) {
  const ok = state === "found";
  return (
    <span className="wex-meta">
      <span className="wex-chk" data-ok={ok ? "true" : "false"}>{ok ? "✓" : "✗"} {label}</span>
      {figure !== null && <span>{figure ? "The figure is written in the quote" : `The figure is not written in digits in the quote: ${note ? "the note gives the working" : "read it against the words"}`}</span>}
    </span>
  );
}

function History({ id }: { id: number }) {
  const q = useQuery({ queryKey: [KEY, "changes", id], queryFn: () => apiGet<{ changes: Change[] }>(`/api/world/admin/exposure/${id}/changes`) });
  if (q.isError) return <div className="formerr">{msg(q.error)}</div>;
  if (!q.data) return <p className="wex-empty">Loading the changes…</p>;
  return (
    <ol className="wex-hist" aria-label="Every change to this figure">
      {q.data.changes.map((c) => {
        const o = c.old as { value?: number; cited_text?: string } | null, n = c.new as { value?: number; cited_text?: string } | null;
        const moved = o && n && (o.value !== n.value || o.cited_text !== n.cited_text) ? ` (figure ${o.value ?? "—"} → ${n.value ?? "—"}${o.cited_text !== n.cited_text ? ", quote changed" : ""})` : "";
        return <li key={c.id}>{when(c.at)} IST · {ACTION[c.action] || c.action} by {c.actor}{moved}{c.reason ? ` · ${c.reason}` : ""}</li>;
      })}
    </ol>
  );
}

type Draft = { symbol: string; fy: string; type: string; metric: string; region: string; unit: Unit; value: string; value_text: string; source_doc_url: string;
  page: string; cited_text: string; note: string; reason: string };
const EMPTY: Draft = { symbol: "", fy: "2026", type: "revenue_geo", metric: "outside_india", region: "", unit: "pct", value: "", value_text: "", source_doc_url: "",
  page: "", cited_text: "", note: "", reason: "" };
const body = (d: Draft) => ({ fy: Number(d.fy), type: d.type, metric: d.metric === "_other" ? d.region.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") : d.metric,
  unit: d.unit, value: d.unit === "text" ? null : num(d.value), value_text: d.unit === "text" ? d.value_text : null, source_doc_url: d.source_doc_url.trim(),
  page: num(d.page), cited_text: d.cited_text || null, note: d.note });

function FigureFields({ cat, d, set, withSource }: { cat: Catalogue; d: Draft; set: (d: Draft) => void; withSource?: Doc[] | null }) {
  const on = (k: keyof Draft) => (e: ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => {
    const v = e.target.value;
    if (k === "type") {
      const t = cat.types.find((x) => x.type === v);
      const m = t?.metrics[0];
      set({ ...d, type: v, metric: m?.metric || "_other", unit: (m?.units[0] || t?.openUnits[0] || "pct") as Unit });
    } else if (k === "metric") {
      const t = cat.types.find((x) => x.type === d.type);
      const m = t?.metrics.find((x) => x.metric === v);
      set({ ...d, metric: v, unit: (m?.units.includes(d.unit) ? d.unit : m?.units[0] || t?.openUnits[0] || "pct") as Unit });
    } else set({ ...d, [k]: v });
  };
  const t = cat.types.find((x) => x.type === d.type);
  const units = (t?.metrics.find((x) => x.metric === d.metric)?.units || t?.openUnits || ["pct"]) as Unit[];
  return (
    <div className="wex-grid">
      <Field label="Type"><select value={d.type} onChange={on("type")}>{cat.types.map((x) => <option key={x.type} value={x.type}>{x.label}</option>)}</select></Field>
      <Field label="Metric"><select value={d.metric} onChange={on("metric")}>
        {t?.metrics.map((m) => <option key={m.metric} value={m.metric}>{m.label}</option>)}{t?.open && <option value="_other">Another region…</option>}</select></Field>
      {d.metric === "_other" && <Field label="Region (as the report names it)"><input value={d.region} onChange={on("region")} maxLength={40} placeholder="e.g. North America" /></Field>}
      <Field label="Financial year ending March"><input type="number" inputMode="numeric" value={d.fy} onChange={on("fy")} min={2000} max={2100} /></Field>
      <Field label="Unit"><select value={d.unit} onChange={on("unit")}>{units.map((u) => <option key={u} value={u}>{cat.units[u]}</option>)}</select></Field>
      {d.unit === "text"
        ? <Field label="The company's words" wide><input value={d.value_text} onChange={on("value_text")} maxLength={200} /></Field>
        : <Field label="Figure"><input inputMode="decimal" value={d.value} onChange={on("value")} placeholder={d.unit === "pct" ? "e.g. 58" : "e.g. 3456.78"} /></Field>}
      {withSource !== undefined && (withSource && withSource.length
        ? <Field label="Stored report" wide><select value={d.source_doc_url} onChange={on("source_doc_url")}><option value="">Choose a report</option>
            {withSource.map((x) => <option key={x.link} value={x.link}>{x.kind}{x.filed ? `, filed ${x.filed.slice(0, 10)}` : ""} · {x.pages} pages</option>)}</select></Field>
        : <Field label="Report address (https)" wide><input value={d.source_doc_url} onChange={on("source_doc_url")} maxLength={800} placeholder="https://" /></Field>)}
      <Field label="Page of the stored report"><input type="number" inputMode="numeric" value={d.page} onChange={on("page")} min={1} /></Field>
      <Field label="Quoted text (exactly as on the page)" wide><textarea value={d.cited_text} onChange={on("cited_text")} maxLength={2000} rows={3} /></Field>
      <Field label="Note: the working, when the figure is computed (optional)" wide><input value={d.note} onChange={on("note")} maxLength={300} placeholder="e.g. 3,456.78 / 31,580.23 = 10.9%" /></Field>
    </div>
  );
}

function useCheck(d: Draft) {
  return useMutation({ mutationFn: () => apiSend<Check>("POST", "/api/world/admin/exposure/check",
    { source_doc_url: d.source_doc_url, page: num(d.page), cited_text: d.cited_text || null, value: d.unit === "text" ? null : num(d.value), unit: d.unit }) });
}

function CheckResult({ c }: { c: Check | undefined }) {
  if (!c) return null;
  return <div role="status"><CheckLine state={c.quoteCheck} label={c.quoteLabel} figure={c.figureInQuote} />{c.context && <QuoteBlock quote={c.context.quote} context={c.context} />}</div>;
}

function Correct({ f, cat, done }: { f: Figure; cat: Catalogue; done: () => void }) {
  const known = cat.types.find((x) => x.type === f.type)?.metrics.some((m) => m.metric === f.metric);
  const [d, set] = useState<Draft>({ ...EMPTY, symbol: f.symbol, fy: String(f.fy), type: f.type, metric: known ? f.metric : "_other", region: known ? "" : f.metric.replace(/_/g, " "),
    unit: f.unit, value: f.value == null ? "" : String(f.value), value_text: f.valueText || "", source_doc_url: f.source.url || "", page: f.source.page ? String(f.source.page) : "",
    cited_text: f.source.quote || "", note: f.note });
  const check = useCheck(d);
  const save = useMutation({ mutationFn: () => apiSend("POST", `/api/world/admin/exposure/${f.id}/correct`, { ...body(d), reason: d.reason }), onSuccess: done });
  return (
    <div className="wex-wide" role="group" aria-label="Correct this figure">
      <FigureFields cat={cat} d={d} set={set} withSource={null} />
      <Field label="Reason for the correction (kept with the figure and in the audit log)" wide><input value={d.reason} onChange={(e) => set({ ...d, reason: e.target.value })} maxLength={300} /></Field>
      <CheckResult c={check.data} />
      {(save.error || check.error) && <div className="formerr" role="alert">{msg(save.error || check.error)}</div>}
      <div className="wex-act">
        <button type="button" className="btn" disabled={check.isPending} onClick={() => check.mutate()}>Check the quote</button>
        <button type="button" className="btn primary" disabled={save.isPending || d.reason.trim().length < 4} onClick={() => save.mutate()}>Save and accept</button>
      </div>
    </div>
  );
}

function Item({ f, cat, done }: { f: Figure; cat: Catalogue; done: () => void }) {
  const [open, setOpen] = useState<"" | "correct" | "reject" | "history">("");
  const [reason, setReason] = useState("");
  const act = useMutation({ mutationFn: (a: "accept" | "reject") => apiSend("POST", `/api/world/admin/exposure/${f.id}/${a}`, { reason }), onSuccess: done });
  const toggle = (k: typeof open) => setOpen(open === k ? "" : k);
  return (
    <li className="wex-item">
      <div className="wex-head"><b>{f.name}</b><span>{f.symbol}</span><span>{f.fyLabel}</span><span>{f.typeLabel}</span><span>{f.statusLabel}</span></div>
      <p className="wex-fig">{f.label}: {f.shown}</p>
      <QuoteBlock quote={f.source.quote} context={f.context} />
      <CheckLine state={f.quoteCheck} label={f.quoteLabel} figure={f.figureInQuote} note={!!f.note} />
      <div className="wex-meta">
        {f.source.page && <span>Page {f.source.page}{f.source.pages ? ` of ${f.source.pages}` : ""}</span>}
        {f.source.url && <a href={f.source.url} target="_blank" rel="noopener noreferrer">{f.source.title ? `The ${f.source.title}` : "The report"} (opens the filing)</a>}
        <span>Added {when(f.extractedAt)} IST by {f.extractedBy}</span>
        {f.extraction && <span>{f.extraction.run ? `Extraction run ${f.extraction.run}` : "Extraction"}{f.extraction.held ? "; held: the figure is not written in the quote" : ""}</span>}
        {f.confidence != null && <span>Extraction confidence {Math.round(f.confidence * 100)}%</span>}
        {f.verifiedBy && <span>Accepted {when(f.verifiedAt)} IST by {f.verifiedBy}</span>}
      </div>
      {f.extraction?.why && <p className="wex-chosen">Page {f.source.page}: {f.extraction.why}</p>}
      {f.note && <p className="wex-note">Note: {f.note}</p>}
      {f.reason && <p className="wex-note">Reason: {f.reason}</p>}
      {act.error && <div className="formerr" role="alert">{msg(act.error)}</div>}
      <div className="wex-act">
        {f.status === "pending" && <button type="button" className="btn primary sm" disabled={act.isPending || f.quoteCheck !== "found"}
          title={f.quoteCheck === "found" ? undefined : "The quote must be on the stored page first: correct it"} onClick={() => act.mutate("accept")}>Accept</button>}
        {f.status === "pending" && <button type="button" className="btn sm" aria-expanded={open === "correct"} onClick={() => toggle("correct")}>Correct</button>}
        {(f.status === "pending" || f.status === "verified") && <button type="button" className="btn sm" aria-expanded={open === "reject"} onClick={() => toggle("reject")}>Reject</button>}
        <button type="button" className="btn sm" aria-expanded={open === "history"} onClick={() => toggle("history")}>Changes ({f.changes})</button>
      </div>
      {open === "correct" && <Correct f={f} cat={cat} done={done} />}
      {open === "reject" && (
        <div className="wex-act">
          <Field label="Reason for rejecting (kept with the figure and in the audit log)" wide><input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} /></Field>
          <button type="button" className="btn sm" disabled={act.isPending || reason.trim().length < 4} onClick={() => act.mutate("reject")}>Reject this figure</button>
        </div>
      )}
      {open === "history" && <History id={f.id} />}
    </li>
  );
}

function Add({ cat, done }: { cat: Catalogue; done: () => void }) {
  const [d, set] = useState<Draft>(EMPTY);
  const [sym, setSym] = useState("");
  const docs = useQuery({ queryKey: [KEY, "docs", sym], enabled: !!sym, queryFn: () => apiGet<{ name: string | null; documents: Doc[] }>(`/api/world/admin/exposure/documents?symbol=${encodeURIComponent(sym)}`) });
  const check = useCheck(d);
  const save = useMutation({ mutationFn: () => apiSend("POST", "/api/world/admin/exposure", { ...body(d), symbol: sym, reason: d.reason }),
    onSuccess: () => { set({ ...EMPTY }); done(); } });
  return (
    <section className="card acct-c" aria-labelledby="wex-add-h">
      <h3 id="wex-add-h">Add a figure from a stored report</h3>
      <p className="muted">Quote the line the figure is on, exactly as the page has it. The figure waits for review like any other; it becomes a company fact only once its quote is
        found on that page and it is accepted.</p>
      <div className="wex-find">
        <Field label="NSE symbol"><input value={d.symbol} onChange={(e) => set({ ...d, symbol: e.target.value.toUpperCase() })} maxLength={30} placeholder="e.g. ASIANPAINT" /></Field>
        <button type="button" className="btn" disabled={!d.symbol.trim()} onClick={() => setSym(d.symbol.trim())}>Find its reports</button>
      </div>
      {docs.data && <p className="muted">{docs.data.name ? `${docs.data.name}: ${docs.data.documents.length} stored documents.` : "FinLit does not list this symbol."}</p>}
      {sym && docs.data?.name && <FigureFields cat={cat} d={d} set={set} withSource={docs.data.documents} />}
      {sym && docs.data?.name && <Field label="Reason (kept in the audit log)" wide><input value={d.reason} onChange={(e) => set({ ...d, reason: e.target.value })} maxLength={300} /></Field>}
      <CheckResult c={check.data} />
      {(save.error || check.error) && <div className="formerr" role="alert">{msg(save.error || check.error)}</div>}
      {save.isSuccess && <p className="muted" role="status">Added to the queue.</p>}
      {sym && docs.data?.name && (
        <div className="wex-act">
          <button type="button" className="btn" disabled={check.isPending || !d.source_doc_url} onClick={() => check.mutate()}>Check the quote</button>
          <button type="button" className="btn primary" disabled={save.isPending || !d.source_doc_url} onClick={() => save.mutate()}>Add to the queue</button>
        </div>
      )}
    </section>
  );
}

export function ExposureAdmin() {
  const qc = useQueryClient();
  const [status, setStatus] = useState<Status>("pending");
  const [typed, setTyped] = useState("");
  const [symbol, setSymbol] = useState("");
  const q = useQuery({ queryKey: [KEY, status, symbol], queryFn: () => apiGet<QueueView>(`/api/world/admin/exposure?status=${status}&symbol=${encodeURIComponent(symbol)}`), retry: false,
    placeholderData: (prev) => prev });   // the last view stays while another tab or company loads
  const done = () => qc.invalidateQueries({ queryKey: [KEY] });
  if (q.isError) return <div className="formerr">{msg(q.error)}</div>;
  if (!q.data) return <div className="skeleton wex-skel" />;
  const v = q.data, c = v.counts;
  return (
    <div className="wex">
      <section className="card acct-c">
        <h2>Company exposure</h2>
        <p className="muted">{c.pending} waiting for review, {c.verified} accepted as company facts ({v.companies} {v.companies === 1 ? "company" : "companies"}), {c.rejected} rejected, {c.superseded} replaced;
          {" "}{c.default} industry defaults from the Stress Lab's table. The Stress Lab uses a company's accepted figure before its industry's.</p>
        <ul className="wex-lines"><li>{v.labels.fact}</li><li>{v.labels.default}</li></ul>
      </section>
      <section className="card acct-c" aria-labelledby="wex-q-h">
        <h3 id="wex-q-h">The queue</h3>
        <div className="wex-bar">
          <div className="wex-tabs" role="tablist" aria-label="Which figures">
            {TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={status === k} onClick={() => setStatus(k)}>{l} ({c[k] ?? 0})</button>)}
          </div>
          <form className="wex-find" onSubmit={(e) => { e.preventDefault(); setSymbol(typed.trim().toUpperCase()); }}>
            <Field label="Company (NSE symbol)"><input value={typed} onChange={(e) => setTyped(e.target.value)} maxLength={30} /></Field>
            <button type="submit" className="btn">Show</button>
            {symbol && <button type="button" className="btn" onClick={() => { setTyped(""); setSymbol(""); }}>All companies</button>}
          </form>
        </div>
        {v.rows.length === 0
          ? <p className="wex-empty">{status === "pending" ? "Nothing is waiting for review." : "No figures here yet."} Figures arrive from the annual-report
              extraction (see “Extraction from annual reports” below) and from “Add a figure”.</p>
          : <ul className="wex-list">{v.rows.map((f) => <Item key={f.id} f={f} cat={v.catalogue} done={done} />)}</ul>}
        {v.rows.length >= v.limit && <p className="muted">The oldest {v.limit} are shown; review them to see the rest.</p>}
      </section>
      <Extraction />
      <Add cat={v.catalogue} done={done} />
      <section className="card acct-c wex-defs">
        <details>
          <summary>Industry defaults ({v.defaults.length} levels of the Stress Lab's table)</summary>
          <p className="muted">{v.labels.default} A company gets the most specific level it belongs to: its basic industry, else its industry, else its sector, else the line for all
            companies. They change only when the table changes (finlit_technicals/data/industry_exposure.json).</p>
          <ul className="wex-deflist">
            {v.defaults.map((d) => (
              <li key={d.level + d.name}><b>{d.name}</b> ({d.levelLabel}): {d.values.map((x) => `${x.label} ${x.shown}`).join("; ")}{d.note ? `. ${d.note}` : ""}</li>
            ))}
          </ul>
        </details>
      </section>
    </div>
  );
}
