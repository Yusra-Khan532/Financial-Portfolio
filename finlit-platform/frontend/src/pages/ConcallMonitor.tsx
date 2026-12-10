// Task #339 (23 Nov 2026, the team: "remove the listen feature from this and transcript feature / just give document and ai summary feature in concall"):
// each call has two actions, PPT (the investor presentation, shown in place) and AI Summary (still written from the transcript when one is filed); the
// Listen and Transcript buttons, their Has filters and their counts are gone.
// Concall Monitor (task #278): earnings calls from companies' own exchange filings. One row per call (logo, company, ticker, time) with four
// independent actions: Listen (the recording, played on the page when the company filed an audio file), Transcript (the full text, page by page), PPT
// (the investor presentation, shown in place) and AI Summary (written once from the transcript or presentation). Each row keeps its own open panel, so
// opening one never changes another. An action with nothing to open says why when pressed, never a dead click. Styles: styles/concall.css (ccm-).
// Task #306 (developer file 16, compact layout): one toolbar (Latest / Upcoming, a search box that is always there, and the Companies, Has, Quarter and
// Type dropdowns of developer file 13, each with counts worked out on the server with the other filters applied), the filters on as chips, a count line
// with Sort, the calls grouped by day, rows about 58 px high with the four actions in fixed columns (one that cannot be used is a dashed 32 px icon with
// its reason), and "Show more" that adds the next 30 (it used to ask the server for 90, beyond its cap of 60, and the list disappeared).
// Styles: styles/concall-compact.css (p4-), discovery/discover.css (dbx-).
import { AiFeedback } from "../components/AiFeedback";   // task #366
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";
import { PageHeader } from "../components/PageHeader";
import { CoLogo } from "../components/CoLogo";
import { useAuth } from "../lib/auth";
import { useDocTitle } from "../lib/title";
import { ApiError } from "../lib/api";
import { dayLabel, fileUrl, filedDay, setSummaryShown, shortDay, summaryBlocks, timeText, useCalls, useMySummaries, writeSummary,
  type Call, type CallList, type Has, type Scope, type Sort, type Summary, type Tab } from "../lib/concalls";
import { downloadSummaryPdf } from "../lib/summaryPdf";
import { PAGE_REF, pageItems } from "../lib/pageRefs";
import { Chips, Dd, Ico, OptList, Sw, type Opt } from "../discovery/Toolbar";
import { dateFormat } from "../lib/format";
import "../styles/concall.css";
import "../discovery/discover.css";
import "../styles/concall-compact.css";
import { ExtMark } from "../lib/icons";
import { capFirst } from "../lib/dots";

const SUBTITLE = "Earnings call investor presentations and AI summaries, and upcoming result meets.";   // task #339: no recordings or transcripts   // the page's search description
const HEAD_DESC = "Earnings call investor presentations, AI summaries and upcoming result meets.";   // the header's one line (founder, 22 Nov 2026)
const SCOPES: [Scope, string][] = [["all", "All companies"], ["portfolio", "My portfolio"], ["watchlist", "My watchlist"]];
const HAS: [Has, string][] = [["ppt", "Presentation"], ["summary", "AI summary possible"]];
const SORTS: [Sort, string][] = [["new", "Newest first"], ["old", "Oldest first"], ["az", "Company A–Z"]];
const NO_QUARTER = "none";
const nf = (n: number) => n.toLocaleString("en-IN");
type Panel = "ppt" | "summary";

const ICON: Record<Panel, ReactNode> = {
  ppt: <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v10H4z M12 15v4 M8 19h8 M8 12l3-3 2 2 3-3" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" /></svg>,
  summary: <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" /></svg>,
};
const LABEL: Record<Panel, string> = { ppt: "PPT", summary: "AI summary" };

function useNarrow(px = 640) {
  const [n, setN] = useState(() => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(`(max-width: ${px}px)`).matches);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(`(max-width: ${px}px)`);
    const on = () => setN(m.matches);
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, [px]);
  return n;
}

const Ext = ({ href, children }: { href: string; children: ReactNode }) => <a className="ccm-ext" href={href} target="_blank" rel="noopener noreferrer">{children}<ExtMark /></a>;
const Why = ({ text }: { text: string }) => <p className="ccm-why" role="note">{text}</p>;

