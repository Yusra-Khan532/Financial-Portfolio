// Task #551: the "AI summary" card at the top of the MF portfolio, Equity portfolio and All my investments pages (the brief's Portfolio card), with
// the tabs Overall (only when the member holds funds and stocks), Mutual funds and Stocks. Headline, snapshot, the 2×2 Strengths / Weaknesses /
// Opportunities / Threats grid (each quadrant with its colour, icon and name), "How we got this" on every point (metric, yardstick, source and date),
// thumbs and "Report a mistake" (logged with the point's input metrics), Worth reviewing first, data notes, the checks not run, data dates and the
// disclaimer. The collapsed state is the headline and the four counts. Every figure and sentence is the server's; this file only lays it out.
import { Fragment, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { Icon } from "../lib/icons";
import { useAuthMaybe } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { ApiError } from "../lib/api";
import { Waiting } from "../components/LoadState";
import {
  HORIZONS, KIND_NAME, QUADS, QUAD_NAME, QUAD_ONE, dayText, pageOf, readGoal, saveGoal, sendFeedback, updatedText, useSwot,
  type Goal, type Point, type Quad, type Summary, type SwotKind,
} from "./api";
import "./swot.css";

export const QUAD_ICON: Record<Quad, string> = { S: "check", W: "alert", O: "spark", T: "shield" };
const OPEN_KEY = "finlit-swot-open";
const readOpen = () => { try { return localStorage.getItem(OPEN_KEY) !== "0"; } catch { return true; } };
const keepOpen = (o: boolean) => { try { localStorage.setItem(OPEN_KEY, o ? "1" : "0"); } catch { /* private window */ } };

/** A value that follows `v` only after it has stayed the same for `ms` (the equity list reaches the server about a second after a change). */
function useSettled<T>(v: T, ms: number) {
  const [s, setS] = useState(v);
  useEffect(() => { const t = window.setTimeout(() => setS(v), ms); return () => window.clearTimeout(t); }, [v, ms]);
  return s;
}

/** The summary the member can see, starting from `start` and moving to a view the server offers when that one is not theirs. */
export function useSwotView(start: SwotKind, enabled: boolean, sig = "") {
  const [kind, setKind] = useState<SwotKind>(start);
  const [goal, setGoalState] = useState<Goal>(readGoal);
  const settled = useSettled(sig, 2500);
  const q = useSwot(kind, goal, enabled);
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } if (enabled) void q.refetch(); }, [settled]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const t = q.data?.tabs; if (t?.length && !t.includes(kind)) setKind(t.includes(start) ? start : t[0]); }, [q.data, kind, start]);
  const setGoal = (g: Goal) => { saveGoal(g); setGoalState(g); };
  return { kind, setKind, goal, setGoal, q };
}

/** Shown only to a signed-in member (never to a visitor or in the demo preview): the summary reads the member's own holdings. */
export function useSwotAllowed() {
  const auth = useAuthMaybe();
  return !DEMO && !!auth?.user;
}

/** "**Name**" in a sentence: the holding's name in bold, linked to its Fund or Stock page (a pair links to Compare). */
export function Sentence({ text, point }: { text: string; point?: Pick<Point, "holding" | "ref" | "page"> | null }) {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  const link = point ? pageOf(point.ref?.kind === "pair" ? "compare" : point.ref?.kind === "fund" ? "fund" : point.ref?.kind === "stock" ? "stock" : "", point.ref ?? null) : null;
  const linkable = !!point?.ref && (point.ref.kind === "pair" || point.ref.kind === "fund" || point.ref.kind === "stock");
  return <>{parts.map((p, i) => (i % 2 === 0 ? <Fragment key={i}>{p}</Fragment>
    : linkable && link ? <Link key={i} className="aisw-name" to={link.to}>{p}</Link> : <b key={i}>{p}</b>))}</>;
}

