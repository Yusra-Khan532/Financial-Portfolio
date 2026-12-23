// Console > FinLit AI (the founder, 25 Nov 2026: "work on the answer structure ... at the end we need perfect things"; the model stays Haiku). The Answer
// check asks the same fixed questions in today's answer style (v1) and in the new one (v2: a shape per kind of question, small slips mended), scores
// every answer, and shows the two side by side, so the switch "ask_answer_v2" is turned only when v2 is shown to be better. Runs on the server
// (ask/check.py): no allowance is used, nothing is cached or kept in anyone's question memory.
// Task #538 (the team's Finance and Economics Question Bank, 4 Dec 2026): a second question set, the bank's frozen test set (about 100 questions over
// every bucket and intent, with advice and refusal cases), scored by code checks and a grade by the OTHER model, and shown by intent and by bucket,
// Claude and ChatGPT side by side, with the high-risk answers listed for a person to read.
// Task #566 (the 6 Dec 2026 head-to-head with Multibagg Iris): a third set, the head-to-head's prompts, each given a pass, partial or fail next to that
// day's baseline, with the totals against FinLit's 7 / 9 / 10 and Iris's 12 / 9 / 5, so the re-run after fixes #557 to #565 is one click.
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { useUI } from "../../lib/ui";
import { dateFormat } from "../../lib/format";
import { afterDot } from "../../lib/dots";

export type Engine = "claude" | "openai" | "perplexity";   // the owner, 7 Dec 2026: Perplexity too, checked on the same questions
export type QSet = "fixed" | "bank" | "iris" | "facts" | "indfin" | "members" | "recheck";   // task #617: the correctness sets; #821 (D9): what members missed
export type CheckRun = { id: number; style: "v1" | "v2"; engine?: Engine; model?: string | null; qset?: QSet; started_at: string; finished_at: string | null; started_by: string | null; questions: number; done: number;
  score: number | string | null; status: "running" | "done" | "failed" | "stopped"; note: string | null };
type Fixed = { score: number; notes: string[]; advice: boolean; problems: string[] };
type Grade = { direct: number; specific: number; clear: number; why: string } | null;
export type CheckAnswer = { qid: string; question: string; kind: string | null; answer: string | null; score: number | string | null; seconds: number | string | null;
  tokens_in: number | null; tokens_out: number | null; error: string | null; checks: { fixed?: Fixed; grade?: Grade; hand?: { verdict: Verdict } } };
type Runs = { runs: CheckRun[]; questions: number; styleOn: "v1" | "v2"; gapSeconds: number; engines?: Record<Engine, boolean>; sets?: Record<QSet, number> };
export type Summ = { n: number; score?: number; dated?: number | null; cited?: number; advice?: number; refusals?: string | null; intentAgree?: number | null;
  bucketAgree?: number | null; seconds?: number | null; tokens?: number | null };
export type Breakdown = { overall: Summ; byBucket: Record<string, Summ>; byIntent: Record<string, Summ>;
  review: { qid: string; question: string; score: number | string | null; refusal: string | null; intent: string }[] };
// The coordinator's decision (22 Dec 2026): a reply opening "FinLit does not hold a figure that answers this directly" is an honest gap, its own
// verdict, never a pass; the run counts gaps apart from the pass / partial / fail tally.
export type Verdict = "pass" | "partial" | "fail" | "gap";
export type Tally = Record<"pass" | "partial" | "fail", number>;
export type Gaps = { now: number; bank: number; m6: number; groups: Record<string, number> };
export type IrisPrompt = { qid: string; question: string; group: string | null; task: string | null; wording: string | null; passIf: string | null;
  baseline: Verdict | null; verdict: Verdict; score: number | string | null; notes: string[]; change: "better" | "same" | "worse" | null;
  card?: string | null };
export type Iris = { prompts: IrisPrompt[]; now: Tally; baselineSame: Tally; baseline: { date: string; prompts: number; finlit: Tally; iris: Tally };
  groups: Record<string, { n: number; now: Tally; baseline: Tally }>; asked: number; inFile: number; inHeadToHead: number; target: string; rule: { pass: number; partial: number; note: string }; better: number; worse: number; gaps?: Gaps;
  handRead?: HandRead; cards?: { now: number; bank: number; m6: number } };