function PptPanel({ c }: { c: Call }) {
  const doc = c.ppt.doc;
  const narrow = useNarrow();
  if (!doc) return <Why text={c.ppt.why || "No presentation filed."} />;
  return (
    <div>
      <p className="ccm-src">The investor presentation filed {filedDay(doc.filed)} · <Ext href={doc.link}>Open the PDF</Ext></p>
      {narrow ? <p className="ccm-why">On a phone the presentation opens in your browser's PDF viewer: use “Open the PDF”.</p>
        : <iframe className="ccm-frame" src={fileUrl(doc.link)} title={`Investor presentation of ${c.name}`} loading="lazy" />}
    </div>);
}

/** Task #552: Hide / Show summary are small outlined buttons with a chevron, never an underlined link. */
const TGL = "ui-btn ui-btn--secondary ui-btn--sm ccm-tgl";
const Chev = ({ up = false }: { up?: boolean }) => <svg className={"ccm-chev" + (up ? " up" : "")} viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>;
const Redo = () => <svg className="ccm-redo-i" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.34-5.66M20 4v4.5h-4.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>;

function SummaryPanel({ c, mine = false, onHide }: { c: Call; mine?: boolean; onHide?: () => void }) {
  const { user, plan } = useAuth();
  const [state, setState] = useState<{ s?: Summary; err?: string; again?: boolean; busy?: boolean }>({});
  const [pdf, setPdf] = useState<"" | "busy" | "failed">("");
  const asked = useRef(false);
  const link = c.summary.link;
  const allowed = !!user && plan !== "basic";
  const qc = useQueryClient();
  const [redo, setRedo] = useState<"" | "ask" | "busy" | string>("");   // task #510: "Write it again" (the member is not satisfied)
  const ask = useCallback((l: string) => {
    setState({ busy: true });
    // Task #466: a refusal that is final (no plan, no summaries left, a scan with no text) is not offered again; a failure of the moment is.
    writeSummary(l).then((s) => { setState({ s }); qc.invalidateQueries({ queryKey: ["concall-my-summaries"] }); },   // task #510: now one of the member's summaries
      (e: ApiError) => setState({ err: e.body?.detail || e.message, again: !(e.status === 403 || e.status === 404 || e.status === 422 || e.status === 429) }));
  }, [qc]);
  const writeAgain = (l: string) => {
    setRedo("busy");
    // the stored summary stays on screen while the new one is written; if it cannot be written, it stays and nothing is used
    writeSummary(l, true).then((s) => { setState({ s }); setRedo(""); }, (e: ApiError) => setRedo(e.body?.detail || e.message));
  };
  useEffect(() => {
    if (!link || !allowed || asked.current) return;
    asked.current = true;
    ask(link);
  }, [link, allowed, ask]);
  if (!link) return <Why text={c.summary.why || "Nothing to summarise yet."} />;
  if (!user) return <p className="ccm-why">AI summaries are for signed-in members on a paid plan. <Link to="/login">Sign in</Link></p>;
  if (!allowed) return <p className="ccm-why">AI summaries are part of the paid plans (10 a month). <Link to="/plans">See the plans</Link></p>;
  if (state.busy) return <p className="ccm-why">{mine ? "Opening your saved summary…" : `Writing the summary from the ${c.summary.source}…`}</p>;
  if (state.err) return (
    <p className="ccm-why" role="note">{state.err}
      {state.again ? <> <button type="button" className="ccm-link" onClick={() => ask(link)}>Try again</button></> : null}
      {" · "}<Ext href={link}>Open the {c.summary.source === "transcript" ? "transcript" : "presentation"} PDF</Ext></p>);
  const s = state.s;
  if (!s) return null;
  const download = () => {
    setPdf("busy");
    downloadSummaryPdf({ text: s.text, company: c.name, symbol: c.symbol, kind: c.kind, quarter: c.quarter, callDate: c.date ? shortDay(c.date) : null,
      source: s.source, written: s.written ? new Date(s.written) : new Date(), disclaimer: s.disclaimer })
      .then(() => setPdf(""), () => setPdf("failed"));
  };
  return (
    <div className="ccm-sum">
      {onHide && <div className="ccm-sumbar"><span>{s.cached || mine ? "Your saved AI summary" : "Your AI summary"}</span>
        <button type="button" className={TGL} aria-expanded="true" onClick={onHide}>Hide summary <Chev up /></button></div>}
      {summaryBlocks(s.text).map((b, i) => "h" in b ? (b.sub ? <h5 key={i}>{b.h}</h5> : <h4 key={i}>{b.h}</h4>)
        : <p key={i} className="ccm-li" dangerouslySetInnerHTML={{ __html: pageRefs(bold(b.li)) }} />)}
      <div className="ccm-dl">
        <button type="button" className="btn primary ccm-dl-btn" disabled={pdf === "busy"} onClick={download}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11m0 0l-4.5-4.5M12 15l4.5-4.5M5 19h14" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
          {pdf === "busy" ? "Preparing the PDF…" : "Download AI summary"}</button>
        <span className="ccm-dl-note">{pdf === "failed" ? "The PDF could not be made just now; try again." : "PDF · The whole summary with its page references"}</span>
      </div>
      {/* Task #552: "Not satisfied with it?" is its own clear row right under the download, with a real button (it was 12px faint text with an underlined link) */}
      {link && <div className={"ccm-redo" + (redo === "ask" ? " is-ask" : "")} role="group" aria-label="Write this summary again">{redo === "busy" ? <span className="ccm-redo-q" role="status">Writing a new summary…</span>
        : redo === "ask" ? <><span className="ccm-redo-q">A new summary uses one of your {s.limit} this month ({s.left} left) and replaces this one.</span>
            <span className="ccm-redo-acts"><button type="button" className="ui-btn ui-btn--primary ui-btn--sm ccm-rb" onClick={() => writeAgain(link)}><Redo />Write it again</button>
              <button type="button" className="ui-btn ui-btn--secondary ui-btn--sm ccm-rb" onClick={() => setRedo("")}>Keep this one</button></span></>
        : redo ? <span className="ccm-redo-q" role="note">{redo}</span>
        : <><span className="ccm-redo-q">Not satisfied with it?</span><button type="button" className="ui-btn ui-btn--secondary ui-btn--sm ccm-rb" onClick={() => setRedo("ask")}><Redo />Write it again</button></>}</div>}
      <p className="ccm-src">Written by FinLit AI from the {s.source === "transcript" ? "call's transcript" : "investor presentation (no transcript filed yet)"}
        {s.rewritten ? " · Rewritten in the new, fuller form; none of your summaries was used"
          : s.again ? ` · Written again at your request · ${capFirst(s.used)} of ${s.limit} AI summaries used this month`
          : s.cached ? " · Opened free (written earlier)" : ` · ${capFirst(s.used)} of ${s.limit} AI summaries used this month`}</p>
      <p className="ccm-disc">{s.disclaimer}</p>
      {link && <AiFeedback surface="concall_summary" refKey={link} text={s.text} label="this summary" />}
    </div>);
}

