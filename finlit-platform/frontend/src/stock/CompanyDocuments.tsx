// 25 Dec 2026 (founder: "our news & filing section, we have to show it like screener since the user are used to it"): the section was a pointer to another
// page. It is now four columns side by side: Announcements (Recent, Important, Search, All), Annual reports, Credit ratings and Concalls (transcript,
// AI summary, presentation, recording). Every row opens the company's own filing. A button with nothing behind it is shown faded with the reason, so a
// reader never wonders whether it is missing here or was never filed. Describes what was filed; nothing advises.
import { listGaps } from "../lib/changeWords";
import { useMedia } from "../components/header/shared";
import { useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError, type Events } from "../lib/api";
import type { FeedItem } from "../lib/feed";
import type { Call } from "../lib/concalls";
import { cleanTitle, dayMon } from "../lib/filings";
import { timelineHref } from "../lib/timeline";
import { Icon, ExtMark } from "../lib/icons";
import { toDeckCall } from "../concallMonitor/calls";
import { AiSummaryBox } from "../concallMonitor/AiSummary";
import "../concallMonitor/deckwall.css";

export type DocRow = { key: string; title: string; line: string | null; date: string; time?: string | null; link: string | null; category: string; important: boolean; rating: boolean; /** the server's own line, for the rating */ raw: string | null };
export type AnnualReport = { fy: number; link: string; filed: string | null; pages?: number | null };
/** GET /api/stocks/{symbol}/documents (new, 25 Dec 2026): the annual reports and the older calls the server keeps in doc_history. */
export type CompanyDocs = { annual: AnnualReport[]; calls: { fy: number; quarter: number; transcript?: string | null; ppt?: string | null; date?: string | null }[]; exchangePage?: string | null };

/** Filings an owner of the share would want to know about: results, dividends and other corporate actions, orders, deals, ratings, a change at the top,
 *  money raised, action by a regulator. Staff share options, newspaper copies and certificates are not. */
