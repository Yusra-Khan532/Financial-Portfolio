// Task #621, pack 01 (Screen track record and Changes, switch p1_track): the two views after Table · List + chart · Charts on a ready-made list of the
// Advanced stock screener. Track record: "Is this list worth following? Has it done better than the market, how bumpy was it, and how long is the
// record?" Changes: "What changed since I last looked, and why? Which companies keep coming and going?" Every figure is read from the screen's saved
// lists (GET /presets/{id}/record); the record is hypothetical, before costs and taxes, prices only and not annualised. It describes the past and is
// not a forecast; FinLit's models (cut-offs, weights, formulas, look-backs) stay on the server. Everything sits in one p1-root with p1 classes only.
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { ApiError } from "../../lib/api";
import { Icon } from "../../lib/icons";
import { MINUS, nf } from "../../lib/format";
import { trendWord } from "../../lib/scoreScreen";
import { codeText } from "../../lib/companyLabel";
import { HELD_WORD, cname, heldNote, p1 as score1, prismWord1 } from "../../lib/screener659p7";
import { RecordChart } from "./RecordChart";
import {
  FAIR, NO_REASON, capFirst, cleanQuery, dd, ddn, movesOf, sameReason, shownGap, pct, pts, reasonsOf, tone, useListAlert, usePrevVisit, useRecord, useSignedIn, visitPage, weekOf,
  type Move, type RecDay, type RecMember, type TrackRec,
} from "./data";
import "../p1.css";
import "./track.css";

export type TrackView = "track" | "changes";
type Props = { id: string; chips: string[]; name: string; hasTop: boolean };

const FAQ: [string, string][] = [
  ["What is the track record of a list?", "How the list would have moved with every company on each saved list in equal amounts, moving to the next saved list after each close, next to the NIFTY 500. A hypothetical record, before costs and taxes."],
  ["Why does it start on the first saved list?", "FinLit has saved this list after every close since the first saved list. Nothing before it is filled in, so there is no back-test."],
  ["What happens when the rules change?", "A rule change starts a new row in Period by period, so no single figure mixes two sets of rules. The chart marks each set of rules as a band."],
  ["What does Changes show?", "Every company that joined or left after each saved close, with the reason, the day it was added and how it moved while on the list."],
  ["Is this advice?", "No. A screen narrows a list by its rules. It is not a recommendation about any company on it."],
];

function Faq() {
  return (
    <details className="p1-faq">
      <summary><span className="p1-faqh">Questions about this page</span><small>Screen track record · {FAQ.length} questions</small></summary>
      <div>{FAQ.map(([q, a]) => <details key={q} className="p1-q"><summary>{q}</summary><p>{a}</p></details>)}</div>
    </details>);
}

/** The two views, mounted by the screen view in place of its table while the switch is on. */
/** task #660 (09-s27): changes per close as a whole number ("180", not "179.8"); a rate below one reads "under 1", never "0". */
export const perClose = (v: number | null | undefined) => (v == null ? "—" : v > 0 && v < 0.5 ? "under 1" : nf(Math.round(v), 0));
export function P1Track({ view, ...p }: Props & { view: TrackView }) {
  return <div className="p1-root" data-p1="track">{view === "track" ? <TrackRecord {...p} /> : <Changes {...p} />}<Faq /></div>;
}

function Loading({ what }: { what: string }) {
  return <div className="p1-skel" role="status" aria-label={`Loading ${what}`} />;
}
function Trouble({ err }: { err: ApiError | null }) {
  const why = err?.status === 403 ? "This record is part of the Advanced stock screener's plans." : err?.status === 409 ? "This list keeps no record of its own." : "The record is unavailable right now. Please try again in a moment.";
  return <p className="p1-sm p1-mut" role="alert">{why}</p>;
}
function NoLists() {
  return <p className="p1-sm p1-mut" role="status">No list of this screen is saved yet. The record starts with the first list FinLit saves after a close.</p>;
}

const timesWord = (n: number) => (n === 0 ? "have not changed" : n === 1 ? "changed once" : `changed ${n} times`);
/** "The night of 12 Nov stored no list, so the 11 Nov list carries to 13 Nov." for each close with no saved list. */
export function carried(days: RecDay[]): string {
  const saved = days.filter((d) => d.saved).map((d) => d.date);
  const gaps = days.filter((d) => !d.saved);
  if (!gaps.length) return "";
  if (gaps.length > 3) return `${gaps.length} nights stored no list; each time the earlier saved list carries to the next saved close.`;
  return gaps.map((g) => {
    const before = [...saved].reverse().find((s) => s < g.date), after = saved.find((s) => s > g.date);
    return `The night of ${dd(g.date)} stored no list, so the ${dd(before)} list carries to ${dd(after)}.`;
  }).join(" ");
}