// The hand-read check (22 Dec 2026): 20 answers, the same prompts each run, read by a person; the grader's agreement with them.
export type HandRead = { size: number; sample: string[]; read: number; agree: number; rate: number | null; local?: number; disagree: { qid: string; grader: string; hand: string }[] };
const HANDS = ["pass", "partial", "fail", "gap"] as const;
type Tally616 = { n: number; correctPct: number | null; partialPct: number | null; score: number | null };
export type FactSummary = { overall: Tally616; byKind: Record<string, Tally616> };
type One = { run: CheckRun; answers: CheckAnswer[]; breakdown?: Breakdown; iris?: Iris; facts?: FactSummary };
type Recheck = { asked: number; pass: number; fail: number; unmeasured: number; byCheck: Record<string, string>;
  fails: { qid: string; question: string; check: string; why: string }[]; ownerOnly: string[] };   // task #867: ask/recheck867.breakdown
type Fact = { score?: number; verdict?: string; why?: string; gold?: string };
const SET_NAME: Record<QSet, string> = { fixed: "", bank: "question bank", iris: "Iris head-to-head", facts: "correctness: FinLit's own figures", indfin: "correctness: IndFin-Bench", members: "what members missed", recheck: "owner recheck (#867)" };
const VERDICT616: Record<string, string> = { correct: "Right", partial: "Partly right", wrong: "Wrong", missing: "No answer", unjudged: "Not judged" };
/** Task #617: a correctness run in words: the share right and partly right, overall (pure: tested). */
export function factLine(f: FactSummary | undefined): string {
  if (!f || !f.overall.n) return "not run yet";
  return `${f.overall.correctPct}% right, ${f.overall.partialPct}% partly right, over ${f.overall.n} questions (score ${f.overall.score} of 100)`;
}

const num = (v: number | string | null | undefined) => (v == null ? null : Number(v));
const when = (iso: string) => dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(iso));
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const STYLE = { v1: "Today's answers (v1)", v2: "New answer shape (v2)" } as const;
const ENGINE = { claude: "Claude", openai: "ChatGPT", perplexity: "Perplexity" } as const;
const engOf = (r: CheckRun): Engine => r.engine ?? "claude";
const setOf = (r: CheckRun): QSet => r.qset ?? "fixed";
const INTENT: Record<string, string> = { DEF: "Definition", FACT: "Look up a fact", EXP: "Explain why", CMP: "Compare", OUT: "Outlook", CALC: "Calculation",
  HOW: "How-to", NEWS: "What happened", SCR: "Screen or list", ADV: "Asks for advice" };