/** Task #432: a point's page reference as small chips, one per page (the text is already escaped): "(p. 5)", "(pp. 5, 7)" and, since the rework of
 *  29 Nov 2026, "(p. 5, p. 10)" and "(p. 10 and p. 47)" too (the founder saw those as plain text). */
export function pageRefs(html: string) {
  return html.replace(PAGE_REF, (_m, inner: string) => pageItems(inner).map((t) => `<span class="ccm-pg">${t}</span>`).join(""));
}

/** **word** -> <b>word</b>, the rest escaped. */
function bold(t: string) {
  const esc = t.replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]!);
  return esc.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
}

const has = (c: Call, p: Panel) => p === "ppt" ? !!c.ppt.doc : !!c.summary.link;

const whyOf = (c: Call, p: Panel) => (p === "summary" ? c.summary.why : c.ppt.why) || undefined;

/** One call, one row. Its open panel is its own state: opening one row never changes another, and the row does not move. `az`: the list is sorted by
 *  company, so the row shows its date (there are no day headings then). */
export function CallCard({ c, az = false }: { c: Call; az?: boolean }) {
  const [open, setOpen] = useState<Panel | null>(null);
  // Task #510: a call whose AI summary the member already has opens with it shown (or hidden, as they left it) on every login; never written again
  const { user, plan } = useAuth();
  const mineMap = useMySummaries(!!user && plan !== "basic");
  const link = c.summary.link;
  const mine = link ? mineMap.get(link) : undefined;
  const seeded = useRef(false);
  useEffect(() => { if (mine !== undefined && !seeded.current) { seeded.current = true; if (mine) setOpen((o) => o ?? "summary"); } }, [mine]);
  const showSummary = (on: boolean) => {
    setOpen(on ? "summary" : null);
    if (link && mine !== undefined) void setSummaryShown(link, on).catch(() => {});   // kept with the account; the page works on if it fails
  };
  const id = `ccm-${c.id.replace(/[^A-Za-z0-9]/g, "-")}`;
  const time = timeText(c.timeLabel);
  return (
    <article className={"ccm-card p4-cc" + (c.upcoming ? " is-up" : "") + (open ? " is-open" : "")} aria-labelledby={`${id}-n`}>
      <div className="p4-cr">
        <div className="ccm-co">
          <CoLogo symbol={c.symbol} name={c.name} size={34} />
          <div className="ccm-names">
            <Link id={`${id}-n`} className="ccm-name" to={`/stocks/${encodeURIComponent(c.symbol)}`}>{c.name}</Link>
            <span className="ccm-tick">{c.symbol}<span className="ccm-kind"> · {c.kind}{c.quarter ? ` · ${capFirst(c.quarter)}` : ""}</span>
              {c.mine === "portfolio" ? <span className="p4-tag pf">Portfolio</span> : c.mine === "watchlist" ? <span className="p4-tag wl">Watchlist</span> : null}</span>
          </div>
        </div>
        <div className={"p4-when" + (time ? "" : " none")}>
          {az ? <b title={c.dateNote || undefined}>{shortDay(c.date) || "Date not stated"}</b> : null}
          {/* task #542 item 32: no time on the filings reads as a dash, with the reason in its tooltip and for screen readers (not repeated on every row) */}
          {time ? <span title="IST, as the company's letter states it">{time} IST</span>
            : <span className="ccm-nt" title={c.timeNote || "Time not stated in the filings"}><span aria-hidden="true">—</span><span className="sr">{c.timeNote || "Time not stated in the filings"}</span></span>}
          {c.upcoming ? <i className="ccm-up">Upcoming</i> : null}
        </div>
        <div className="p4-acts" role="group" aria-label={`${c.name}: presentation, AI summary`}>
          {(Object.keys(LABEL) as Panel[]).map((p) => {
            const ok = has(c, p);
            return (
              <button key={p} type="button" className={"p4-ab p4-ab-" + p + (ok ? "" : " off") + (open === p ? " on" : "")} aria-expanded={open === p} aria-controls={`${id}-p`}
                aria-disabled={!ok} aria-label={ok ? undefined : `${LABEL[p]}: ${whyOf(c, p) || "not available"}`} title={ok ? undefined : whyOf(c, p)}
                onClick={() => (p === "summary" ? showSummary(open !== "summary") : setOpen(open === p ? null : p))}>{ICON[p]}<span>{LABEL[p]}</span></button>);
          })}
        </div>
      </div>
      {c.dateNote && !c.date ? <p className="ccm-note">{c.dateNote}</p> : null}
      {open ? (
        <div className="ccm-panel" id={`${id}-p`} role="region" aria-label={`${LABEL[open]}: ${c.name}`}>
          {open === "ppt" ? <PptPanel c={c} /> : <SummaryPanel c={c} mine={mine !== undefined} onHide={() => showSummary(false)} />}
        </div>) : mine !== undefined ? (
        <div className="ccm-sumbar is-hidden"><span>Your AI summary is saved</span>
          <button type="button" className={TGL} aria-expanded="false" aria-controls={`${id}-p`} onClick={() => showSummary(true)}>Show summary <Chev /></button></div>) : null}
    </article>
  );
}