// ------------------------------------------------------------------------------------------------------------------------------- Track record
function TrackRecord({ id, chips, name, hasTop }: Props) {
  const [scope, setScope] = useState<"all" | "top10" | "stock">("all");
  const [sym, setSym] = useState<string | null>(null);
  const [mode, setMode] = useState<"both" | "gap">("both");
  const all = useRecord(id, chips, "all", true);
  const top = useRecord(id, chips, "top10", scope === "top10");
  const rec = scope === "top10" ? top.data : all.data;
  const q = scope === "top10" ? top : all;
  const showTop = hasTop && all.data?.top10 !== false;
  useEffect(() => { if (scope === "top10" && !showTop) setScope("all"); }, [scope, showTop]);
  const members = all.data?.members ?? [];
  const pickSym = sym && members.some((m) => m.symbol === sym) ? sym : members[0]?.symbol ?? null;
  const bar = (
    <div className="p1tr-scope">
      <span className="p1-lab">Show the record of</span>
      <span className="p1-seg" role="group" aria-label="Whose record">
        <button type="button" aria-pressed={scope === "all"} onClick={() => setScope("all")}>The whole list</button>
        {showTop && <button type="button" aria-pressed={scope === "top10"} onClick={() => setScope("top10")}>Top 10 only</button>}
        <button type="button" aria-pressed={scope === "stock"} onClick={() => setScope("stock")}>One company</button>
      </span>
      {scope === "stock" && members.length > 0 && <label className="p1tr-pick"><span className="p1-sr">Company</span>
        <select value={pickSym ?? ""} onChange={(e) => setSym(e.target.value)} aria-label="Company">
          {[...members].sort((a, b) => a.symbol.localeCompare(b.symbol)).map((m) => <option key={m.symbol} value={m.symbol}>{m.symbol}</option>)}
        </select></label>}
      <span className="p1-sp" />
      <span className="p1-xs p1-mut p1tr-side">{scope === "top10" ? "The 10 strongest of each saved list, as the list ranks them" : scope === "stock" ? `One of the ${nf(members.length, 0)} companies on today's list` : "Every company on each saved list"}</span>
    </div>);
  if (q.isError && !rec) return <>{bar}<Trouble err={q.error} /></>;
  if (!rec || !all.data) return <>{bar}<Loading what="the track record" /></>;
  if (!rec.points.length || !rec.summary) return <>{bar}<NoLists /></>;
  if (scope === "stock") {
    const m = members.find((x) => x.symbol === pickSym);
    return <>{bar}{m ? <OneCompany m={m} rec={all.data} /> : <p className="p1-sm p1-mut">No company is on today's list.</p>}</>;
  }
  return <>{bar}<WholeRecord rec={rec} whole={all.data} name={name} top={scope === "top10"} mode={mode} setMode={setMode} /></>;
}

function WholeRecord({ rec, whole, name, top, mode, setMode }: { rec: TrackRec; whole: TrackRec; name: string; top: boolean; mode: "both" | "gap"; setMode: (m: "both" | "gap") => void }) {
  const s0 = rec.summary!, s = { ...s0, gap: shownGap(s0.list_pct, s0.bench_pct) ?? s0.gap };
  const first = dd(rec.first), to = dd(s.to), latest = dd(rec.latest);
  const benchIn = s.bench_pct != null;
  const behind = benchIn && rec.bench_last != null && rec.latest != null && rec.bench_last < rec.latest;
  const held = top ? "holding only its top 10 in equal amounts" : "holding its companies in equal amounts";
  const steps = benchIn ? s.compared : s.sessions;
  const movers = [...(top ? whole.members.filter((m) => (m.position ?? 99) <= 10) : whole.members)].filter((m) => m.since_added_pct != null)
    .sort((a, b) => (b.since_added_pct as number) - (a.since_added_pct as number));
  const best = movers.slice(0, 3), worst = movers.length > 3 ? movers.slice(-3).reverse() : [];
  const segs = rec.segments, maxGap = Math.max(2, ...segs.map((g) => (g.list_pct != null && g.bench_pct != null ? Math.abs(g.list_pct - g.bench_pct) : 0)));
  const mover = (m: RecMember) => <li key={m.symbol}><span><b>{cname(m.name ?? rec.names[m.symbol]) || codeText(m.symbol)}</b><small>since {dd(m.added_on)}</small></span><b className={tone(m.since_added_pct)}>{pct(m.since_added_pct)}</b></li>;
  return (
    <>
      <div className="p1tr-verdict">
        <div className="p1-card">
          <span className="p1-cap">What the record says</span>
          <p className="p1tr-say">Since FinLit started saving this list on <b>{first}</b>, {held} would have moved <b className={tone(s.list_pct)}>{pct(s.list_pct)}</b>
            {benchIn ? <>, against <b className={tone(s.bench_pct)}>{pct(s.bench_pct)}</b> for the NIFTY 500: <b className={tone(s.gap)}>{pts(s.gap)}</b> over {nf(steps, 0)} {steps === 1 ? "session" : "sessions"}{behind ? ` to ${to}` : ""}.</>
              : <> over {nf(steps, 0)} {steps === 1 ? "session" : "sessions"}. The NIFTY 500's closes for these days are not in yet.</>}
            {top && s.whole_pct != null && <> The whole list moved {pct(s.whole_pct)}.</>}
            {" "}The rules {timesWord(s.rule_changes)} in that time{s.rule_changes ? ", so read each period below on its own" : ""}.</p>
        </div>
        <div className="p1-card">
          <span className="p1-cap">How long the record is</span>
          <span className="p1tr-meter" role="meter" aria-valuemin={0} aria-valuemax={FAIR} aria-valuenow={Math.min(FAIR, s.sessions)} aria-label="Sessions recorded"><i style={{ width: `${Math.min(100, (s.sessions / FAIR) * 100).toFixed(0)}%` }} /></span>
          <p className="p1-sm p1-mut">{nf(s.sessions, 0)} of about {FAIR} sessions (3 months) for a fair read.{s.sessions < FAIR ? " Early days: one week can swing it." : ""}</p>
        </div>
      </div>
      <div className="p1-kpis">
        <div className="p1-kpi"><small>{top ? "Top 10" : "List"} against NIFTY 500</small><b className={tone(s.gap)}>{benchIn ? pts(s.gap) : "—"}</b>
          <span>{benchIn ? `${pct(s.list_pct)} vs ${pct(s.bench_pct)}, ${first} to ${to}` : "NIFTY 500 not in yet"}</span></div>
        <div className="p1-kpi"><small>Sessions it did better</small><b>{benchIn ? `${nf(s.beat, 0)} of ${nf(s.compared, 0)}` : "—"}</b><span>{benchIn ? `closes ${top ? "the top 10" : "the list"} beat the NIFTY 500` : "NIFTY 500 not in yet"}</span></div>
        <div className="p1-kpi"><small>Biggest dip from a high</small><b className={(s.dip_list ?? 0) < -0.05 ? "p1m-dn" : ""}>{pct(s.dip_list)}</b><span>NIFTY 500: {s.dip_bench == null ? "not in yet" : pct(s.dip_bench)}</span></div>
        <div className="p1-kpi"><small>How much it changes</small><b>{perClose(s.per_close)}</b><span>companies join or leave the whole list per close</span></div>
      </div>
      <div className="p1-trrow">{/* task #659 (fault 47): the words beside the chart, no empty areas */}
      <div className="p1-card p1tr-chart">
        <div className="p1-row">
          <span className="p1-leg"><span><i className="p1m-lg" />{top ? "Top 10 of the list" : name}</span>{top && <span><i className="p1m-lw" />The whole list</span>}<span><i className="p1m-lb" />NIFTY 500</span><span><i className="p1m-lr" />One set of rules</span></span>
          <span className="p1-sp" />
          <span className="p1-seg" role="group" aria-label="Show"><button type="button" aria-pressed={mode === "both"} onClick={() => setMode("both")}>Both lines</button><button type="button" aria-pressed={mode === "gap"} onClick={() => setMode("gap")}>The gap</button></span>
        </div>
        <RecordChart points={behind && s.to ? rec.points.filter((p) => p.date <= s.to!) : rec.points} days={whole.changes} label={top ? "The top 10" : name} top={top} mode={mode} />
      </div>
      <p className="p1-how p1-trside"><b>How it is worked out.</b> A hypothetical record: nobody held these lists. FinLit saves this list after every close. The record holds each saved list in equal amounts until the next saved list, at closing prices (prices only), before costs and taxes; the figures are not annualised. {carried(whole.changes)}{" "}
        {behind ? `NIFTY 500 stops at ${to} because FinLit does not have its ${latest} close yet. ` : !benchIn ? "FinLit does not have the NIFTY 500's closes for these days yet. " : ""}Nothing before {first} is filled in. It describes the past and is not a forecast.</p>
      </div>
      <div className="p1tr-two">
        <section aria-label="Period by period">
          <h3 className="p1-ct">Period by period</h3>
          <p className="p1-sm p1-mut">Each change of rules starts a new period, so no figure mixes two sets of rules.</p>
          <div className="p1-tw" tabIndex={0} role="region" aria-label="Period by period, scrolls sideways">
            <table className="p1-t">
              <thead><tr><th scope="col">Rules in force</th><th scope="col" className="p1m-r">Sessions</th><th scope="col" className="p1m-r">{top ? "Top 10" : "The list"}</th><th scope="col" className="p1m-r">NIFTY 500</th><th scope="col">Gap</th></tr></thead>
              <tbody>{segs.map((g, k) => {
                const cur = k === segs.length - 1, gap = shownGap(g.list_pct, g.bench_pct);
                return <tr key={g.from} className={cur ? "p1m-cur" : undefined}>
                  <th scope="row"><b>{dd(g.from)} to {dd(g.to)}</b><small>{k ? `rules updated ${dd(g.from)}` : "first saved list"}{cur ? " · today's rules" : ""}</small></th>
                  <td className="p1m-r">{nf(g.lists, 0)}</td>
                  <td className={"p1m-r " + tone(g.list_pct)}><b>{pct(g.list_pct)}</b></td>
                  <td className="p1m-r">{g.bench_pct == null ? <span className="p1-mut">not in yet</span> : <span className={tone(g.bench_pct)}>{pct(g.bench_pct)}</span>}</td>
                  <td>{gap == null ? <span className="p1-mut">—</span> : <span className="p1tr-gap"><span className="p1tr-gapbar"><i className={tone(gap) || "p1m-flat"} style={{ width: `${Math.min(100, (Math.abs(gap) / maxGap) * 100).toFixed(0)}%` }} /></span><b className={tone(gap)}>{pts(gap)}</b></span>}</td>
                </tr>;
              })}</tbody>
            </table>
          </div>
        </section>
        <section aria-label="Who moved it">
          <h3 className="p1-ct">Who moved it</h3>
          <p className="p1-sm p1-mut">{top ? "Of today's top 10" : `Of the ${nf(whole.members.length, 0)} companies on today's list`}, since each one joined.</p>
          {movers.length ? <div className="p1tr-mv">
            <div><span className="p1-cap p1m-up">Did best</span><ul>{best.map(mover)}</ul></div>
            {worst.length > 0 && <div><span className="p1-cap p1m-dn">Did worst</span><ul>{worst.map(mover)}</ul></div>}
          </div> : <p className="p1-sm p1-mut">No company on today's list has a saved price on the day it joined yet.</p>}
        </section>
      </div>
    </>);
}

const FUND_SHORT: [keyof RecMember, string][] = [["prism_fundamental", "Growth"], ["prism_valuation", "Valuation"], ["prism_quality", "Quality"], ["prism_risk", "Safety index"]];

function OneCompany({ m, rec }: { m: RecMember; rec: TrackRec }) {
  const mv = movesOf(rec.changes).get(m.symbol);
  const nm = cname(m.name ?? rec.names[m.symbol]) || null;
  const gap = shownGap(m.since_added_pct, m.bench_since_added_pct);
  const stayed = m.first && !mv;
  const st = typeof m.prism_st_score === "number" ? trendWord(m.prism_st_score) : null, lt = typeof m.prism_lt_score === "number" ? trendWord(m.prism_lt_score) : null;
  const parts = FUND_SHORT.filter(([k]) => typeof m[k] === "number").map(([k, l]) => `${l} ${nf(m[k] as number, 0)}`);
  return (
    <div className="p1tr-stock p1-onec">
      <div className="p1-card">
        <span className="p1-cap">{m.symbol} on this list</span>
        <p className="p1tr-say"><b>{nm ?? codeText(m.symbol)}</b>{nm ? ` (${codeText(m.symbol)})` : ""} {stayed ? <>has been on the list since the first saved list, {dd(rec.first)},</> : <>last joined on {dd(m.added_on)},</>} {heldNote(m.since_added_note) ? m.since_added_note : <>and has moved <b className={tone(m.since_added_pct)}>{pct(m.since_added_pct)}</b> since
          {m.bench_since_added_pct != null ? <>, against <b className={tone(m.bench_since_added_pct)}>{pct(m.bench_since_added_pct)}</b> for the NIFTY 500{m.bench_to && m.bench_to !== rec.latest ? ` (to ${dd(m.bench_to)})` : ""}: <b className={tone(gap)}>{pts(gap)}</b>.</> : <>. The NIFTY 500 for those days is not in yet.</>}</>}</p>
      </div>
      <div className="p1-kpis">
        <div className="p1-kpi"><small>Since it joined</small><b className={tone(m.since_added_pct)}>{heldNote(m.since_added_note) ? HELD_WORD : pct(m.since_added_pct)}</b><span>since {dd(m.added_on)} · NIFTY 500 {m.bench_since_added_pct == null ? "not in yet" : pct(m.bench_since_added_pct)}</span></div>
        <div className="p1-kpi"><small>Prism Fundamental today</small><b>{typeof m.prism_final === "number" ? `${score1(m.prism_final)} ${prismWord1(m.prism_final)}` : "Not rated"}</b><span>{parts.length ? parts.join(" · ") : "No Prism parts saved with today's list"}</span></div>
        <div className="p1-kpi"><small>Trend today</small><b>{st ?? "—"}</b><span>{st ? `short term${lt ? ` · long term ${lt.toLowerCase()}` : ""}` : "not saved with today's list"}</span></div>
        <div className="p1-kpi"><small>Times on and off</small><b>{mv ? `${mv.in} in · ${mv.out} out` : "Never left"}</b><span>since {dd(rec.first)}</span></div>
      </div>
      <div className="p1tr-two">
        <section aria-label="Its path on the list"><h3 className="p1-ct">Its path on the list</h3><Path mv={mv} first={rec.first} /></section>
        <section aria-label="Why this helps"><h3 className="p1-ct">Why this helps</h3>
          <p className="p1-sm p1-mut">If {m.symbol} is on your watchlist or in your portfolio, this shows when the list picked it up, how it has done since against the market, and every time it dropped off and why. The list's own record is in “The whole list”.</p>
          <Link className="p1-lk" to={`/stocks/${encodeURIComponent(m.symbol)}`}>Open the {m.symbol} report →</Link></section>
      </div>
      <p className="p1-how"><b>How it is worked out.</b> Price from the close of the day the company last joined the list, against the NIFTY 500 over the same days{m.bench_to ? ` (NIFTY 500 to ${dd(m.bench_to)})` : ""}. Prices only, before costs and taxes, not annualised. Describes the past; not a forecast.</p>
    </div>);
}

function Path({ mv, first }: { mv: Move | undefined; first: string | null }) {
  if (!mv) return <ol className="p1ch-path"><li className="p1m-in"><b>{dd(first)}</b> on the first saved list, and has stayed on every list since</li></ol>;
  return (
    <ol className="p1ch-path">{mv.ev.map((e, i) => <li key={i} className={e.kind === "in" ? "p1m-in" : "p1m-out"}><b>{dd(e.date)}</b> {e.kind === "in" ? "joined" : <>left, because {e.reason || NO_REASON}{e.change != null ? <> · <span className={tone(e.change)}>{pct(e.change)}</span> while on it</> : ""}</>}</li>)}</ol>);
}

// ------------------------------------------------------------------------------------------------------------------------------- Changes
const istDay = (ts: string): string | null => { const d = new Date(ts); return Number.isNaN(d.getTime()) ? null : new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(d); };
const SHOWN_LINES = 6, FOLD_OVER = 8, SHOWN_WEEKS = 2, SHOWN_CHIPS = 6;

function Changes({ id, chips }: Props) {
  const q = useRecord(id, chips, "all", true);
  const signedIn = useSignedIn();
  const prev = usePrevVisit(visitPage(id, chips), signedIn);
  const [f, setF] = useState<"all" | "in" | "out">("all");
  const [text, setText] = useState("");
  const [allNow, setAllNow] = useState(false), [allW, setAllW] = useState(false), [allIO, setAllIO] = useState(false);
  const [open, setOpen] = useState<Set<string>>(new Set());
  const alert = useListAlert(id, chips, signedIn);
  const rec = q.data;
  const moves = useMemo(() => movesOf(rec?.changes ?? []), [rec]);
  if (q.isError && !rec) return <Trouble err={q.error} />;
  if (!rec) return <Loading what="the changes" />;
  if (!rec.points.length || !rec.summary) return <NoLists />;
  const s = rec.summary, days = rec.changes, nameOf = (x: string) => cname(rec.names[x]);
  const saved = days.filter((d) => d.saved);
  // since you last looked: the saved closes on or after the day of the member's previous visit (the latest close on a first visit)
  const seenDay = prev ? istDay(prev) : null;
  const fresh = saved.filter((d) => !d.first && (seenDay ? d.date >= seenDay : d.date === rec.latest));
  const fj0 = fresh.flatMap((d) => d.joined), fl0 = fresh.flatMap((d) => d.left);
  const both = new Set(fj0.filter((x) => fl0.some((l) => l.symbol === x)));       // task #659 (fault 48): joined and left the same day: neither list
  const fj = fj0.filter((x) => !both.has(x)), fl = fl0.filter((l) => !both.has(l.symbol));
  const reasons = reasonsOf(days), tot = reasons.reduce((a, [, n]) => a + n, 0);
  const io = [...moves.entries()].filter(([, m]) => m.in + m.out >= 3).sort((a, b) => b[1].in + b[1].out - (a[1].in + a[1].out) || a[0].localeCompare(b[0]));
  const query = cleanQuery(text);
  const symHit = query ? (moves.has(query) ? query : (() => {
    const hits = [...new Set([...moves.keys(), ...rec.members.map((m) => m.symbol)])].filter((x) => x.includes(query) || nameOf(x).toUpperCase().includes(query));
    return hits.length === 1 ? hits[0] : null;
  })()) : null;
  // task #659 (faults 17, 48): the name first, without Ltd; the code small after it; one short line for why it left. The first six, the rest on a press
  const who = (x: string) => { const nm = nameOf(x); return nm ? <><b>{nm}</b> <small>{x}</small></> : <b>{x}</b>; };
  const some = <T,>(xs: T[]): T[] => (allNow ? xs : xs.slice(0, SHOWN_LINES)), more = Math.max(fj.length, fl.length) > SHOWN_LINES;
  const leftWords = (l: RecDay["left"][number]) => <>{who(l.symbol)}<span className="p1-jlw">{capFirst(sameReason(l.reason || NO_REASON))}{l.change_pct != null && <> · <span className={tone(l.change_pct)} title={`While on the list, from ${ddn(l.added_on)}`}>{pct(l.change_pct)}</span></>}{heldNote(l.change_note) && <> · <span title={l.change_note}>move being checked</span></>}</span></>;
  const sym = (x: string) => { const nm = nameOf(x); return nm ? <><span className="p1m-sym">{nm}</span><span className="p1m-nm">{x}</span></> : <span className="p1m-sym">{x}</span>; };
  const st = alert.q.data, busy = alert.m.isPending, alertErr = alert.m.error;
  const head = (
    <div className="p1ch-top">
      <div className="p1ch-last">
        <span className="p1-cap">{seenDay ? `Since you last looked (${dd(seenDay)})` : `The latest close (${dd(rec.latest)})`}</span>
        {fresh.length === 0 ? <p>No company joined or left after {seenDay ? "that day" : "the latest close"}.</p>
          : <><p><b>{fj.length} joined, {fl.length} left</b>{both.size > 0 ? ` · ${both.size} joined and left again, not listed` : ""}</p>
            <div className="p1-jl">
              {fj.length > 0 && <section aria-label="Joined"><h4>Joined</h4><ul>{some(fj).map((x) => <li key={x}>{who(x)}</li>)}</ul></section>}
              {fl.length > 0 && <section aria-label="Left"><h4>Left</h4><ul>{some(fl).map((l) => <li key={l.symbol + l.added_on}>{leftWords(l)}</li>)}</ul></section>}
            </div>
            {more && <button type="button" className="p1-lk" aria-expanded={allNow} onClick={() => setAllNow((v) => !v)}>{allNow ? "Show fewer ▴" : `Show all ${fj.length + fl.length} ▾`}</button>}</>}
      </div>
      <div className="p1ch-stats">
        <div><b>{nf(s.joins, 0)}</b><span>joins since {dd(rec.first)}</span></div><div><b>{nf(s.leaves, 0)}</b><span>leaves</span></div>
        <div><b>{perClose(s.per_close)}</b><span>changes per close</span></div><div><b>{nf(s.rule_changes, 0)}</b><span>rule changes</span></div>
      </div>
    </div>);
  const why = (
    <div className="p1-card p1ch-why">
      <span className="p1-cap">Why companies left</span>
      {tot === 0 ? <p className="p1-sm p1-mut">No company has left since {dd(rec.first)}.</p> : <>
        <span className="p1ch-wbar" role="img" aria-label={reasons.map(([r, n]) => `${capFirst(r)}: ${n}`).join(", ")}>{reasons.map(([r, n], i) => <i key={r} className={`p1m-w${Math.min(i, 5)}`} style={{ width: `${((n / tot) * 100).toFixed(1)}%` }} />)}</span>
        <ul>{reasons.map(([r, n], i) => <li key={r}><i className={`p1m-w${Math.min(i, 5)}`} aria-hidden="true" /><span>{capFirst(r)}</span><b>{n}</b></li>)}</ul></>}
    </div>);
  const ioBox = (
    <div className="p1-card p1ch-io">
      <span className="p1-cap">In and out most often</span>
      {io.length === 0 ? <p className="p1-sm p1-mut">No company has joined and left three times or more since {dd(rec.first)}.</p> : <>
        <p className="p1-sm p1-mut">Companies close to the list's rules come and go. Select one to see its history on the list.</p>
        <div className="p1-chips">{(allIO ? io : io.slice(0, SHOWN_CHIPS)).map(([x, m]) => <button key={x} type="button" className="p1-chip" aria-pressed={symHit === x} onClick={() => setText(x)} title={x}><b>{nameOf(x) || x}</b> <span>in {m.in} · out {m.out}</span></button>)}</div>
        {io.length > SHOWN_CHIPS && <button type="button" className="p1-lk" onClick={() => setAllIO((v) => !v)}>{allIO ? "Show fewer ▴" : "Show all ▾"}</button>}</>}
    </div>);
  const tools = (
    <>
      <div className="p1-row p1ch-tools">
        <span className="p1-seg" role="group" aria-label="Show">{([["all", "All"], ["in", "Joined"], ["out", "Left"]] as const).map(([k, l]) => <button key={k} type="button" aria-pressed={f === k} onClick={() => setF(k)}>{l}</button>)}</span>
        <label className="p1ch-q"><Icon name="search" size={16} /><span className="p1-sr">Find a company</span><input type="search" value={text} maxLength={40} onChange={(e) => setText(e.target.value)} placeholder="A company on this list…" aria-label="Find a company" /></label>
        <span className="p1-sp" />
        {signedIn && <button type="button" className={"p1-btn" + (st?.on ? " p1m-on" : "")} aria-pressed={!!st?.on} disabled={busy || !st} onClick={() => alert.m.mutate(!st?.on)}>
          <Icon name={st?.on ? "check" : "bell"} size={16} />{st?.on ? "You will be told after each close that changes it" : "Tell me when this list changes"}</button>}
      </div>
      {st?.on && <p className="p1-xs p1-mut">One alert in the bell after a close that changes this list. It counts as one of your plan's alerts ({nf(st.used, 0)} of {nf(st.limit, 0)} in use).</p>}
      {alertErr && <p className="p1-xs p1m-dn" role="alert">{alertErr.status === 403 ? "Your plan's alerts are all in use. Remove one that has finished on the Alerts page, then try again." : "That did not save. Please try again in a moment."}</p>}
    </>);
  let tl: ReactNode;
  if (query && symHit) {
    const mv = moves.get(symHit), onToday = rec.members.some((m) => m.symbol === symHit);
    tl = (
      <div className="p1-card p1ch-co">
        <div className="p1-row"><b className="p1ch-cs">{nameOf(symHit) || symHit}</b>{nameOf(symHit) && <span className="p1-mut">{symHit}</span>}<span className="p1-sp" /><button type="button" className="p1-lk" onClick={() => setText("")}>All changes ←</button></div>
        <p className="p1-sm p1-mut">{mv ? `Joined ${mv.in} ${mv.in === 1 ? "time" : "times"}, left ${mv.out} ${mv.out === 1 ? "time" : "times"} since ${dd(rec.first)}. ` : `On every saved list since ${dd(rec.first)}: no joins or leaves. `}{onToday ? "On the list today." : "Not on the list today."}</p>
        <Path mv={mv} first={rec.first} />
      </div>);
  } else if (query) {
    tl = <p className="p1-sm p1-mut" role="status">No joins or leaves for “{text.trim()}” since {dd(rec.first)}. Companies that stayed on the list throughout have no changes, and a company never on it has none either.</p>;
  } else {
    const weeks = new Map<string, ReactNode[]>(), quiet: string[] = [];
    const thisWeek = weekOf(rec.latest ?? "");
    const add = (d: string, node: ReactNode) => { const w = weekOf(d); if (!weeks.has(w)) weeks.set(w, []); weeks.get(w)!.push(node); };
    for (const d of [...days].reverse()) {
      if (!d.saved) { if (f === "all") add(d.date, <div key={d.date} className="p1ch-day p1m-quiet"><div className="p1ch-d"><b>{dd(d.date)}</b><small>not saved</small></div><p className="p1-sm p1-mut">The night's run did not store a list; the next saved list is compared with the one before it.</p></div>); continue; }
      if (d.first) { if (f === "all") add(d.date, <div key={d.date} className="p1ch-day p1m-quiet"><div className="p1ch-d"><b>{dd(d.date)}</b><small>{nf(d.count ?? 0, 0)} companies</small><span className="p1-tag">First saved list</span></div><p className="p1-sm p1-mut">Recording starts here.</p></div>); continue; }
      const J = f === "out" ? [] : d.joined, L = f === "in" ? [] : d.left;
      if (!J.length && !L.length) { if (f === "all") quiet.push(dd(d.date)); continue; }
      const lines = [...J.map((x) => <li key={"+" + x} className="p1m-in"><span className="p1m-sg" aria-label="joined">+</span>{sym(x)}</li>),
        ...L.map((l) => <li key={"-" + l.symbol} className="p1m-out"><span className="p1m-sg" aria-label="left">{MINUS}</span>{sym(l.symbol)}
          <span className="p1m-ex">{sameReason(l.reason || NO_REASON)} · on since {ddn(l.added_on)}{l.change_pct != null ? <> · <b className={tone(l.change_pct)}>{pct(l.change_pct)}</b> while on it</> : heldNote(l.change_note) ? <> · <span title={l.change_note}>move being checked</span></> : ""}</span></li>)];
      const folds = lines.length > FOLD_OVER, opened = open.has(d.date);
      add(d.date, <div key={d.date} className="p1ch-day"><div className="p1ch-d"><b>{dd(d.date)}</b><small>{nf(d.count ?? 0, 0)} companies</small>{d.rulesUpdated && <span className="p1-tag">Rules updated</span>}</div>
        <div><ul>{folds && !opened ? lines.slice(0, SHOWN_LINES) : lines}</ul>
          {folds && <button type="button" className="p1-lk" onClick={() => setOpen((o) => { const n = new Set(o); if (n.has(d.date)) n.delete(d.date); else n.add(d.date); return n; })}>{opened ? "Show fewer ▴" : `Show ${lines.length - SHOWN_LINES} more ▾`}</button>}</div></div>);
    }
    const ws = [...weeks.entries()];
    const shownW = allW ? ws : ws.slice(0, SHOWN_WEEKS), hidden = ws.length - shownW.length;
    tl = <>
      {ws.length === 0 && <p className="p1-sm p1-mut" role="status">{f === "in" ? "No company has joined" : f === "out" ? "No company has left" : "Nothing has changed"} since {dd(rec.first)}.</p>}
      {shownW.map(([w, nodes]) => <section key={w} className="p1ch-wk" aria-label={w === thisWeek ? "This week" : `Week of ${dd(w)}`}><h4>{w === thisWeek ? "This week" : `Week of ${dd(w)}`}</h4>{nodes}</section>)}
      {hidden > 0 && <button type="button" className="p1-more" onClick={() => setAllW(true)}>Show {hidden} earlier {hidden === 1 ? "week" : "weeks"} ▾</button>}
      {allW && ws.length > SHOWN_WEEKS && <button type="button" className="p1-more" onClick={() => setAllW(false)}>Show the last two weeks only ▴</button>}
      {quiet.length > 0 && <p className="p1-xs p1-mut">No change after the {quiet.join(", ")} {quiet.length === 1 ? "close" : "closes"}.</p>}
    </>;
  }
  return <>{head}<div className="p1ch-mid">{why}{ioBox}</div>{tools}<div className="p1ch-tl">{tl}</div>
    <p className="p1-how"><b>How it is worked out.</b> Each saved list is compared with the saved list before it. The reason is the first of the list's rules the company no longer met, in words; a leave on a rules-update day reads that the rules were updated. The move while on the list runs from the price saved with its first list to the price saved with its last one, prices only. Describes the past; not a forecast.</p></>;
}