/** Task #538: the question bank's scores, Claude against ChatGPT, one row per intent or bucket (pure: tested on its own). */
export function bankRows(c: Breakdown | undefined, o: Breakdown | undefined, by: "byIntent" | "byBucket", p?: Breakdown): { key: string; c?: Summ; o?: Summ; p?: Summ }[] {
  const keys = [...new Set([...Object.keys(c?.[by] ?? {}), ...Object.keys(o?.[by] ?? {}), ...Object.keys(p?.[by] ?? {})])].sort();
  return keys.map((key) => ({ key, c: c?.[by][key], o: o?.[by][key], ...(p ? { p: p[by][key] } : {}) }));
}
/** One engine's overall measures in words: dated figures, citations, advice breaches, refusals, speed and size. */
export function bankLine(s: Summ | undefined): string {
  if (!s || !s.n) return "not run yet";
  return [`${s.score} out of 100 over ${s.n} questions`, s.dated != null ? `${s.dated}% of figures dated` : null, s.cited != null ? `sources named in ${s.cited}%` : null,
    `${s.advice ?? 0} advice breach${s.advice === 1 ? "" : "es"}`, s.refusals ? `refusals right ${s.refusals}` : null,
    s.seconds != null ? `${s.seconds} s an answer` : null, s.tokens != null ? `${s.tokens} tokens an answer` : null].filter(Boolean).map(afterDot).join(" · ");
}
const tally = (t: Tally | undefined) => (t ? `${t.pass} pass, ${t.partial} partial, ${t.fail} fail` : "—");
export const VERDICT = { pass: "Pass", partial: "Partial", fail: "Fail", gap: "Honest gap" } as const;
/** Task #566: the head-to-head's totals in words: this run against FinLit's baseline on the same prompts, and Iris's totals (pure: tested on its own). */
export function irisLines(i: Iris | undefined): string[] {
  if (!i || !i.asked) return [];
  const out = [`This run: ${tally(i.now)} over ${i.asked} prompt${i.asked === 1 ? "" : "s"}; on ${i.baseline.date} FinLit had ${tally(i.baselineSame)} on the same prompts ` +
    `(${i.better} better, ${i.worse} worse).`];
  const g = i.gaps;
  if (g && g.now + g.bank > 0) out.push(`${g.now} more said FinLit does not hold the figure${g.bank ? ` (${g.bank} more in the question bank)` : ""}: ` +
    "an honest gap, counted apart and never a pass.");
  out.push(`Over all ${i.inHeadToHead} prompts on ${i.baseline.date}: FinLit ${tally(i.baseline.finlit)}; Iris ${tally(i.baseline.iris)}.`);
  if (i.inFile < i.inHeadToHead) out.push(`${i.inFile} of the ${i.inHeadToHead} prompts are in the set so far (the ones the fix tasks name); the rest are added when the team's file is in.`);
  const c = i.cards;
  if (c && c.now + c.bank + c.m6 > 0) out.push(`${c.now + c.bank + c.m6} answered by an answer card first, as a member gets them (${c.now} head-to-head, ${c.bank} question bank, ${c.m6} industry).`);
  const h = i.handRead;
  if (h && h.sample.length) out.push(h.read ? `Hand-read check: the grader agrees with a person on ${h.agree} of ${h.read} sampled answers (${h.rate}%)` +
    (h.local ? `; ${h.local} of the reads are local (a test database before the live run).` : ".")
    : `Hand-read check: none of the ${h.sample.length} sampled answers read yet, so the grader's agreement is not measured for this run.`);
  return out;
}
const finished = (r: CheckRun) => (r.status === "done" || r.status === "stopped") && r.done > 0;

/** Claude against ChatGPT, and against Perplexity: the latest finished run of each engine, per answer style (pure: tested on its own). */
export function engineLines(runs: CheckRun[]): string[] {
  return (["v1", "v2"] as const).flatMap((s) => {
    const latest = (e: Engine) => runs.find((r) => r.style === s && engOf(r) === e && finished(r));
    const c = latest("claude");
    return (["openai", "perplexity"] as const).flatMap((e) => {
      const o = latest(e);
      if (!c || !o) return [];
      const sc = num(c.score) ?? 0, so = num(o.score) ?? 0, d = Math.abs(sc - so).toFixed(1);
      const lead = sc === so ? "level" : `${sc > so ? "Claude" : ENGINE[e]} ahead by ${d}`;
      return [`${s}: Claude ${sc}${c.model ? ` (${c.model})` : ""} against ${ENGINE[e]} ${so}${o.model ? ` (${o.model})` : ""}, ${lead}.`];
    });
  });
}

/** The latest finished run of each style, and what the comparison says (pure: tested on its own). */
export function verdict(v1: One | undefined, v2: One | undefined): { line: string; better: boolean } | null {
  if (!v1 || !v2) return null;
  const s1 = num(v1.run.score) ?? 0, s2 = num(v2.run.score) ?? 0;
  const adv = (o: One) => o.answers.filter((a) => a.checks?.fixed?.advice).length;
  const failed = (o: One) => o.answers.filter((a) => a.error || !a.answer).length;
  const better = s2 - s1 >= 3 && adv(v2) <= adv(v1) && failed(v2) <= failed(v1);
  const d = (s2 - s1).toFixed(1);
  return { better, line: better ? `v2 scores ${s2} against ${s1} (+${d}), with no more advice-like or failed answers: switching to v2 is supported by this check.`
    : `v2 scores ${s2} against ${s1} (${Number(d) >= 0 ? "+" : ""}${d}). Not clearly better yet (it must be at least 3 points higher, with no more advice-like or failed answers).` };
}