/** The calls in order, grouped by day (one heading per day, with how many calls that day has over the whole filtered list). */
function Days({ items, days, az }: { items: Call[]; days: Record<string, number>; az: boolean }) {
  if (az) return <section className="p4-day" aria-label="Calls by company"><div className="p4-cl">{items.map((c) => <CallCard key={c.id} c={c} az />)}</div></section>;
  const groups: { d: string | null; r: Call[] }[] = [];
  for (const c of items) { const g = groups[groups.length - 1]; if (g && g.d === c.date) g.r.push(c); else groups.push({ d: c.date, r: [c] }); }
  return <>{groups.map((g, i) => {
    const n = days[g.d || ""] ?? g.r.length, label = dayLabel(g.d);
    return <section key={(g.d || "none") + i} className="p4-day" aria-label={label}>
      <h3 className="p4-dh">{label}<span>{nf(n)} {n === 1 ? "call" : "calls"}</span></h3>
      <div className="p4-cl">{g.r.map((c) => <CallCard key={c.id} c={c} />)}</div></section>;
  })}</>;
}

export function ConcallMonitorPage() {
  useDocTitle("Concall monitor", SUBTITLE);
  const { user } = useAuth();
  const [sp, setSp] = useSearchParams();
  const scope = (SCOPES.some(([k]) => k === sp.get("scope")) ? sp.get("scope") : "all") as Scope;
  const tab: Tab = sp.get("tab") === "upcoming" ? "upcoming" : "latest";
  const hasOn = useMemo(() => (sp.get("has") || "").split(",").filter((h): h is Has => HAS.some(([k]) => k === h)), [sp]);
  const quarter = sp.get("quarter") || "", kind = sp.get("kind") || "";
  const sort = (SORTS.some(([k]) => k === sp.get("sort")) ? sp.get("sort") : "new") as Sort;
  const [typed, setTyped] = useState(sp.get("q") || "");
  const [q, setQ] = useState(typed);
  const set = (patch: Record<string, string | null>) => {
    const n = new URLSearchParams(sp);
    for (const [k, v] of Object.entries(patch)) { if (v) n.set(k, v); else n.delete(k); }
    setSp(n, { replace: true });
  };
  const first = useRef(true);
  useEffect(() => {
    if (first.current) { first.current = false; return; }
    const t = setTimeout(() => { setQ(typed); set({ q: typed.trim() || null }); }, 250);
    return () => clearTimeout(t);
  }, [typed]); // eslint-disable-line react-hooks/exhaustive-deps
  const r = useCalls({ scope, tab, q, has: hasOn, quarter, kind, sort });
  const pages = r.data?.pages ?? [];
  const d: CallList | undefined = pages[0];
  const items = useMemo(() => { const seen = new Set<string>(); return pages.flatMap((p) => p.items).filter((c) => !seen.has(c.id) && !!seen.add(c.id)); }, [pages]);
  const f = d?.facets;
  const toggleHas = (h: Has, on: boolean) => { const n = on ? [...hasOn, h] : hasOn.filter((x) => x !== h); set({ has: n.length ? HAS.map(([k]) => k).filter((k) => n.includes(k)).join(",") : null }); };
  const scopeItems: Opt[] = SCOPES.map(([v, t]) => ({ v, t, c: f ? f.scope[v] : null, sel: scope === v, all: v === "all" }));
  const quarterItems: Opt[] = [{ v: "", t: "Any quarter", sel: !quarter, all: true },
    ...(f?.quarter ?? []).map((x) => ({ v: x.v, t: x.v === NO_QUARTER ? "Not stated in the filing" : x.v, c: x.n, sel: quarter === x.v }))];
  const kindItems: Opt[] = [{ v: "", t: "Any type", sel: !kind, all: true }, ...(f?.kind ?? []).map((x) => ({ v: x.v, t: x.v, c: x.n, sel: kind === x.v }))];
  const chips: [string, string][] = [];
  if (scope !== "all") chips.push(["scope", SCOPES.find(([k]) => k === scope)![1]]);
  for (const h of hasOn) chips.push(["has:" + h, "Has " + HAS.find(([k]) => k === h)![1].toLowerCase()]);
  if (quarter) chips.push(["quarter", quarter === NO_QUARTER ? "Quarter not stated" : quarter]);
  if (kind) chips.push(["kind", kind]);
  if (q.trim()) chips.push(["q", `“${q.trim()}”`]);
  const unset = (k: string) => {
    if (k === "all") { setTyped(""); setQ(""); set({ scope: null, has: null, quarter: null, kind: null, q: null }); return; }
    if (k.startsWith("has:")) { toggleHas(k.slice(4) as Has, false); return; }
    if (k === "q") { setTyped(""); setQ(""); }
    set({ [k]: null });
  };
  const filtered = chips.length > 0;
  const total = d?.total ?? 0, shown = items.length;
  const have = d?.have;
  return (
    <div className="page ccm p4 ui-page">
      <PageHeader title="Concall monitor" description={HEAD_DESC} art="calendar" links={["/results", "/news"]} learn={false} />
      <div className="p4-tools">
        <div className="ccm-seg" role="tablist" aria-label="Latest or upcoming calls">
          {(["latest", "upcoming"] as Tab[]).map((k) => <button key={k} type="button" role="tab" aria-selected={tab === k} className={tab === k ? "is-on" : ""} onClick={() => set({ tab: k === "latest" ? null : k })}>
            {k === "latest" ? "Latest" : "Upcoming"}{d ? <em>{nf(d.counts[k])}</em> : null}</button>)}
        </div>
        <label className="dbx-q">{Ico.search}<input type="search" placeholder="Search a company or symbol" aria-label="Search a company" value={typed} autoComplete="off"
          onChange={(e) => setTyped(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setTyped(""); }} /></label>
        <div className="dbx-dds">
          <Dd label="Companies" value={scope !== "all" ? SCOPES.find(([k]) => k === scope)![1] : ""} icon={Ico.star} title="Which companies">
            {(close) => <><OptList title="Which companies" items={scopeItems} onPick={(v) => { set({ scope: v === "all" ? null : v }); close(); }} />
              {!user ? <p className="dbx-pn">Sign in to see the calls of the companies in your portfolio and watchlists.</p> : null}</>}
          </Dd>
          <Dd label="Has" badge={hasOn.length || null} icon={Ico.tune} title="Calls that have">
            {() => <>{HAS.map(([k, t]) => { const on = hasOn.includes(k), n = f ? f.has[k] : null;
              return <Sw key={k} label={t} on={on} n={n} disabled={!on && n === 0} onChange={(v) => toggleHas(k, v)} />; })}
              <p className="dbx-pn">Presentation: the deck the company filed with NSE. AI summary: written from the call's transcript or presentation once one is filed.</p></>}
          </Dd>
          <Dd label="Quarter" value={quarter ? (quarter === NO_QUARTER ? "Not stated" : quarter) : ""} title="Quarter">
            {(close) => <OptList title="Quarter" items={quarterItems} onPick={(v) => { set({ quarter: v || null }); close(); }} />}
          </Dd>
          <Dd label="Type" value={kind} title="Type of call">
            {(close) => <OptList title="Type of call" items={kindItems} onPick={(v) => { set({ kind: v || null }); close(); }} />}
          </Dd>
        </div>
      </div>
      <Chips chips={chips} unset={unset} />
      {d && !d.signIn && total ? (
        <div className="dbx-rbar p4-rbar">
          <span className="dbx-cnt"><b>{nf(total)}</b> {tab === "upcoming" ? (total === 1 ? "upcoming call" : "upcoming calls") : (total === 1 ? "call" : "calls")}{filtered ? " match" : ""}
            {shown < total ? ` · Showing the ${sort === "new" ? (tab === "upcoming" ? "soonest" : "newest") : sort === "old" ? (tab === "upcoming" ? "furthest" : "oldest") : "first"} ${nf(shown)}` : ""}
            {have ? <span className="p4-have">{nf(have.ppt)} {have.ppt === 1 ? "presentation" : "presentations"} · {capFirst(nf(have.summary))} with an AI summary possible</span> : null}</span>
          <div className="p4-sort"><span className="dbx-sl">Sort</span>
            <Dd label={SORTS.find(([k]) => k === sort)![1]} title="Sort by" right>
              {(close) => <OptList title="Sort by" items={SORTS.map(([v, t]) => ({ v, t, sel: sort === v }))} onPick={(v) => { set({ sort: v === "new" ? null : v }); close(); }} />}
            </Dd></div>
        </div>) : null}
      {r.isPending ? <p className="ccm-empty">Loading the calls…</p>
        : r.isError && !d ? <p className="ccm-empty">The calls could not be loaded just now ({r.error.message}). <button className="ccm-link" onClick={() => r.refetch()}>Try again</button></p>
        : d && d.signIn ? <p className="ccm-empty">{d.scopeNote} <Link to="/login">Sign in</Link></p>
        : d && !items.length ? <p className="ccm-empty">{d.scopeNote || (q.trim() ? `No ${tab} call matches “${q.trim()}”.` : filtered ? "No call matches these filters." : tab === "upcoming"
            ? "No earnings call is scheduled in the filings yet. Companies announce a call a few days before it; it appears here once the schedule is filed."
            : "No calls in the filings of the last four months.")}</p>
        : d ? (
          <>
            <Days items={items} days={d.days || {}} az={sort === "az"} />
            {r.hasNextPage ? <button className="ccm-more" onClick={() => r.fetchNextPage()} disabled={r.isFetchingNextPage}>{r.isFetchingNextPage ? "Loading…" : `Show more (${nf(total - shown)} left)`}</button> : null}
            {r.isFetchNextPageError ? <p className="ccm-why" role="alert">The next calls could not be loaded just now. The ones above stay; press Show more again.</p> : null}
          </>) : null}
      {d ? <p className="ccm-foot">Source: {d.source}{d.readAt ? `, read ${dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(d.readAt))}` : ""}. Dates and times are as the companies' letters state them (IST). {d.disclaimer}</p> : null}
    </div>
  );
}
