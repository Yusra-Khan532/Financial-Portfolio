// Console > FinLit AI > Cost (the owner, 7 Dec 2026: "also its cost monitoring table"). What FinLit AI costs, from one row per answer written fresh for a
// member (backend ask_cost_log; repeats from the cache, the guard's replies and test questions cost nothing and are not counted): the totals (today, 7 days,
// the month and where it is heading), each engine side by side (cost per answer, thumbs up, stand-ins, its budget), day by day with the model, by kind of
// question, and the members whose questions cost the most. Perplexity's prices are its own; the others are worked out from the price lists. CSV for Excel.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ApiError, apiGet } from "../../lib/api";
import { ENGINES, INR_PER_USD, NAME, TYPE_LABEL, usd, type EngineId } from "./AskEngine";

type Total = { answers: number; cost: number; perAnswer: number | null };
export type CostDay = { day: string; engine: EngineId; model: string; answers: number; input: number; output: number; cacheRead: number; cacheWrite: number;
  webSearches: number; cost: number; exact: number; seconds: number | null; fellBack: number; members: number };
export type Costs = { days: number; since: string; today: string; byDay: CostDay[];
  totals: Partial<Record<EngineId, { today: Total; week: Total; month: Total; window: Total }>>;
  all: { today: Total; week: Total; month: Total; window: Total; projectedMonth: number };
  byType: { engine: EngineId; type: string; answers: number; cost: number; perAnswer: number | null; seconds: number | null }[];
  votes: Partial<Record<EngineId, { up: number; down: number }>>; heaviest: { member: string; plan: string | null; answers: number; cost: number }[];
  budgets: Partial<Record<EngineId, number>>; spentToday: Partial<Record<EngineId, number>>; keys?: Partial<Record<EngineId, boolean>> };

const RANGES = [7, 30, 90] as const;
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
export const inr = (dollars: number) => `₹${(dollars * INR_PER_USD).toLocaleString("en-IN", { maximumFractionDigits: dollars * INR_PER_USD < 10 ? 2 : 0 })}`;
const n = (v: number) => v.toLocaleString("en-IN");

/** Thumbs up as a share of all votes, in words ("—" with no votes). Pure: tested. */
export function upShare(v?: { up: number; down: number }): string {
  const all = (v?.up ?? 0) + (v?.down ?? 0);
  return all ? `${Math.round((v!.up / all) * 100)}% of ${all}` : "—";
}