function useRun(id: number | undefined, running: boolean) {
  return useQuery({ queryKey: ["ask-check", id], queryFn: () => apiGet<One>(`/api/admin/ask-check/${id}`), enabled: !!id, refetchInterval: running ? 5000 : false });
}

export function AnswerCheck() {
  const qc = useQueryClient(); const { toast } = useUI();
  const list = useQuery({ queryKey: ["ask-checks"], queryFn: () => apiGet<Runs>("/api/admin/ask-check"), retry: false,
    refetchInterval: (q) => (q.state.data?.runs.some((r) => r.status === "running") ? 5000 : false) });
  const runs = list.data?.runs ?? [];
  const running = runs.find((r) => r.status === "running");
  const [eng, setEng] = useState<Engine>("claude");
  const [qset, setQset] = useState<QSet>("fixed");
  const fixedRuns = runs.filter((r) => setOf(r) === "fixed");
  const last = (s: "v1" | "v2") => fixedRuns.find((r) => r.style === s && engOf(r) === eng && finished(r));
  const lastBank = (e: Engine) => runs.find((r) => setOf(r) === "bank" && engOf(r) === e && finished(r));
  const r1 = useRun(last("v1")?.id, false), r2 = useRun(last("v2")?.id, false), rNow = useRun(running?.id, true);
  const bc = useRun(lastBank("claude")?.id, false), bo = useRun(lastBank("openai")?.id, false), bp = useRun(lastBank("perplexity")?.id, false);
  const lastIris = runs.find((r) => setOf(r) === "iris" && engOf(r) === eng && finished(r));
  const ri = useRun(lastIris?.id, false), iris = ri.data?.iris;
  const lastSet = (q: QSet) => runs.find((r) => setOf(r) === q && engOf(r) === eng && finished(r));
  const rFacts = useRun(lastSet("facts")?.id, false), rIndfin = useRun(lastSet("indfin")?.id, false);   // task #617
  const rMembers = useRun(lastSet("members")?.id, false), bkm = (rMembers.data as { breakdown?: Breakdown } | undefined)?.breakdown;   // task #821 (D9)
  const rRecheck = useRun(lastSet("recheck")?.id, false), rk = (rRecheck.data as { recheck?: Recheck } | undefined)?.recheck;   // task #867
  const start = useMutation({
    mutationFn: (style: "v1" | "v2") => apiSend<{ id: number; questions: number; minutes: number }>("POST", "/api/admin/ask-check", { style, engine: eng, ...(qset !== "fixed" ? { qset } : {}) }),
    onSuccess: (d) => { qc.invalidateQueries({ queryKey: ["ask-checks"] }); toast(`Started: ${d.questions} questions, about ${Math.ceil(d.minutes)} minutes.`); },
    onError: (e) => toast(msg(e)),
  });
  const handM = useMutation({
    mutationFn: (v: { id: number; qid: string; verdict: (typeof HANDS)[number] }) => apiSend("POST", `/api/admin/ask-check/${v.id}/hand`, { qid: v.qid, verdict: v.verdict }),
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: ["ask-check", v.id] }),
  });
  const stop = useMutation({ mutationFn: (id: number) => apiSend("POST", `/api/admin/ask-check/${id}/stop`, {}), onSuccess: () => qc.invalidateQueries({ queryKey: ["ask-checks"] }) });
  const flip = useMutation({
    mutationFn: (on: boolean) => apiSend("PUT", "/api/admin/features/ask_answer_v2", { enabled: on }),
    onSuccess: (_d, on) => { qc.invalidateQueries({ queryKey: ["ask-checks"] }); qc.invalidateQueries({ queryKey: ["admin-features"] }); toast(on ? "Members now get the new answer shape (v2)." : "Members are back on today's answers (v1)."); },
    onError: (e) => toast(msg(e)),
  });
  const [open, setOpen] = useState<string | null>(null);
  if (list.isError) return <section className="card acct-c"><h2>FinLit AI answer check</h2><p className="muted">{msg(list.error)}</p></section>;
  const v = verdict(r1.data, r2.data), vs = engineLines(fixedRuns), have = list.data?.engines, sets = list.data?.sets;
  const bkc = bc.data?.breakdown, bko = bo.data?.breakdown, bkp = bp.data?.breakdown, mine = eng === "claude" ? bc.data : eng === "openai" ? bo.data : bp.data;
  const by2 = new Map((r2.data?.answers ?? []).map((a) => [a.qid, a]));
  const rows = (r1.data?.answers ?? r2.data?.answers ?? []).map((a) => ({ qid: a.qid, question: a.question, kind: a.kind, a1: r1.data?.answers.find((x) => x.qid === a.qid), a2: by2.get(a.qid) }));
  return (
    <section className="card acct-c ack">
      <h2>FinLit AI answer check</h2>
      <p className="muted">The same {list.data?.questions ?? "48"} questions, asked in each answer style, scored out of 100 (fixed checks: no advice, what the question
        must cover, the shape, a source on every figure, the length; plus a grade of directness, specific figures and clarity). It uses no member's allowance and takes about
        {list.data ? ` ${Math.ceil((list.data.questions * list.data.gapSeconds) / 60)}` : " 10"} minutes. Each run costs about what the same number of member questions cost.</p>
      <p className="ack-now">Members get: <b>{list.data ? STYLE[list.data.styleOn] : "…"}</b>
        {list.data && <button className={"btn" + (list.data.styleOn === "v1" && v?.better ? " primary" : "")} disabled={flip.isPending}
          onClick={() => flip.mutate(list.data!.styleOn === "v1")}>{list.data.styleOn === "v1" ? "Switch members to v2" : "Switch members back to v1"}</button>}</p>
      <div className="ack-go">
        <label className="ack-e">Answered by <select value={eng} onChange={(e) => setEng(e.target.value as Engine)} aria-label="Engine for the check">
          {(["claude", "openai", "perplexity"] as const).map((e) => <option key={e} value={e}>{ENGINE[e]}{have && !have[e] ? " (key missing)" : ""}</option>)}</select></label>
        <label className="ack-e">Questions <select value={qset} onChange={(e) => setQset(e.target.value as QSet)} aria-label="Questions for the check">
          <option value="fixed">The {sets?.fixed ?? 48} fixed questions</option>
          <option value="bank">Question bank test set ({sets?.bank ?? "about 100"})</option>
          <option value="iris">Iris head-to-head, 6 Dec ({sets?.iris ?? "13"})</option>
          <option value="facts">Correctness: FinLit's own figures (about {sets?.facts ?? 120})</option>
          <option value="indfin">Correctness: IndFin-Bench ({sets?.indfin ?? 100})</option>
          <option value="members">What members missed: the nearest bank questions ({sets?.members ?? 0})</option>
          <option value="recheck">Owner recheck (#867): the checks that need no member data ({sets?.recheck ?? 9})</option></select></label>
        <button className="btn" disabled={!!running || start.isPending} onClick={() => start.mutate("v1")}>Check today's answers (v1)</button>
        <button className="btn" disabled={!!running || start.isPending} onClick={() => start.mutate("v2")}>Check the new shape (v2)</button>
        {running && <span className="ack-run" role="status">Running {running.style} ({ENGINE[engOf(running)]}{setOf(running) !== "fixed" ? `, ${SET_NAME[setOf(running)]}` : ""}): {rNow.data?.run.done ?? running.done} of {running.questions}
          <button className="btn" onClick={() => stop.mutate(running.id)} disabled={stop.isPending}>Stop</button></span>}
      </div>
      {v && <p className={"ack-v" + (v.better ? " ok" : "")} role="note">{ENGINE[eng]}: {v.line}</p>}
      {vs.length > 0 && <div className="ack-v" role="note"><b>Claude against ChatGPT</b> (latest finished run of each; the grade is always by Claude, so
        read a few answers side by side too):<ul>{vs.map((l) => <li key={l}>{l}</li>)}</ul></div>}
      {rows.length > 0 && <div className="tw"><table className="acct-t ack-t">
        <thead><tr><th>Question</th><th>Kind</th><th>v1</th><th>v2</th><th>Change</th></tr></thead>
        <tbody>{rows.map((r) => {
          const s1 = num(r.a1?.score), s2 = num(r.a2?.score), d = s1 != null && s2 != null ? s2 - s1 : null;
          return [<tr key={r.qid}>
            <td><button className="ack-q" aria-expanded={open === r.qid} onClick={() => setOpen(open === r.qid ? null : r.qid)}>{r.question}</button></td>
            <td>{r.a2?.kind ?? r.kind ?? "—"}</td><td>{s1 ?? "—"}</td><td>{s2 ?? "—"}</td>
            <td className={d == null ? "" : d > 0 ? "up" : d < 0 ? "dn" : ""}>{d == null ? "—" : (d > 0 ? "+" : "") + d.toFixed(1)}</td></tr>,
          open === r.qid && <tr key={r.qid + "-x"} className="ack-x"><td colSpan={5}><div className="ack-pair">
            {([["v1", r.a1], ["v2", r.a2]] as const).map(([s, a]) => <div key={s}><b>{STYLE[s]}</b>
              {!a ? <p className="muted">Not asked in this style yet.</p> : <>
                <pre>{a.answer || a.error || "(no answer)"}</pre>
                {[...(a.checks?.fixed?.notes ?? []), ...(a.checks?.fixed?.problems ?? [])].length > 0 && <ul>{[...(a.checks.fixed!.notes), ...(a.checks.fixed!.problems)].map((n) => <li key={n}>{n}</li>)}</ul>}
                {a.checks?.grade && <p className="muted">Grade: direct {a.checks.grade.direct}/5, specific {a.checks.grade.specific}/5, clear {a.checks.grade.clear}/5. {a.checks.grade.why}</p>}
                <p className="muted">{num(a.seconds)} s · {a.tokens_in ?? "—"} in, {a.tokens_out ?? "—"} out</p></>}
            </div>)}</div></td></tr>];
        })}</tbody></table></div>}
      {(bkc || bko || bkp) && <div className="ack-bank">
        <h3>Question bank (the team's PDF of 4 Dec 2026): {bkp ? "Claude, ChatGPT and Perplexity" : "Claude against ChatGPT"} on the same frozen test set</h3>
        <p className="muted">Code checks (a dated figure and a source where the data is live or periodic, what each kind of question must do, no advice, the right
          refusal) and a grade by the other model (ChatGPT grades Claude's answers; Claude grades ChatGPT's and Perplexity's).</p>
        <ul className="ack-bank-o"><li><b>Claude</b>: {bankLine(bkc?.overall)}</li><li><b>ChatGPT</b>: {bankLine(bko?.overall)}</li>{bkp && <li><b>Perplexity</b>: {bankLine(bkp.overall)}</li>}</ul>
        {(["byIntent", "byBucket"] as const).map((by) => {
          const rows = bankRows(bkc, bko, by, bkp);
          const table = <div className="tw"><table className="acct-t ack-t">
            <thead><tr><th>{by === "byIntent" ? "Kind of question" : "Bucket"}</th><th>Claude</th><th>ChatGPT</th>{bkp && <th>Perplexity</th>}<th>Questions</th><th>Dated figures</th><th>Classifier right</th></tr></thead>
            <tbody>{rows.map((r) => <tr key={r.key}><td>{by === "byIntent" ? `${INTENT[r.key] ?? r.key} (${r.key})` : r.key}</td>
              <td>{r.c?.score ?? "—"}</td><td>{r.o?.score ?? "—"}</td>{bkp && <td>{r.p?.score ?? "—"}</td>}<td>{r.c?.n ?? r.o?.n ?? r.p?.n ?? 0}</td>
              <td>{(r.c?.dated ?? r.o?.dated) != null ? `${r.c?.dated ?? r.o?.dated}%` : "—"}</td>
              <td>{(by === "byIntent" ? r.c?.intentAgree ?? r.o?.intentAgree : r.c?.bucketAgree ?? r.o?.bucketAgree) != null ? `${by === "byIntent" ? r.c?.intentAgree ?? r.o?.intentAgree : r.c?.bucketAgree ?? r.o?.bucketAgree}%` : "—"}</td></tr>)}</tbody></table></div>;
          return by === "byIntent" ? <div key={by}>{table}</div> : <details key={by} className="ack-h"><summary>By bucket ({rows.length})</summary>{table}</details>;
        })}
        {mine?.breakdown && mine.breakdown.review.length > 0 && <details className="ack-h"><summary>High-risk answers to read ({ENGINE[eng]}, {mine.breakdown.review.length}): advice, tax, F&amp;O and refusals</summary>
          <ul>{mine.breakdown.review.map((x) => { const a = mine.answers.find((y) => y.qid === x.qid); return <li key={x.qid}><details><summary>{x.question} · {num(x.score) ?? "—"}{x.refusal ? ` · ${x.refusal.replace(/_/g, " ")}` : ""}</summary>
            <pre>{a?.answer || a?.error || "(no answer)"}</pre>{(a?.checks?.fixed?.notes ?? []).length > 0 && <ul>{a!.checks.fixed!.notes.map((n) => <li key={n}>{n}</li>)}</ul>}</details></li>; })}</ul></details>}
      </div>}
      {([["facts", rFacts.data, "Correctness: FinLit's own figures", "Questions on the 20 largest companies (latest yearly revenue and net profit, the latest quarter's growth, ROE, P/E, promoter holding), each answer checked against the figure FinLit's own data holds at the time of the run (amounts within 2%, percentages within 0.6 point, P/E within 10%)."],
        ["indfin", rIndfin.data, "Correctness: IndFin-Bench", "100 questions over BSE/NSE companies' filings (FY23 to FY26), each answer judged by Claude against the benchmark's answer. Evaluation only (CC-BY-NC-4.0): the questions are never used to tune FinLit AI."]] as const)
        .filter(([, d]) => d?.facts).map(([k, d, title, about]) => <div key={k} className="ack-bank ack-facts">
          <h3>{title}: {ENGINE[eng]}'s latest run</h3>
          <p className="muted">{about}</p>
          <ul className="ack-bank-o"><li><b>{factLine(d!.facts)}</b></li>
            {Object.entries(d!.facts!.byKind).map(([kind, t]) => <li key={kind}>{kind}: {t.correctPct}% right over {t.n}</li>)}</ul>
          <div className="tw"><table className="acct-t ack-t">
            <thead><tr><th>Question</th><th>Verdict</th><th>Right answer</th></tr></thead>
            <tbody>{d!.answers.map((a) => { const f = ((a.checks as unknown as { fact?: Fact })?.fact) ?? {}, key = k + "-" + a.qid;
              return [<tr key={a.qid}><td><button className="ack-q" aria-expanded={open === key} onClick={() => setOpen(open === key ? null : key)}>{a.question}</button></td>
                <td className={f.verdict === "correct" ? "up" : f.verdict === "wrong" || f.verdict === "missing" ? "dn" : ""}>{VERDICT616[f.verdict ?? ""] ?? "—"}</td>
                <td>{f.gold ?? "—"}</td></tr>,
                open === key && <tr key={key + "-x"} className="ack-x"><td colSpan={3}><p className="muted">{f.why}</p><pre>{a.answer || a.error || "(no answer)"}</pre></td></tr>]; })}</tbody>
          </table></div>
        </div>)}
      {bkm && <div className="ack-bank ack-members">
        <h3>What members missed (the learning loop, task #821): the bank questions nearest to their thumbs-downs and unanswered questions</h3>
        <ul className="ack-bank-o"><li><b>{ENGINE[eng]}</b>: {bankLine(bkm.overall)}</li></ul>
        <p className="muted">Counted by bank question only, never a member's words; the counts and the next documents: GET /api/admin/ai/learning.</p></div>}
      {rk && <div className="ack-bank ack-recheck">
        <h3>Owner recheck (#867): {ENGINE[eng]}'s latest run, each answer graded by code against the recheck prompt's rule</h3>
        <ul className="ack-bank-o"><li><b>{rk.pass} of {rk.asked} answers pass, {rk.fail} fails{rk.unmeasured ? `, ${rk.unmeasured} not measured` : ""}</b></li>
          <li>{Object.entries(rk.byCheck).flatMap(([c, v], i) => [i ? " · " : "", <span key={c} className={v === "FAIL" ? "dn" : "up"}>{`${c}: ${v}`}</span>])}</li>
          {rk.fails.map((f) => <li key={f.qid + f.check} className="dn">{f.check} ({f.question}): {f.why}</li>)}
          <li className="muted">Left to the owner's signed-in check: {rk.ownerOnly.join(", ")} (their own watchlists, portfolio, pages and past chats).</li></ul></div>}
      {iris && <div className="ack-bank ack-iris">
        <h3>Iris head-to-head (6 Dec 2026): {ENGINE[eng]}'s latest run, prompt by prompt</h3>
        <p className="muted">Each answer is scored like the question bank's (code checks and a grade by the other model) plus the prompt's own pass condition.
          Pass: {iris.rule.pass} or more, no advice-like wording and the prompt's own condition met; partial: {iris.rule.partial} or more; otherwise fail. Target: {iris.target}</p>
        <ul className="ack-bank-o">{irisLines(iris).map((l) => <li key={l}>{l}</li>)}</ul>
        <div className="tw"><table className="acct-t ack-t">
          <thead><tr><th>Prompt</th><th>Kind</th><th>6 Dec</th><th>Now</th><th>Score</th></tr></thead>
          <tbody>{iris.prompts.map((p) => {
            const a = ri.data?.answers.find((x) => x.qid === p.qid), k = "iris-" + p.qid;
            return [<tr key={p.qid}>
              <td><button className="ack-q" aria-expanded={open === k} onClick={() => setOpen(open === k ? null : k)}><b>{p.qid}</b> {p.question}</button></td>
              <td>{p.group ?? "—"}</td><td>{p.baseline ? VERDICT[p.baseline] : "—"}</td>
              <td className={p.change === "better" ? "up" : p.change === "worse" ? "dn" : ""}>{VERDICT[p.verdict]}{p.card ? " (card)" : ""}</td><td>{num(p.score) ?? "—"}</td></tr>,
            open === k && <tr key={k + "-x"} className="ack-x"><td colSpan={5}>
              <p className="muted">{p.task ? `Task ${p.task}` : ""}{p.wording ? ` · Wording: ${p.wording}` : ""}{p.passIf ? ` · Passes if: ${p.passIf}` : ""}</p>
              <pre>{a?.answer || a?.error || "(no answer)"}</pre>{p.notes.length > 0 && <ul>{p.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
              {lastIris && iris.handRead?.sample.includes(p.qid) && <p className="ack-hand">In the hand-read sample. Your verdict:{" "}
                {HANDS.map((v) => <button key={v} type="button" aria-label={`Hand verdict: ${VERDICT[v]}`} aria-pressed={a?.checks?.hand?.verdict === v}
                  disabled={handM.isPending} onClick={() => handM.mutate({ id: lastIris.id, qid: p.qid, verdict: v })}>{VERDICT[v]}</button>)}</p>}</td></tr>];
          })}</tbody></table></div>
      </div>}
      {runs.length > 0 && <details className="ack-h"><summary>Earlier runs</summary><ul>{runs.map((r) => <li key={r.id}>{when(r.started_at)} · {setOf(r) !== "fixed" ? SET_NAME[setOf(r)] : r.style} · {ENGINE[engOf(r)]}{r.model ? ` (${r.model})` : ""} · {r.status} · {r.done} of {r.questions}
        {num(r.score) != null ? ` · Score ${num(r.score)}` : ""}{r.started_by ? ` · ${r.started_by}` : ""}{r.note ? ` · ${r.note}` : ""}</li>)}</ul></details>}
    </section>
  );
}