const IMPORTANT = /financial result|outcome of board|^dividend|bonus|split|buyback|rights|bagging|awarding|order\(s\)|acquisition|joint venture|tie up|credit rating|fund raising|qualified inst|preferential|change in (director|management)|resignation|restructuring|scheme of|sale or disposal|orders passed|press release|investor presentation|default|insolvency/i;
const ROUTINE = /esop|esos|esps|newspaper|certificate under|trading window|duplicate share|loss of share/i;
const safe = (l: string | null | undefined) => (l && /^https?:\/\//.test(l) ? l : null);
const cap = (t: string) => (t ? t[0].toUpperCase() + t.slice(1) : t);

export function docRows(feed: FeedItem[], e?: Events): DocRow[] {
  const out = new Map<string, DocRow>();
  const row = (key: string, title: string, line: string | null, kind: string | null, date: string, link: string | null, cat: string, time?: string | null): DocRow => {
    const t = subjectOf(title), h = heading(cat, kind, t);
    const l = line ? subjectOf(line, title.length >= 145 && title.trim().endsWith(line.trim().slice(-20))).replace(/^press release\s*[-–:]\s*/i, "") : null;
    const rest = [l, t].filter((x) => !x || !LETTERHEAD.test(x)).find((x) => x && !sameWords(x, h) && !sameWords(x, cat)) ?? null;
    return { key, title: h.replace(/(?<!\b(?:Ltd|Inc|Co|Corp|No|Pvt))\.$/i, ""), line: rest && /^credit rating:/i.test(rest) ? rest.replace(/\b([A-D]{1,3}\d?)-(?=,|$)/, "$1\u2212").replace(/ (?=[A-D]{1,3}\d?[\u2212+]?(,|$))/, "\u00a0") : rest && listGaps(rest), date, time: time ?? null, link: safe(link), category: cat, important: IMPORTANT.test(cat) && !ROUTINE.test(cat + " " + t), rating: /credit rating/i.test(cat), raw: line };
  };
  const add = (r: DocRow) => { const k = r.link ?? r.date + r.title, had = out.get(k); if (!had) out.set(k, r); else if (!had.time && r.time) had.time = r.time; };
  for (const i of feed) add(row(String(i.id), i.title, i.line ?? null, i.lineKind ?? null, i.date, i.link, i.category || "Update"));
  for (const a of e?.announcements ?? []) add(row(a.date + a.description.slice(0, 40), a.description, null, null, a.date, a.link, a.category || "Update", a.time));
  // the same letter filed twice on one day is one row
  const seen = new Set<string>(), one = [...out.values()].filter((r) => { const k = r.date + "|" + plain(r.title + (r.line ?? "")); if (seen.has(k)) return false; seen.add(k); return true; });
  return one.sort((a, b) => b.date.slice(0, 10).localeCompare(a.date.slice(0, 10)) || (b.time ?? "").localeCompare(a.time ?? ""));
}
const LETTERHEAD = /\b(Limited|Ltd\.?)\b.{0,60}\b(House|Plot No|Tower|Floor|Road|Marg|Building|Regd|Registered Office|CIN)\b/i;
const plain = (t: string) => t.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
/** Two lines that say the same thing (one may be the other cut short). */
const sameWords = (a: string, b: string) => { const x = plain(a), y = plain(b.replace(/…$/, "")); return !x || x === y || (y.length > 24 && x.startsWith(y)) || (x.length > 24 && y.startsWith(x)) || /^credit rating( revision| new)?$/.test(x); };
/** The filing's own subject, without "<Company> Limited has informed the Exchange that …" and the category in front. */
export function subjectOf(text: string, short = false): string {
  // the server keeps the first 150 or so letters of a long subject: end it at a whole word, with "…"
  const cut = (short || text.length >= 145) && !/[.!?)"”]$/.test(text.trim());
  let t = cleanTitle(cut ? text.trim().replace(/\s+\S*$/, "") + "…" : text).replace(/\b(\d{5,})(?=\s+(?:options|equity|shares|units))/gi, (n) => Number(n).toLocaleString("en-IN")).replace(/^(general )?updates?\s*:\s*/i, "").replace(/^[\w'’&.()\- ]{2,70}?\b(?:Limited|Ltd\.?)\s+has\s+(?:informed|intimated|filed|submitted)\s+(?:to\s+)?(?:with\s+)?(?:the\s+)?(?:Exchanges?\s*)?(?:that|about|regarding)?\s*/i, "");
  t = t.replace(/'{2,}/g, "'").replace(/\b([B-HJ-Z]) ([a-z]{4,})/g, "$1$2").replace(/^the\s+/i, "").replace(/\s+/g, " ").replace(/([a-z]) s (?=[a-z])/g, "$1's ").replace(/[\s,;:(\-–]+\S{0,2}…$/, "…").trim();
  return cap(t);
}
const KIND: Record<string, string> = { "Order win": "Order received", "Investor meet": "Analyst or investor meeting", "Exchange query": "Question from the exchange", ESOP: "Shares given to staff", "Board outcome": "Board meeting outcome", "Management change": "Change in management" };
/** The row's name in plain words: what kind of filing it is; an "Update" takes the filing's own subject. */
export function heading(cat: string, kind: string | null, t: string): string {
  const c = cat.replace(/\s+/g, " ").trim(), k = kind && !/^update$/i.test(kind) ? kind : null;
  if (/financial results?/i.test(t) && !/intimation|scheduled|advertis|newspaper/i.test(t + c)) return "Financial results";
  if (/credit rating/i.test(c)) return "Credit rating";
  if (k) return KIND[k] ?? cap(k);
  if (/analysts|con\. ?call/i.test(c)) return /transcript/i.test(t) ? "Call transcript" : /record/i.test(t) ? "Call recording" : /presentation/i.test(t) ? "Investor presentation" : "Analyst or investor meeting";
  if (/^(general )?updates?$/i.test(c)) return t.length > 78 ? t.slice(0, t.lastIndexOf(" ", 78)).replace(/[,;:.\s]+$/, "") + "…" : t || "Update";
  return cap(c.replace(/\(s\)/g, "s").replace(/(Bagging\/Receiving|Awarding) of orders\/contracts/i, "Order received").replace(/ESOP\/ESOS\/ESPS/i, "Shares given to staff").replace(/^Outcome of Board Meeting$/i, "Board meeting outcome"));
}

/** The rating as the agency wrote it: "CARE AA−, upgraded" from "Credit rating: CARE AA-, upgraded". Null when the line is not a rating (a letter's first words). */
export function ratingOf(line: string | null): { agency: string; grade: string; action: string | null } | null {
  const m = /^credit rating:\s*(CRISIL|ICRA|CARE|India Ratings|Ind-?Ra|Brickwork|Acuite|Infomerics|Fitch|Moody'?s|S&P)\s+(?:(?:CRISIL|ICRA|CARE|IND)\s+)?((?:[A-D]{1,3}|A[1-4]|Baa?[1-3]|Aa[1-3]a?)[+−-]?)(?:,\s*(\w+))?$/i.exec(line ?? "");
  if (!m || (m[2].length === 1 && m[2] === m[2].toLowerCase())) return null;
  return { agency: m[1], grade: m[2].replace("-", "−"), action: m[3] ? m[3].toLowerCase() : null };
}

const Row = ({ r, sub }: { r: DocRow; sub?: ReactNode }) => (
  <li className="cdx-r">{r.link ? <a href={r.link} target="_blank" rel="noopener noreferrer">{r.title}<ExtMark /></a> : <b>{r.title}</b>}
    <p><time dateTime={r.date}>{dayMon(r.date)}</time>{sub ?? (r.line ? <> · {r.line}</> : null)}</p></li>);
function More({ n, all, onClick }: { n: number; all: boolean; onClick: () => void }) { return n > 0 || all ? <button type="button" className="cdx-more" aria-expanded={all} onClick={onClick}>{all ? "Show fewer" : `Show ${n} more`}</button> : null; }
const Col = ({ title, children, tools, id }: { title: string; children: ReactNode; tools?: ReactNode; id: string }) => <section className={"cdx-c cdx-" + id} aria-label={title}><div className="cdx-h"><h3>{title}</h3>{tools}</div>{children}</section>;

function Announcements({ rows, symbol, loading, first }: { first: number; rows: DocRow[]; symbol: string; loading: boolean }) {
  const [view, setView] = useState<"recent" | "important" | "search">("recent"), [q, setQ] = useState(""), [all, setAll] = useState(false);
  const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const list = view === "important" ? rows.filter((r) => r.important) : view === "search" && words.length ? rows.filter((r) => words.every((w) => `${r.title} ${r.line ?? ""} ${r.category} ${dayMon(r.date)}`.toLowerCase().includes(w))) : rows;
  const FIRST = first, shown = all ? list : list.slice(0, FIRST);
  const tab = (k: typeof view, t: string) => <button type="button" aria-pressed={view === k} onClick={() => { setView(k); setAll(false); }}>{t}</button>;
  return (
    <Col id="ann" title="Announcements" tools={<div className="cdx-tabs"><div className="seg" role="group" aria-label="Which announcements">{tab("recent", "Recent")}{tab("important", "Important")}<button type="button" className="cdx-s" aria-pressed={view === "search"} aria-label="Search these filings" title="Search these filings" onClick={() => { setView((v) => (v === "search" ? "recent" : "search")); setAll(false); }}><Icon name="search" inline /></button></div></div>}>
      {view === "search" && <input className="cdx-q" type="search" autoFocus value={q} onChange={(e) => { setQ(e.target.value); setAll(false); }} placeholder="Search these filings: order, dividend, rating…" aria-label="Search this company's filings" />}
      {loading && !rows.length ? <div className="skeleton" style={{ height: 220 }} />
        : !list.length ? <p className="cdx-none">{view === "search" && words.length ? <>No filing here has “{q.trim()}” in it. <Link to={timelineHref(symbol)}>Look in all filings</Link></> : view === "important" ? "No important filing in the last few months." : "No filings held for this company yet."}</p>
        : <ul className="cdx-l">{shown.map((r) => <Row key={r.key} r={r} />)}</ul>}
      {list.length > FIRST && <More n={list.length - shown.length} all={all} onClick={() => setAll((a) => !a)} />}
      <Link className="cdx-more" to={timelineHref(symbol)}>All filings<span aria-hidden="true"> ↗</span></Link>
    </Col>);
}

function Annual({ d, symbol }: { d?: CompanyDocs | null; symbol: string }) {
  const [all, setAll] = useState(false), rows = d?.annual ?? [], FIRST = 6, bse = /^\d+$/.test(symbol);
  const page = bse ? `https://www.bseindia.com/corporates/HistoricalAnnualreport.aspx?scripcode=${symbol}` : `https://www.nseindia.com/companies-listing/corporate-filings-annual-reports?symbol=${encodeURIComponent(symbol)}&tabIndex=equity`;
  return (
    <Col id="ar" title="Annual reports">
      {rows.length ? <ul className="cdx-l">{(all ? rows : rows.slice(0, FIRST)).map((r) => <li className="cdx-r" key={r.fy + r.link}><a href={r.link} target="_blank" rel="noopener noreferrer">Financial year {r.fy}<ExtMark /></a><p>{r.filed ? <>Filed <time dateTime={r.filed}>{dayMon(r.filed)}</time></> : "From the company's site"}{r.pages ? ` · ${r.pages} pages` : ""}</p></li>)}</ul>
        : <p className="cdx-none">No annual report is stored here yet.</p>}
      {rows.length > FIRST ? <More n={rows.length - FIRST} all={all} onClick={() => setAll((a) => !a)} /> : null}
      <a className="cdx-more" href={page} target="_blank" rel="noopener noreferrer">{rows.length ? "Older years" : "See them"} on {bse ? "BSE" : "NSE"}<ExtMark /></a>
    </Col>);
}

function Ratings({ rows, first }: { rows: DocRow[]; first: number }) {
  const [all, setAll] = useState(false), list = rows.filter((r) => r.rating), FIRST = first;
  return (
    <Col id="cr" title="Credit ratings">
      {list.length ? <ul className="cdx-l">{(all ? list : list.slice(0, FIRST)).map((r) => { const g = ratingOf(r.raw); return (
        <Row key={r.key} r={{ ...r, title: g ? `${g.agency} ${g.grade}` : "Rating update" }} sub={g?.action ? <> · {cap(g.action)}</> : <></>} />); })}</ul>
        : <p className="cdx-none">No credit rating letter in the filings held here. Companies with little or no borrowing often have none.</p>}
      {list.length > FIRST ? <More n={list.length - FIRST} all={all} onClick={() => setAll((a) => !a)} /> : null}
    </Col>);
}

const QTR = /^Q([1-4]) FY(\d{2})$/;
type CallRow = { id: string; label: string; date: string | null; call: Call | null; transcript: string | null; ppt: string | null; rec: string | null; why: { t: string; p: string; r: string; a: string } };
export function callRows(calls: Call[], d?: CompanyDocs | null): CallRow[] {
  const mon = (iso: string | null) => (iso ? dayMon(iso).replace(/^\d+ /, "") : "Date not stated");
  const out: CallRow[] = calls.map((c) => ({ id: c.id, label: mon(c.date), date: c.date, call: c, transcript: safe(c.transcript?.doc?.link), ppt: safe(c.ppt?.doc?.link), rec: safe(c.listen?.audio) ?? safe(c.listen?.page) ?? null,
    why: { t: c.transcript?.why ?? "No transcript filed for this call.", p: c.ppt?.why ?? "No presentation filed with this call.", r: c.listen?.why ?? "No recording filed for this call.", a: c.summary?.why && !/stored on FinLit yet/.test(c.summary.why) ? c.summary.why : "Nothing filed yet that a summary can be written from." } }));
  const have = new Set(calls.map((c) => c.quarter).filter(Boolean));
  for (const x of d?.calls ?? []) { const q = `Q${x.quarter} FY${String(x.fy).slice(-2)}`; if (!have.has(q) && QTR.test(q)) out.push({ id: q, label: x.date ? mon(x.date) : q, date: x.date ?? null, call: null, transcript: safe(x.transcript), ppt: safe(x.ppt), rec: null, why: { t: "No transcript filed for this call.", p: "No presentation filed with this call.", r: "No recording is kept for older calls.", a: "Open the transcript: summaries are written for the latest calls." } }); }
  // 25 Dec 2026: one results call can be listed under two dates (the notice and the call); it is one row, with the documents of both
  const byQ = new Map<string, CallRow>(), one: CallRow[] = [], docs = (r: CallRow) => [r.transcript, r.ppt, r.rec].filter(Boolean).length;
  for (const r of [...out].sort((a, b) => docs(b) - docs(a) || (b.date ?? "").localeCompare(a.date ?? ""))) {
    const q = r.call?.quarter && r.call.kind === "Earnings call" ? r.call.quarter : null, h = q ? byQ.get(q) : undefined;
    if (h) { h.transcript ??= r.transcript; h.ppt ??= r.ppt; h.rec ??= r.rec; continue; }
    if (q) byQ.set(q, r);
    one.push(r);
  }
  return one.sort((a, b) => (b.date ?? "").localeCompare(a.date ?? ""));
}
function Concalls({ calls, d, loading, symbol }: { calls: Call[]; d?: CompanyDocs | null; loading: boolean; symbol: string }) {
  const bse = /^\d+$/.test(symbol);
  const [all, setAll] = useState(false), [ai, setAi] = useState<string | null>(null), rows = callRows(calls, d), FIRST = 6;
  const Btn = ({ href, t, why, full }: { href: string | null; t: string; why: string; full: string }) => href ? <a className="cdx-b" href={href} target="_blank" rel="noopener noreferrer" aria-label={full}>{t}</a> : <span className="cdx-b off" title={why} aria-label={`${full}: ${why}`}>{t}</span>;
  return (
    <Col id="cc" title="Concalls" tools={<Link className="cdx-all" to="/concalls">All companies<span aria-hidden="true"> ↗</span></Link>}>
      {loading && !rows.length ? <div className="skeleton" style={{ height: 160 }} /> : !rows.length ? <p className="cdx-none">No earnings call in the filings held here.</p>
        : <ul className="cdx-l cdx-calls">{(all ? rows : rows.slice(0, FIRST)).map((r) => {
          const src = r.transcript ?? r.ppt, can = !!src && !!r.call, deck = can ? toDeckCall({ ...r.call!, summary: { link: src!, source: r.transcript ? "transcript" : "presentation" } }) : null;
          return (
            <li key={r.id}><div className="cdx-cl"><span className="cdx-cd"><b>{r.label}</b>{r.call?.quarter ? <small>{r.call.quarter}</small> : r.call?.kind === "Investor call" ? <small>Investor call</small> : null}</span>
              <span className="cdx-bs"><Btn href={r.transcript} t="Transcript" why={r.why.t} full={`Transcript, ${r.label}`} />
                {can ? <button type="button" className="cdx-b is-ai" aria-expanded={ai === r.id} onClick={() => setAi((x) => (x === r.id ? null : r.id))}>AI summary</button> : <span className="cdx-b off" title={r.why.a}>AI summary</span>}
                <Btn href={r.ppt} t="PPT" why={r.why.p} full={`Presentation, ${r.label}`} /><Btn href={r.rec} t="REC" why={r.why.r} full={`Recording, ${r.label}`} /></span></div>
              {ai === r.id && deck && <div className="cdw cdx-ai"><AiSummaryBox c={deck} /></div>}
            </li>); })}</ul>}
      {rows.length > FIRST ? <More n={rows.length - FIRST} all={all} onClick={() => setAll((a) => !a)} /> : null}
      {!loading && !d?.calls?.length ? <a className="cdx-more" href={bse ? `https://www.bseindia.com/corporates/ann.html?scrip=${symbol}` : `https://www.nseindia.com/companies-listing/corporate-filings-announcements?symbol=${encodeURIComponent(symbol)}&tabIndex=equity`} target="_blank" rel="noopener noreferrer">Older calls on {bse ? "BSE" : "NSE"}<ExtMark /></a> : null}
    </Col>);
}

export function CompanyDocuments({ e, symbol }: { e?: Events; symbol: string }) {
  const S = encodeURIComponent(symbol);
  const news = useQuery<{ items: FeedItem[] }, ApiError>({ queryKey: ["company-docs", "news", symbol], queryFn: () => apiGet(`/api/feed?kind=news&symbol=${S}&limit=100`), staleTime: 300_000 });
  const docs = useQuery<{ items: FeedItem[] }, ApiError>({ queryKey: ["company-docs", "document", symbol], queryFn: () => apiGet(`/api/feed?kind=document&symbol=${S}&limit=100`), staleTime: 300_000 });
  const calls = useQuery<{ calls: Call[] }, ApiError>({ queryKey: ["company-docs", "calls", symbol], queryFn: () => apiGet(`/api/concalls/company/${S}?limit=8`), staleTime: 300_000, retry: 1 });
  // older annual reports and calls: a new route; until it answers, the columns show what the other two routes already hold
  const kept = useQuery<CompanyDocs, ApiError>({ queryKey: ["company-docs", "kept", symbol], queryFn: () => apiGet(`/api/stocks/${S}/documents`), staleTime: 3_600_000, retry: false });
  const rows = useMemo(() => docRows([...(news.data?.items ?? []), ...(docs.data?.items ?? [])], e), [news.data, docs.data, e]);
  const beside = Math.max(kept.data?.annual?.length ?? 0, kept.data?.calls?.length ?? 0, calls.data?.calls?.length ?? 0, Math.min(3, rows.filter((r) => r.rating).length));
  const two = useMedia("(min-width: 761px) and (max-width: 1180px)");   // two columns there: the announcements stand beside the annual reports and the ratings together
  const mid = !kept.data?.annual?.length && !rows.some((r) => r.rating);   // nothing in either middle box: the two short notes stand one under the other and the announcements take the width
  return (
    <div className={"card acc acc-key cdx" + (mid ? " mid2" : "")} id="announcements">
      <Announcements first={two && !mid ? 6 : Math.max(3, Math.min(5, beside))} rows={rows} symbol={symbol} loading={news.isLoading} />
      <Annual d={kept.data} symbol={symbol} />
      <Ratings rows={rows} first={Math.max(3, Math.min(4, beside))} />
      <Concalls calls={calls.data?.calls ?? []} d={kept.data} loading={calls.isLoading} symbol={symbol} />
    </div>);
}
