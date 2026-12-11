// Console > Impact cards (Global Desk Part 15, task #643, docs/WORLD.md D97 to D104). Administrators only. The impact engine v2 in one place:
//   * the review queue: cards of top-tier events wait here before any reader sees them (readers keep the v1 card meanwhile). Each shows the card
//     as a reader would, the evidence ids, the provider, the prompt hash and the linter's result. Approve shows it as "AI-assisted · reviewed";
//     Reject (a reason is required) keeps it out for good. A card is approved or rejected once (the table's trigger holds this too);
//   * the kill switch (stops every AI call of the engine at once; the job carries on by rules) and the day's spend against the caps;
//   * the gate's thresholds, the tier criteria, the gold-set floors with CI's measured figures and the last nightly score;
//   * the last runs of world-classify and the latest cards of every status.
// Backend: finlit/world/impact_v2_api.py (role, sign-in code, Origin and CSRF checked; every change audited). Styles: wq-* (styles/world-quality.css)
// and wiv-* (styles/world-impact.css).
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { fmtDateTime } from "../../lib/format";
import type { ImpactV2 } from "../../lib/worldImpact";
import { ImpactV2View } from "../world/ImpactCardV2";
import "../../styles/world.css";
import "../../styles/world-quality.css";
import "../../styles/world-impact.css";

export type ReviewCard = {
  id: number; storyId: number; storyVersion: number; title: string; status: string; statusLabel: string; topTier: boolean; tier: string | null; engine: string;
  provider: string | null; promptHash: string; evidenceIds: string[]; reason: string | null; lintOk: boolean; lintProblems: { text: string; problem: string }[];
  reviewer: string | null; reviewedAt: string | null; reviewReason: string | null; createdAt: string | null; card: ImpactV2 | Record<string, never>; href: string;
};
type Score = Record<string, number | null>;
export type ImpactBoard = {
  asOf: string; engine: string; queue: ReviewCard[]; recent: ReviewCard[]; counts24h: Record<string, number>;
  events24h: { n?: number; rules?: number; router?: number; rules_only?: number; gated?: number; top?: number; dropped?: number };
  runs: { runAt: string | null; status: string; waiting: string; stories: number; rules: number; router: number; rulesOnly: number; dropped: number; gated: number;
    cards: Record<string, number>; calls: Record<string, number>; ms: number }[];
  spend: { day: string; caps: Record<string, number>; used: Record<string, number | null>; runCap: Record<string, number>; killed: string | null };
  gate: { relevance: number; sigma: number; sigmaTop: number; importanceTop: number; priorityTypes: string[] };
  criteria: string[];
  gold: { floors: Record<string, Score>; measured: Record<string, Score>; live: Record<string, Score | null> | null; liveAt: string | null };
  types: Record<string, string>;
};

const KEY = ["admin", "impact-cards"];
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const pct = (v: number | null | undefined) => (v == null ? "—" : `${(v * 100).toFixed(1)}%`);
const TASK_NAME: Record<string, string> = { classify: "Classify (batches of 25)", impact_card: "Impact cards" };

/** "12 of 40" for a task's calls today; "unknown" when Redis did not answer. Pure: tested. */
export const spendLine = (used: number | null | undefined, cap: number | undefined): string =>
  used == null ? "unknown (Redis did not answer: no AI call is made)" : `${used} of ${cap ?? "?"}`;

/** The card's own status as a chip tone. Pure: tested. */
export const statusTone = (s: string): string =>
  s === "approved" || s === "published" ? "wd-t-ok" : s === "review" ? "wd-t-warn" : s === "insufficient" ? "" : "wd-t-bad";

function Review({ c }: { c: ReviewCard }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const act = useMutation({
    mutationFn: (a: "approve" | "reject") => apiSend<ImpactBoard>("POST", `/api/world/admin/impact-cards/${c.id}/${a}`, { reason }),
    onSuccess: (d) => qc.setQueryData(KEY, d),
  });
  const card = c.card as ImpactV2;
  return (
    <li className="wiv-q">
      <p className="wiv-q-head">
        <a href={c.href} target="_blank" rel="noreferrer"><b>{c.title}</b></a>
        {c.topTier && <span className="wd-pill wd-t-warn">Top tier</span>}
        <span className="wq-detail">Card {c.id} · story {c.storyId} v{c.storyVersion} · {c.provider ?? "no provider"} · prompt {c.promptHash} · written {c.createdAt ? fmtDateTime(c.createdAt) : "—"}</span>
      </p>
      {card && "state" in card && <ImpactV2View v={{ ...card, ...(card.state === "card" ? { label: "Waiting for review", reviewed: false } : {}) } as ImpactV2} heading={4} />}
      <p className="wq-detail">Evidence ids: {c.evidenceIds.join(", ") || "none"} · linter: {c.lintOk ? "passed" : c.lintProblems.map((p) => p.problem).join("; ")}{c.reason ? ` · notes: ${c.reason}` : ""}</p>
      <div className="wiv-act">
        <label>Reason (required to reject)
          <input type="text" value={reason} maxLength={600} onChange={(e) => setReason(e.target.value)} placeholder="What is wrong with the card" />
        </label>
        <button className="btn primary" disabled={act.isPending} onClick={() => act.mutate("approve")}>Approve</button>
        <button className="btn" disabled={act.isPending || reason.trim().length < 4} onClick={() => act.mutate("reject")}>Reject</button>
      </div>
      {act.isError && <p className="wq-msg wq-msg-bad" role="alert">{msg(act.error)}</p>}
    </li>
  );
}