const countWord = (n: number, q: Quad) => {
  const one = { S: "strength", W: "weakness", O: "opportunity", T: "threat" }[q], many = { S: "strengths", W: "weaknesses", O: "opportunities", T: "threats" }[q];
  return `${n} ${n === 1 ? one : many}`;
};

function HowWeGotThis({ p }: { p: Point }) {
  const h = p.how;
  return (
    <dl className="aisw-how">
      <div><dt>Metric</dt><dd>{h.metric}</dd></div>
      <div><dt>Value</dt><dd>{h.value}</dd></div>
      <div><dt>Yardstick</dt><dd>{h.yardstick}</dd></div>
      <div><dt>Source</dt><dd>{h.source ?? "FinLit's own computation"}</dd></div>
      <div><dt>Date</dt><dd>{dayText(h.date) ?? h.dateWhy ?? "The source gives no date for this figure."}</dd></div>
    </dl>
  );
}

function PointRow({ p, s, goal }: { p: Point; s: Summary; goal: Goal }) {
  const [how, setHow] = useState(false), [vote, setVote] = useState<"up" | "down" | null>(null);
  const [reporting, setReporting] = useState(false), [note, setNote] = useState(""), [msg, setMsg] = useState<string | null>(null);
  const send = async (v: "up" | "down" | "report") => {
    if (!s.id) return;
    const before = vote;
    if (v !== "report") setVote(vote === v ? null : v);
    try {
      if (v === "report" || vote !== v) await sendFeedback(s.kind, s.id, p.id, v, goal, v === "report" ? note.trim() : undefined);
      setMsg(v === "report" ? "Thanks: the team will check this point." : vote === v ? null : v === "up" ? "Thanks, noted." : "Thanks: the team reads every thumbs down.");
      if (v === "report") { setReporting(false); setNote(""); }
    } catch (x) {
      setVote(before);
      setMsg(x instanceof ApiError && x.status === 409 ? "This summary has just been refreshed. Reload the page and try again." : "Could not send this just now. Please try again.");
    }
  };
  const hid = `aisw-how-${p.id.replace(/\./g, "-")}`;
  return (
    <li className="aisw-pt">
      <p className="aisw-txt"><Sentence text={p.text} point={p} /></p>
      <div className="aisw-acts">
        <button type="button" className="aisw-b aisw-howb" aria-expanded={how} aria-controls={hid} onClick={() => setHow((o) => !o)}><Icon name="info" />How we got this</button>
        <button type="button" className="aisw-b aisw-ic" aria-pressed={vote === "up"} aria-label="Useful point" title="Useful point" onClick={() => void send("up")}><Thumb /></button>
        <button type="button" className="aisw-b aisw-ic" aria-pressed={vote === "down"} aria-label="Not useful" title="Not useful" onClick={() => void send("down")}><Thumb down /></button>
        <button type="button" className="aisw-b" aria-expanded={reporting} onClick={() => setReporting((o) => !o)}>Report a mistake</button>
      </div>
      {how && <div id={hid}><HowWeGotThis p={p} /></div>}
      {reporting && <form className="aisw-rep" onSubmit={(e) => { e.preventDefault(); void send("report"); }}>
        <label><span>What looks wrong? (optional)</span><textarea value={note} maxLength={500} rows={2} onChange={(e) => setNote(e.target.value)} /></label>
        <span className="aisw-rep-b"><button type="submit" className="btn primary">Send to the team</button><button type="button" className="btn" onClick={() => setReporting(false)}>Cancel</button></span>
      </form>}
      {msg && <p className="aisw-msg" role="status">{msg}</p>}
    </li>
  );
}

const Thumb = ({ down }: { down?: boolean }) => <svg viewBox="0 0 24 24" aria-hidden="true" className={down ? "aisw-down" : undefined}>
  <path d="M7 11v9H4a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3zm0 0 4-7a2 2 0 0 1 3 1.7V9h5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 16.8 20H7" /></svg>;