/** The day-by-day table as CSV for Excel (the same columns as the server's costs.csv). Pure: tested. */
export function costCsv(rows: CostDay[]): string {
  const head = ["Day (IST)", "Engine", "Model", "Answers", "Tokens in", "Tokens out", "Cached tokens read", "Cache tokens written", "Web searches", "Cost (USD)",
    "Answers with the provider's own price", "Average seconds", "Answered after another engine failed", "Members"];
  const cell = (v: string | number | null) => { const t = v == null ? "" : String(v); return /[",\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
  return [head, ...rows.map((r) => [r.day, NAME[r.engine] ?? r.engine, r.model, r.answers, r.input, r.output, r.cacheRead, r.cacheWrite, r.webSearches, r.cost,
    r.exact, r.seconds, r.fellBack, r.members])].map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
}

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob(["﻿" + text], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function AskCost() {
  const [days, setDays] = useState<number>(30);
  const q = useQuery({ queryKey: ["ask-cost", days], queryFn: () => apiGet<Costs>(`/api/admin/ask-engine/costs?days=${days}`), retry: false });
  const c = q.data;
  const tile = (label: string, t?: Total, extra?: string) => <div className="acost-tile"><span className="muted">{label}</span>
    <b>{usd(t?.cost ?? 0)}</b><span>{inr(t?.cost ?? 0)} · {n(t?.answers ?? 0)} answer{t?.answers === 1 ? "" : "s"}{extra ? ` · ${extra}` : ""}</span></div>;
  return (
    <section className="card acct-c acost" aria-busy={q.isLoading}>
      <h2>FinLit AI cost</h2>
      <p className="muted">Every answer written fresh for a member, with what it cost. Repeats from the cache, the guard's replies and test questions cost nothing
        and are not counted. Perplexity reports its own price; Claude's and ChatGPT's are worked out from their price lists. Rupees at ₹{INR_PER_USD} a dollar.</p>
      <div className="acost-bar">
        <div role="group" aria-label="Period" className="acost-range">
          {RANGES.map((d) => <button key={d} type="button" className={"btn" + (days === d ? " primary" : "")} aria-pressed={days === d} onClick={() => setDays(d)}>Last {d} days</button>)}
        </div>
        <button type="button" className="btn" disabled={!c?.byDay.length} onClick={() => c && download(`finlit-ai-cost-${c.today}-${c.days}d.csv`, costCsv(c.byDay))}>Download CSV</button>
      </div>
      {q.isError && <p className="aeng-warn" role="alert">{msg(q.error)}</p>}
      {q.isLoading && <p className="muted" role="status">Loading…</p>}
      {c && <>
        <div className="acost-tiles" role="list" aria-label="Totals">
          <div role="listitem">{tile("Today", c.all.today)}</div>
          <div role="listitem">{tile("Last 7 days", c.all.week)}</div>
          <div role="listitem">{tile("This month so far", c.all.month)}</div>
          <div role="listitem"><div className="acost-tile"><span className="muted">This month at today's pace</span><b>{usd(c.all.projectedMonth)}</b><span>{inr(c.all.projectedMonth)}</span></div></div>
        </div>

        <div className="tw"><table className="acct-t acost-t"><caption>Each engine side by side ({c.days === 1 ? "today" : `last ${c.days} days`} for votes and stand-ins)</caption>
          <thead><tr><th scope="col">Engine</th><th scope="col">Today</th><th scope="col">7 days</th><th scope="col">This month</th><th scope="col">Per answer ({c.days} days)</th>
            <th scope="col">Thumbs up</th><th scope="col">Answered after another failed</th><th scope="col">Daily budget</th></tr></thead>
          <tbody>{ENGINES.map((e) => { const t = c.totals[e], cap = c.budgets[e], spent = c.spentToday[e] ?? 0;
            const fb = c.byDay.filter((r) => r.engine === e).reduce((s, r) => s + r.fellBack, 0);
            return <tr key={e}><th scope="row">{NAME[e]}{c.keys && !c.keys[e] ? <small className="muted"> (no key)</small> : null}</th>
              <td>{usd(t?.today.cost ?? 0)} <small className="muted">({t?.today.answers ?? 0})</small></td>
              <td>{usd(t?.week.cost ?? 0)} <small className="muted">({t?.week.answers ?? 0})</small></td>
              <td>{usd(t?.month.cost ?? 0)} <small className="muted">({t?.month.answers ?? 0})</small></td>
              <td>{t?.window.perAnswer != null ? `${usd(t.window.perAnswer)} (${inr(t.window.perAnswer)})` : "—"}</td>
              <td>{upShare(c.votes[e])}</td><td>{fb}</td>
              <td className={(cap && spent >= cap) || !cap ? "aeng-bad" : ""}>{cap ? `${usd(spent)} of $${cap}${spent >= cap ? ", resting" : ""}` : "No budget: does not answer"}</td></tr>; })}</tbody></table></div>

        {c.byDay.length === 0 ? <p className="muted">No answers in this period yet.</p> : <>
          <details className="acost-d" open={c.days <= 7}><summary>Day by day, with the model ({c.byDay.length} rows)</summary>
            <div className="tw"><table className="acct-t acost-t"><caption>Day by day (India time), by engine and model</caption>
              <thead><tr><th scope="col">Day</th><th scope="col">Engine</th><th scope="col">Model</th><th scope="col">Answers</th><th scope="col">Tokens in / out</th>
                <th scope="col">Web searches</th><th scope="col">Cost</th><th scope="col">Provider's own price</th><th scope="col">Seconds an answer</th><th scope="col">Members</th></tr></thead>
              <tbody>{c.byDay.map((r) => <tr key={`${r.day}-${r.engine}-${r.model}`}><th scope="row">{r.day}</th><td>{NAME[r.engine] ?? r.engine}</td><td>{r.model || "—"}</td>
                <td>{n(r.answers)}</td><td>{n(r.input + r.cacheRead)} / {n(r.output)}</td><td>{r.webSearches}</td><td>{usd(r.cost)}</td>
                <td>{r.exact === r.answers ? "All" : r.exact ? `${r.exact} of ${r.answers}` : "Estimated"}</td><td>{r.seconds ?? "—"}</td><td>{r.members}</td></tr>)}</tbody></table></div>
          </details>
          <details className="acost-d"><summary>By kind of question ({c.byType.length})</summary>
            <div className="tw"><table className="acct-t acost-t"><caption>By kind of question (the router's first type), last {c.days} days</caption>
              <thead><tr><th scope="col">Kind of question</th><th scope="col">Engine</th><th scope="col">Answers</th><th scope="col">Cost</th><th scope="col">Per answer</th><th scope="col">Seconds an answer</th></tr></thead>
              <tbody>{c.byType.map((r) => <tr key={`${r.type}-${r.engine}`}><th scope="row">{TYPE_LABEL[r.type] ?? (r.type === "other" ? "Other" : r.type)}</th><td>{NAME[r.engine] ?? r.engine}</td>
                <td>{n(r.answers)}</td><td>{usd(r.cost)}</td><td>{r.perAnswer != null ? usd(r.perAnswer) : "—"}</td><td>{r.seconds ?? "—"}</td></tr>)}</tbody></table></div>
          </details>
          {c.heaviest.length > 0 && <details className="acost-d"><summary>Members whose questions cost the most ({c.heaviest.length})</summary>
            <div className="tw"><table className="acct-t acost-t"><caption>Last {c.days} days</caption>
              <thead><tr><th scope="col">Member</th><th scope="col">Plan</th><th scope="col">Answers</th><th scope="col">Cost</th></tr></thead>
              <tbody>{c.heaviest.map((r) => <tr key={r.member}><th scope="row">{r.member}</th><td>{r.plan ?? "—"}</td><td>{n(r.answers)}</td><td>{usd(r.cost)} ({inr(r.cost)})</td></tr>)}</tbody></table></div>
          </details>}
        </>}
      </>}
    </section>
  );
}