function Controls({ b }: { b: ImpactBoard }) {
  const qc = useQueryClient();
  const [why, setWhy] = useState("");
  const kill = useMutation({ mutationFn: (on: boolean) => apiSend<ImpactBoard>("POST", "/api/world/admin/impact-cards/kill", { on, reason: why }),
    onSuccess: (d) => qc.setQueryData(KEY, d) });
  const on = !!b.spend.killed;
  return (
    <section className="card acct-c wd-box wq-sec" aria-labelledby="wiv-ctl">
      <div className="wq-adm-head"><h3 id="wiv-ctl">Spend and the kill switch</h3>
        <span className={`wd-pill wd-pill-s ${on ? "wd-t-bad" : "wd-t-ok"}`}><i aria-hidden="true" />{on ? "AI calls stopped" : "AI calls allowed"}</span></div>
      <table className="wq-t">
        <thead><tr><th scope="col">Task</th><th scope="col">Calls today ({b.spend.day}, IST)</th><th scope="col">A run at most</th></tr></thead>
        <tbody>
          {Object.keys(b.spend.caps).map((t) => (
            <tr key={t}><th scope="row" data-l="Task" className="wq-c-name">{TASK_NAME[t] ?? t} <code>{t}</code></th>
              <td data-l="Calls today">{spendLine(b.spend.used[t], b.spend.caps[t])}</td><td data-l="A run at most" className="wq-num">{b.spend.runCap[t]}</td></tr>))}
        </tbody>
      </table>
      <p className="wq-asof">{on ? `${b.spend.killed}. The job still types every story by FinLit's rules; no card is written.` : "The day caps are set on the server (WORLD_V2_CLASSIFY_CAP, WORLD_V2_CARD_CAP); Redis down stops every call too."}</p>
      <div className="wiv-act">
        <label>Reason (kept in the audit log)<input type="text" value={why} maxLength={300} onChange={(e) => setWhy(e.target.value)} /></label>
        <button className={"btn" + (on ? " primary" : "")} disabled={kill.isPending} onClick={() => kill.mutate(!on)}>{on ? "Allow AI calls again" : "Stop all AI calls now"}</button>
      </div>
      {kill.isError && <p className="wq-msg wq-msg-bad" role="alert">{msg(kill.error)}</p>}
    </section>
  );
}

function Quality({ b }: { b: ImpactBoard }) {
  const e = b.events24h;
  const rows: [string, string, string][] = [
    ["Event-type accuracy", "events", "accuracy"], ["Entity-link precision", "links", "precision"], ["Entity-link recall", "links", "recall"],
    ["Cards: claims cited", "cards", "cited"], ["Cards: linter clean", "cards", "lint"],
  ];
  return (
    <section className="card acct-c wd-box wq-sec" aria-labelledby="wiv-q">
      <div className="wq-adm-head"><h3 id="wiv-q">Gate, tiers and the gold set</h3><span className="wq-asof">engine {b.engine}</span></div>
      <p className="wq-asof">Last 24 hours: {e.n ?? 0} stories typed ({e.rules ?? 0} by rules, {e.router ?? 0} by the router, {e.rules_only ?? 0} by rules while the router was not asked), {e.gated ?? 0} through the gate ({e.top ?? 0} top tier), {e.dropped ?? 0} entity ids dropped as not offered. Cards: {Object.entries(b.counts24h).map(([k, v]) => `${k} ${v}`).join(", ") || "none"}.</p>
      <p className="wq-asof">The gate: India relevance at least {b.gate.relevance}, and a factor move of at least {b.gate.sigma} standard deviations, a priority event type or a listed company named. Top tier (reviewed before readers see it): a move of {b.gate.sigmaTop} or more, or a desk importance of {b.gate.importanceTop} or more.</p>
      <ul className="wq-detail wiv-crit">{b.criteria.map((c) => <li key={c}>{c}</li>)}</ul>
      <table className="wq-t">
        <thead><tr><th scope="col">Gold set (300 stories)</th><th scope="col">Floor</th><th scope="col">Measured in CI</th><th scope="col">Last nightly run</th></tr></thead>
        <tbody>
          {rows.map(([label, part, k]) => (
            <tr key={label}><th scope="row" data-l="Gold set" className="wq-c-name">{label}</th>
              <td data-l="Floor" className="wq-num">{pct(b.gold.floors[part]?.[k])}</td>
              <td data-l="Measured in CI" className="wq-num">{pct(b.gold.measured[part]?.[k])}</td>
              <td data-l="Last nightly run" className="wq-num">{pct(b.gold.live?.[part]?.[k])}</td></tr>))}
        </tbody>
      </table>
      <p className="wq-asof">{b.gold.liveAt ? `Nightly score of ${fmtDateTime(b.gold.liveAt)} (world-gold).` : "No nightly score yet."} The classify answers are recorded (no live call in CI); the nightly score uses the same recordings until they are replaced with a live provider's.</p>
    </section>
  );
}