export function QuadHead({ q, n }: { q: Quad; n?: number }) {
  return <h3 className={`aisw-qh aisw-c-${q}`}><span className="aisw-dot" aria-hidden="true"><Icon name={QUAD_ICON[q]} /></span>{QUAD_NAME[q]}{n !== undefined && <span className="aisw-qn">{n}</span>}</h3>;
}

function GoalRow({ goal, setGoal, s }: { goal: Goal; setGoal: (g: Goal) => void; s: Summary }) {
  return (
    <div className="aisw-goal">
      <label><span>Your goal is</span><select value={goal.years === null ? "" : String(goal.years)} onChange={(e) => setGoal({ ...goal, years: e.target.value === "" ? null : Number(e.target.value) })}>
        {HORIZONS.map((h) => <option key={h.label} value={h.years === null ? "" : String(h.years)}>{h.label}</option>)}</select></label>
      <label><span>Comfort with swings</span><select value={goal.risk ?? ""} onChange={(e) => setGoal({ ...goal, risk: (e.target.value || null) as Goal["risk"] })}>
        <option value="">Not given</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
      {s.goal?.band && <p className="aisw-band">Horizon guide for {s.goal.years === null ? s.goal.band.label : `a goal ${s.goal.band.label} away`}: {s.goal.band.equity_min}–{s.goal.band.equity_max}% in shares, small and mid caps under {s.goal.band.smallmid_max}% of that. A general reference used by the checks, not a plan for you.</p>}
    </div>
  );
}

function Body({ s, goal, setGoal }: { s: Summary; goal: Goal; setGoal: (g: Goal) => void }) {
  const quads: Quad[] = s.status === "few" ? ["S", "W"] : QUADS;
  return (
    <>
      {s.snapshot?.text && <p className="aisw-snap">{s.snapshot.text}</p>}
      <GoalRow goal={goal} setGoal={setGoal} s={s} />
      {s.goalNote && <p className="aisw-note">{s.goalNote}</p>}
      {s.note && <p className="aisw-note aisw-few" role="note">{s.note}</p>}
      <div className={`aisw-grid${quads.length === 2 ? " aisw-two" : ""}`}>
        {quads.map((q) => (
          <section key={q} className={`aisw-q aisw-q-${q}`} aria-label={QUAD_NAME[q]}>
            <QuadHead q={q} />
            {s.points[q].length ? <ul>{s.points[q].map((p) => <PointRow key={p.id} p={p} s={s} goal={goal} />)}</ul> : <p className="aisw-none">{s.nothing ?? "Nothing notable"}</p>}
          </section>
        ))}
      </div>
      {s.review.length > 0 && <section className="aisw-rev" aria-labelledby="aisw-rev-h">
        <h3 id="aisw-rev-h">Worth reviewing first</h3>
        <ol>{s.review.map((r) => { const l = pageOf(r.page, r.ref); return <li key={r.id}><span className={`aisw-tag aisw-c-${r.quadrant}`}><Icon name={QUAD_ICON[r.quadrant]} />{QUAD_ONE[r.quadrant]}</span>
          <span><Sentence text={r.text} point={r} /> <Link className="aisw-go" to={l.to}>{l.label} →</Link></span></li>; })}</ol>
      </section>}
      {s.notes.length > 0 && <details className="aisw-more"><summary>Data notes ({s.notes.length})</summary><ul>{s.notes.map((n) => <li key={n.name}><Sentence text={n.text} /></li>)}</ul></details>}
      {s.skipped.length > 0 && <details className="aisw-more"><summary>Checks not run ({s.skipped.length})</summary><ul>{s.skipped.map((k) => <li key={k.id}><b>{k.focus}</b>: {k.why}</li>)}</ul></details>}
      {s.dates.length > 0 && <p className="aisw-dates"><span>Data:</span> {s.dates.map((d, i) => <Fragment key={d.key}>{i > 0 && " · "}<span className={d.stale ? "aisw-stale" : undefined}>{d.text}{d.stale && " (older than usual)"}</span></Fragment>)}</p>}
    </>
  );
}