function Recent({ b }: { b: ImpactBoard }) {
  return (
    <section className="card acct-c wd-box wq-sec" aria-labelledby="wiv-r">
      <div className="wq-adm-head"><h3 id="wiv-r">Latest cards and runs</h3></div>
      <table className="wq-t">
        <thead><tr><th scope="col">Story</th><th scope="col">Status</th><th scope="col">Tier</th><th scope="col">Written</th><th scope="col">Review</th></tr></thead>
        <tbody>
          {b.recent.map((c) => (
            <tr key={c.id}>
              <th scope="row" data-l="Story" className="wq-c-name"><a href={c.href} target="_blank" rel="noreferrer">{c.title}</a><span className="wq-detail">{c.provider ?? "no provider"} · {c.evidenceIds.length} evidence ids{c.reason ? ` · ${c.reason}` : ""}</span></th>
              <td data-l="Status"><span className={`wd-pill wd-pill-s ${statusTone(c.status)}`}><i aria-hidden="true" />{c.statusLabel}</span></td>
              <td data-l="Tier">{c.tier ?? "—"}</td>
              <td data-l="Written">{c.createdAt ? fmtDateTime(c.createdAt) : "—"}</td>
              <td data-l="Review">{c.reviewer ? `${c.reviewer}, ${c.reviewedAt ? fmtDateTime(c.reviewedAt) : ""}${c.reviewReason ? `: ${c.reviewReason}` : ""}` : "—"}</td>
            </tr>))}
          {!b.recent.length && <tr><td colSpan={5}>No cards yet.</td></tr>}
        </tbody>
      </table>
      <table className="wq-t">
        <thead><tr><th scope="col">Run</th><th scope="col">Stories</th><th scope="col">Rules / router / rules only</th><th scope="col">Gated</th><th scope="col">Cards</th><th scope="col">Calls</th></tr></thead>
        <tbody>
          {b.runs.map((r) => (
            <tr key={(r.runAt ?? "") + r.ms}>
              <th scope="row" data-l="Run" className="wq-c-name">{r.runAt ? fmtDateTime(r.runAt) : "—"}<span className="wq-detail">{r.status}{r.waiting ? `: ${r.waiting}` : ""} · {r.ms} ms</span></th>
              <td data-l="Stories" className="wq-num">{r.stories}</td>
              <td data-l="Rules / router / rules only">{r.rules} / {r.router} / {r.rulesOnly}{r.dropped ? ` · ${r.dropped} ids dropped` : ""}</td>
              <td data-l="Gated" className="wq-num">{r.gated}</td>
              <td data-l="Cards">{Object.entries(r.cards).map(([k, v]) => `${k} ${v}`).join(", ") || "—"}</td>
              <td data-l="Calls">{Object.entries(r.calls).map(([k, v]) => `${k} ${v}`).join(", ") || "—"}</td>
            </tr>))}
          {!b.runs.length && <tr><td colSpan={6}>No run yet.</td></tr>}
        </tbody>
      </table>
    </section>
  );
}

export function ImpactReviewAdmin() {
  const q = useQuery({ queryKey: KEY, queryFn: () => apiGet<ImpactBoard>("/api/world/admin/impact-cards"), retry: false, refetchInterval: 120_000 });
  if (q.isLoading) return <div className="skeleton" style={{ height: 320 }} />;
  if (q.isError || !q.data) return <p className="formerr" role="alert">{msg(q.error)}</p>;
  const b = q.data;
  return (
    <div className="wq-adm">
      <p className="muted">The impact engine v2, as of {fmtDateTime(b.asOf)}: cards of top-tier events wait here for review before readers see them; readers keep the rule-based card meanwhile.</p>
      <section className="card acct-c wd-box wq-sec" aria-labelledby="wiv-queue">
        <div className="wq-adm-head"><h3 id="wiv-queue">Review queue ({b.queue.length})</h3></div>
        {b.queue.length ? <ul className="wiv-list">{b.queue.map((c) => <Review key={c.id} c={c} />)}</ul> : <p className="wq-asof">Nothing is waiting for review.</p>}
      </section>
      <Controls b={b} />
      <Quality b={b} />
      <Recent b={b} />
    </div>
  );
}