/** The card. `start` is the page's own view; `sig` changes when the page's holdings change, so the summary is read again. */
export function AiSummaryCard({ start, sig, addAction }: { start: SwotKind; sig?: string; addAction?: ReactNode }) {
  const allowed = useSwotAllowed();
  const { kind, setKind, goal, setGoal, q } = useSwotView(start, allowed, sig);
  const [open, setOpen] = useState(readOpen);
  const s = q.data;
  const counts = useMemo(() => (s ? QUADS.filter((x) => s.status !== "few" || x === "S" || x === "W").map((x) => ({ q: x, n: s.points[x].length })) : []), [s]);
  // Task #616 rework 2 (live check of 12 Dec): an answer that failed left no tabs, so Overall / Mutual funds / Stocks disappeared with the error;
  // the tabs of the last answer stay, so the member can still switch.
  const lastTabs = useRef<SwotKind[] | null>(null);
  if (s?.tabs) lastTabs.current = s.tabs;
  if (!allowed) return null;
  if (q.error && (q.error.status === 401 || q.error.status === 403)) return null;
  const tabs = s?.tabs ?? lastTabs.current ?? [start];
  const toggle = () => { const o = !open; setOpen(o); keepOpen(o); };
  const upd = updatedText(s?.updatedAt);
  return (
    <section className="card aisw" id="ai-summary" aria-labelledby="aisw-h">
      <div className="aisw-top">
        <h2 id="aisw-h"><Icon name="spark" />AI summary</h2>
        <span className="aisw-upd">{upd ? `Updated ${upd}` : ""}{s?.wording === "pending" && <span className="aisw-pend" role="status"> · Wording the points…</span>}</span>
        {s && s.status !== "empty" && <button type="button" className="aisw-b aisw-fold" aria-expanded={open} aria-controls={open ? "aisw-body" : undefined} onClick={toggle}>{open ? "Show less" : "Show the summary"}<Icon name="chevronDown" /></button>}
      </div>
      {tabs.length > 1 && <div className="aisw-tabs" role="tablist" aria-label="Which holdings">
        {(["combined", "mf", "eq"] as SwotKind[]).filter((t) => tabs.includes(t)).map((t) => (
          <button key={t} type="button" role="tab" aria-selected={kind === t} className="aisw-tab" onClick={() => setKind(t)}>{KIND_NAME[t]}</button>))}
      </div>}
      {/* task #660 (02-2): after 10 s the wait says so, with Retry (it stayed on this line with no end) */}
      {q.isPending && <Waiting className="aisw-wait" aria-busy="true" retry={() => q.refetch()}>Reading your holdings and working out the summary…</Waiting>}
      {q.isError && <p className="aisw-note" role="alert">The summary could not be worked out just now. <button type="button" className="aisw-b" onClick={() => void q.refetch()}>Try again</button></p>}
      {s && s.status === "empty" && <div className="aisw-empty"><p>{s.message ?? "Add your holdings to get a summary."}</p>{addAction}</div>}
      {s && s.status !== "empty" && <>
        <p className="aisw-hl">{s.headline}</p>
        {!open && <p className="aisw-counts">{counts.map((c, i) => <Fragment key={c.q}>{i > 0 && ", "}<span className={`aisw-cnt aisw-c-${c.q}`}><Icon name={QUAD_ICON[c.q]} />{countWord(c.n, c.q)}</span></Fragment>)}</p>}
        {open && <div id="aisw-body" className="aisw-body"><Body s={s} goal={goal} setGoal={setGoal} /></div>}
      </>}
      <p className="aisw-disc">{s?.disclaimer ?? "Describes your holdings from their NAVs, filings and prices; not a recommendation. General information, not investment advice."}</p>
    </section>
  );
}
