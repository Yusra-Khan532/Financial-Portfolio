// Console > FinLit AI > Engine (the founder, 3 Dec 2026: "make a button of the admin's console"): who answers members' questions. The owner, 7 Dec 2026:
// "i have to also check the perpexility in our AI ... put option in backend of switching and multipl model working ... also its cost monitoring table"
// and "that should also work on our rules which are set over others". Three engines (Claude, ChatGPT, Perplexity), each with its model; one engine for
// everyone, a split by members (each member always gets the same one), or the engine by the kind of question; who stands in, in turn, when one fails
// before any text is written; a daily budget per engine. Every engine gets the same rules, the same tools and the same FinLit data, and the same checks
// run on every answer (backend ask/engine.py). Claude only is the default. The cost table is AskCost.tsx, below this card.
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { useUI } from "../../lib/ui";
import { dateFormat } from "../../lib/format";

export type EngineId = "claude" | "openai" | "perplexity";
export type Mode = EngineId | "both" | "split" | "route";
export const ENGINES: EngineId[] = ["claude", "openai", "perplexity"];
export const NAME: Record<EngineId, string> = { claude: "Claude", openai: "ChatGPT", perplexity: "Perplexity" };
export const KEY_NAME: Record<EngineId, string> = { claude: "ANTHROPIC_API_KEY", openai: "OPENAI_API_KEY", perplexity: "PERPLEXITY_API_KEY" };
type Day = { questions?: number; input?: number; output?: number; cache_read?: number; cache_write?: number; web_searches?: number; fell_back?: number; model: string | null; cost: number };
type Price = [number, number, number];
export type EngineState = { mode: Mode; share: number; fallback: boolean; openaiModel: string; claudeSelected: string; perplexityModel?: string;
  shares?: Record<EngineId, number>; routes?: Record<string, EngineId>; order?: EngineId[]; budgets?: Partial<Record<EngineId, number>>;
  updatedBy?: string | null; updatedAt?: string | null; keys: Partial<Record<EngineId, boolean>>; claudeModel: string; claudeDefault: string; claudeModels: string[];
  openaiModels: string[]; openaiDefault: string; openaiModelInUse: string; perplexityModels?: string[]; perplexityDefault?: string; perplexityModelInUse?: string;
  prices: Record<string, Price>; webPrices?: Partial<Record<EngineId, number>>; routeTypes?: string[]; usable?: EngineId[];
  blocked?: Partial<Record<EngineId, "no_budget" | "spend_unknown" | "budget">>; today: Partial<Record<EngineId, Day>> };
export type Form = { mode: Mode; share: number; fallback: boolean; openaiModel: string; claudeSelected: string; perplexityModel: string;
  shares: Record<EngineId, number>; routes: Record<string, EngineId>; order: EngineId[]; budgets: Partial<Record<EngineId, number>> };

const MODES: [Mode, string, string][] = [
  ["claude", "Claude only", "Every answer by Claude."],
  ["openai", "ChatGPT only", "Every answer by ChatGPT."],
  ["perplexity", "Perplexity only", "Every answer by Perplexity (its own web search, Indian results first)."],
  ["split", "Split by members", "Shares of members on each engine; a member always gets the same one, so their answers stay consistent while you compare."],
  ["route", "By kind of question", "Each kind of question to the engine that does it best (for example news to Perplexity, a company's figures to Claude)."],
];
/** The kinds of question the router knows (backend ask/routing.py), in words. */
export const TYPE_LABEL: Record<string, string> = {
  company: "A company in general", economy: "Economy and rates", financials: "A company's financials", news: "News and today's events",
  concept: "Concepts (what is P/E)", valuation: "Valuation", regulation: "Rules and tax", funds: "Mutual funds and ETFs", sectors: "Sectors",
  holdings: "The member's own holdings", risk: "Risk",
};
/** A starting point for "By kind of question": the web-heavy kinds to Perplexity, the rest to Claude. */
export const SUGGESTED_ROUTES: Record<string, EngineId> = { news: "perplexity", economy: "perplexity", regulation: "perplexity", default: "claude" };
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
export const usd = (n: number) => "$" + (n < 1 ? n.toFixed(4) : n.toFixed(2));
export const INR_PER_USD = 85;
const k = (n: number | undefined) => (n == null ? "0" : n >= 10000 ? `${Math.round(n / 1000)}k` : String(n));
const price = (p?: Price) => (p ? `$${p[0]} in, $${p[1]} cached, $${p[2]} out per million tokens` : "price not listed");
const EVEN: Record<EngineId, number> = { claude: 34, openai: 33, perplexity: 33 };

export const formOf = (d: EngineState): Form => {
  const shares = d.shares ?? { claude: 100 - d.share, openai: d.share, perplexity: 0 };
  return { mode: d.mode === "both" ? "split" : d.mode, share: d.share, fallback: d.fallback, openaiModel: d.openaiModel, claudeSelected: d.claudeSelected || "",
    perplexityModel: d.perplexityModel || "", shares: d.mode === "both" ? { claude: 100 - d.share, openai: d.share, perplexity: 0 } : { ...shares },
    routes: { ...(d.routes ?? {}) }, order: [...(d.order ?? ENGINES)], budgets: { ...(d.budgets ?? {}) } };
};
const same = (a: Form, b: Form) => JSON.stringify(a) === JSON.stringify(b);

/** How many times Haiku's price a Claude model costs per token, for the picker ("" for Haiku itself or an unlisted model). Pure: tested. */
export function costNote(model: string, prices: Record<string, Price>): string {
  const base = prices["claude-haiku-5-5"], p = prices[model];
  if (!base || !p || model === "claude-haiku-5-5") return model === "claude-haiku-5-5" ? " (lowest cost)" : "";
  return ` (${Math.round(p[2] / base[2])}× Haiku's cost)`;
}

/** The engines a form would use (to say which keys it needs). Pure: tested. */
export function enginesUsed(f: Pick<Form, "mode" | "share" | "shares" | "routes">): EngineId[] {
  if (f.mode === "claude" || f.mode === "openai" || f.mode === "perplexity") return [f.mode];
  if (f.mode === "both") return f.share > 0 ? ["claude", "openai"] : ["claude"];
  if (f.mode === "split") return ENGINES.filter((e) => (f.shares[e] ?? 0) > 0);
  return ENGINES.filter((e) => Object.values(f.routes).includes(e) || (e === "claude" && !f.routes.default));
}

/** Why the form cannot be saved yet, or "" (pure: tested). */
export function formProblem(f: Form, keys: Partial<Record<EngineId, boolean>>): string {
  if (f.mode === "split") {
    const t = ENGINES.reduce((s, e) => s + (f.shares[e] ?? 0), 0);
    if (t !== 100) return `The shares add up to ${t}%; they must add up to 100%.`;
  }
  const missing = enginesUsed(f).filter((e) => !keys[e]);
  if (missing.length) return `${missing.map((e) => NAME[e]).join(" and ")} cannot answer yet: ${missing.map((e) => KEY_NAME[e]).join(", ")} is not set on the server.`;
  return "";
}

type Models = Pick<EngineState, "claudeDefault" | "openaiModelInUse"> & { perplexityModelInUse?: string };
/** What the switch means in plain words (pure: tested on its own). */
export function sayMode(f: Pick<Form, "mode" | "share" | "fallback" | "openaiModel" | "claudeSelected"> & Partial<Form>, s: Models): string {
  const who: Record<EngineId, string> = { claude: `Claude (${f.claudeSelected || s.claudeDefault})`, openai: `ChatGPT (${f.openaiModel || s.openaiModelInUse})`,
    perplexity: `Perplexity (${f.perplexityModel || s.perplexityModelInUse || "perplexity/sonar"})` };
  const order = (f.order ?? ENGINES).map((e) => NAME[e]).join(", then ");
  const back = f.fallback ? (f.order ? ` If an engine fails before it writes anything, the next one answers instead (${order}).` : " If one engine fails before it writes anything, the other answers instead.")
    : " No stand-in: an engine that fails shows the usual error.";
  const caps = ENGINES.filter((e) => (f.budgets?.[e] ?? 0) > 0).map((e) => `${NAME[e]} $${f.budgets![e]}`);
  const total = (f.budgets as Record<string, number> | undefined)?.total;
  const cap = caps.length ? ` Daily budgets: ${caps.join(", ")}; at its budget an engine rests until midnight (India time).`
    + (total ? ` All engines together stop at $${total} a day.` : "") : " No daily budget is set, so no engine answers: set a daily budget first.";
  if (f.mode === "claude" || f.mode === "openai" || f.mode === "perplexity") return `Every member's question is answered by ${who[f.mode]}.` + back + cap;
  if (f.mode === "both") return `About ${f.share}% of members get ${who.openai} and ${100 - f.share}% get ${who.claude}; a member always gets the same one.` + back + cap;
  if (f.mode === "split") {
    const parts = ENGINES.filter((e) => (f.shares?.[e] ?? 0) > 0).map((e) => `${f.shares![e]}% get ${who[e]}`);
    return `About ${parts.join(", ")}; a member always gets the same one.` + back + cap;
  }
  const r = f.routes ?? {}, def = r.default ?? "claude";
  const named = Object.entries(r).filter(([t]) => t !== "default").map(([t, e]) => `${(TYPE_LABEL[t] ?? t).toLowerCase()}: ${NAME[e]}`);
  return `By kind of question${named.length ? ` (${named.join("; ")})` : ""}; everything else: ${who[def]}.` + back + cap;
}

export function AskEngine() {
  const qc = useQueryClient(); const { toast } = useUI();
  const q = useQuery({ queryKey: ["ask-engine"], queryFn: () => apiGet<EngineState>("/api/admin/ask-engine"), retry: false });
  const [f, setF] = useState<Form | null>(null);
  useEffect(() => { if (q.data && !f) setF(formOf(q.data)); }, [q.data, f]);
  const save = useMutation({
    mutationFn: (body: Form) => apiSend<EngineState>("PUT", "/api/admin/ask-engine", body),
    onSuccess: (d) => { qc.setQueryData(["ask-engine"], d); setF(formOf(d)); qc.invalidateQueries({ queryKey: ["ask-cost"] });
      toast("Saved. New questions use it within a minute."); },
    onError: (e) => toast(msg(e)),
  });
  if (q.isError) return <section className="card acct-c"><h2>FinLit AI engine</h2><p className="muted">{msg(q.error)}</p></section>;
  const s = q.data;
  if (!s || !f) return <section className="card acct-c"><h2>FinLit AI engine</h2><p className="muted">Loading…</p></section>;
  const set = (p: Partial<Form>) => setF({ ...f, ...p });
  const has = (e: EngineId) => !!s.keys[e];
  const changed = !same(f, formOf(s));
  const problem = formProblem(f, s.keys);
  const inUse: Record<EngineId, string> = { claude: f.claudeSelected || s.claudeDefault, openai: f.openaiModel || s.openaiModelInUse,
    perplexity: f.perplexityModel || s.perplexityModelInUse || s.perplexityDefault || "perplexity/sonar" };
  const web = (e: EngineId) => s.webPrices?.[e] ?? (e === "perplexity" ? 0.0025 : 0.01);
  const types = s.routeTypes ?? Object.keys(TYPE_LABEL);
  const total = ENGINES.reduce((t, e) => t + (f.shares[e] ?? 0), 0);
  const move = (i: number, d: -1 | 1) => { const o = [...f.order]; const j = i + d; if (j < 0 || j >= o.length) return; [o[i], o[j]] = [o[j], o[i]]; set({ order: o }); };
  return (
    <section className="card acct-c aeng">
      <h2>FinLit AI engine</h2>
      <p className="muted">Who answers members' questions. Every engine gets the same rules, the same tools and the same FinLit data, and the same no-advice,
        figure and link checks run on every answer. Nothing is kept at OpenAI or Perplexity. Compare them first with the answer check below (choose the engine there).</p>
      <ul className="aeng-keys" aria-label="Keys on the server">
        {ENGINES.map((e) => <li key={e} className={has(e) ? "ok" : "no"}>{NAME[e]}: {has(e) ? "key set" : "key missing"} · {e === "claude" ? s.claudeModel : e === "openai" ? s.openaiModelInUse : (s.perplexityModelInUse ?? "perplexity/sonar")}</li>)}
      </ul>
      {ENGINES.filter((e) => !has(e)).length > 0 && <p className="aeng-warn" role="note">
        {ENGINES.filter((e) => !has(e)).map((e) => NAME[e]).join(" and ")} cannot answer yet: add {ENGINES.filter((e) => !has(e)).map((e) => <b key={e}>{KEY_NAME[e]} </b>)}
        to <code>/opt/finlit/.env.aws</code> on the server and restart the API; then it can be chosen here.</p>}

      <fieldset className="aeng-modes"><legend>Who answers</legend>
        {MODES.map(([m, label, help]) => {
          const off = (m === "claude" || m === "openai" || m === "perplexity") && !has(m);
          return <label key={m} className={"aeng-m" + (f.mode === m ? " on" : "")}>
            <input type="radio" name="aeng-mode" value={m} checked={f.mode === m} disabled={off}
              onChange={() => set({ mode: m, ...(m === "route" && !Object.keys(f.routes).length ? { routes: { ...SUGGESTED_ROUTES } } : {}) })} />
            <span><b>{label}</b><small>{help}</small></span></label>;
        })}
      </fieldset>

      {f.mode === "split" && <fieldset className="aeng-box"><legend>Shares of members</legend>
        {ENGINES.map((e) => <label key={e} className="aeng-row">{NAME[e]} <b>{f.shares[e] ?? 0}%</b>
          <input type="range" min={0} max={100} step={1} value={f.shares[e] ?? 0} disabled={!has(e)} aria-label={`Share of members on ${NAME[e]}`}
            onChange={(ev) => set({ shares: { ...f.shares, [e]: Number(ev.target.value) } })} /></label>)}
        <p className={"aeng-p" + (total === 100 ? " muted" : " aeng-bad")} role="status">Total {total}%{total === 100 ? "" : " (must be 100%)"}</p>
        <button type="button" className="btn" onClick={() => set({ shares: has("perplexity") && has("openai") ? { ...EVEN } : { claude: 50, openai: has("openai") ? 50 : 0, perplexity: has("openai") ? 0 : 50 } })}>Split evenly</button>
      </fieldset>}

      {f.mode === "route" && <fieldset className="aeng-box"><legend>Engine by kind of question</legend>
        <div className="tw"><table className="acct-t aeng-t aeng-route"><caption>The first kind a question matches decides; "Default" and any kind not listed go to the engine for "Everything else".</caption>
          <thead><tr><th scope="col">Kind of question</th><th scope="col">Answered by</th></tr></thead>
          <tbody>
            {types.map((t) => <tr key={t}><th scope="row">{TYPE_LABEL[t] ?? t}</th><td>
              <select aria-label={`Engine for ${TYPE_LABEL[t] ?? t}`} value={f.routes[t] ?? ""}
                onChange={(ev) => { const r = { ...f.routes }; if (ev.target.value) r[t] = ev.target.value as EngineId; else delete r[t]; set({ routes: r }); }}>
                <option value="">Default ({NAME[f.routes.default ?? "claude"]})</option>
                {ENGINES.map((e) => <option key={e} value={e} disabled={!has(e)}>{NAME[e]}{has(e) ? "" : " (no key)"}</option>)}
              </select></td></tr>)}
            <tr><th scope="row">Everything else</th><td>
              <select aria-label="Engine for everything else" value={f.routes.default ?? "claude"} onChange={(ev) => set({ routes: { ...f.routes, default: ev.target.value as EngineId } })}>
                {ENGINES.map((e) => <option key={e} value={e} disabled={!has(e)}>{NAME[e]}{has(e) ? "" : " (no key)"}</option>)}
              </select></td></tr>
          </tbody></table></div>
        <button type="button" className="btn" onClick={() => set({ routes: { ...SUGGESTED_ROUTES } })}>Use the suggested routes</button>
      </fieldset>}

      <fieldset className="aeng-box"><legend>Models</legend>
        <label className="aeng-row">Claude model
          <select value={f.claudeSelected} onChange={(e) => set({ claudeSelected: e.target.value })} aria-describedby="aeng-cprice">
            <option value="">Server default ({s.claudeDefault})</option>
            {(s.claudeModels || []).map((m) => <option key={m} value={m}>{m}{costNote(m, s.prices)}</option>)}
          </select></label>
        <label className="aeng-row">ChatGPT model
          <select value={f.openaiModel} onChange={(e) => set({ openaiModel: e.target.value })}>
            <option value="">Server default ({s.openaiDefault || "gpt-6-luna"})</option>
            {s.openaiModels.map((m) => <option key={m} value={m}>{m}</option>)}
          </select></label>
        <label className="aeng-row">Perplexity model
          <select value={f.perplexityModel} onChange={(e) => set({ perplexityModel: e.target.value })}>
            <option value="">Server default ({s.perplexityDefault || "perplexity/sonar"})</option>
            {(s.perplexityModels ?? []).map((m) => <option key={m} value={m}>{m}</option>)}
          </select></label>
        <ul className="muted aeng-p aeng-prices" id="aeng-cprice">
          {ENGINES.map((e) => <li key={e}>{NAME[e]}, {inUse[e]}: {price(s.prices[inUse[e]])}; a web search {usd(web(e))}.</li>)}
          <li>Perplexity reports the exact price of every answer; the others are worked out from these prices.</li>
        </ul>
      </fieldset>

      <fieldset className="aeng-box"><legend>When an engine fails</legend>
        <label className="aeng-row aeng-chk"><input type="checkbox" checked={f.fallback} onChange={(e) => set({ fallback: e.target.checked })} />
          If an engine fails before writing anything, the next one in this order answers</label>
        <ol className="aeng-order" aria-label="Fallback order">
          {f.order.map((e, i) => <li key={e}><span>{i + 1}. {NAME[e]}{has(e) ? "" : " (key missing, skipped)"}</span>
            <button type="button" className="btn" disabled={i === 0} aria-label={`Move ${NAME[e]} up`} onClick={() => move(i, -1)}>↑</button>
            <button type="button" className="btn" disabled={i === f.order.length - 1} aria-label={`Move ${NAME[e]} down`} onClick={() => move(i, 1)}>↓</button></li>)}
        </ol>
      </fieldset>

      <fieldset className="aeng-box"><legend>Daily budget per engine (US dollars, India time)</legend>
        <p className="muted aeng-p">At its budget an engine rests until midnight and the next one in the order answers. An engine with no budget (empty or $0) does
          not answer at all: set a daily budget first. If no engine with a key may answer, members' answers come from FinLit's own data, without a
          model: the budget is a hard cap, and members are still never left without an answer. Each engine has its own budget, and all engines
          together stop at the daily total (empty: the sum of the budgets).</p>
        <div className="aeng-budgets">
          <label className="aeng-row">All engines together
            <input type="number" inputMode="decimal" min={0} max={10000} step={0.5} placeholder="Sum of the budgets"
              value={(f.budgets as Record<string, number>).total ?? ""} aria-label="Daily total for all engines in dollars"
              onChange={(ev) => { const b = { ...f.budgets } as Record<string, number>; const v = Number(ev.target.value); if (!ev.target.value || !(v > 0)) delete b.total; else b.total = v; set({ budgets: b as Form["budgets"] }); }} />
            <span className="muted">spent today {usd(ENGINES.reduce((n, e) => n + (s.today[e]?.cost ?? 0), 0))}{(f.budgets as Record<string, number>).total ? ` of $${(f.budgets as Record<string, number>).total}` : ""}</span></label>
          {ENGINES.map((e) => { const spent = s.today[e]?.cost ?? 0, cap = f.budgets[e];
            return <label key={e} className="aeng-row">{NAME[e]}
              <input type="number" inputMode="decimal" min={0} max={10000} step={0.5} placeholder="Not set" value={cap ?? ""} aria-label={`Daily budget for ${NAME[e]} in dollars`}
                onChange={(ev) => { const b = { ...f.budgets }; const v = Number(ev.target.value); if (!ev.target.value || !(v > 0)) delete b[e]; else b[e] = v; set({ budgets: b }); }} />
              <span className={"muted" + ((cap && spent >= cap) || (s.keys[e] && !cap) ? " aeng-bad" : "")}>spent today {usd(spent)}{cap ? ` of $${cap}${spent >= cap ? " (resting)" : ""}` : ""}
                {s.keys[e] && !cap ? " · Set a daily budget first: with none, this engine does not answer." : ""}
                {s.blocked?.[e] === "spend_unknown" ? " · Today's spend cannot be read, so it does not answer." : ""}</span></label>; })}
        </div>
      </fieldset>

      <p className="aeng-say" role="status">{sayMode(f, s)}</p>
      {problem && <p className="aeng-warn" role="alert">{problem}</p>}
      <div className="aeng-go">
        <button className="btn primary" disabled={!changed || !!problem || save.isPending} onClick={() => save.mutate(f)}>{save.isPending ? "Saving…" : "Save"}</button>
        {changed && <button className="btn" onClick={() => setF(formOf(s))}>Undo</button>}
        {s.updatedAt && <span className="muted">Last changed {dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(s.updatedAt))}
          {s.updatedBy ? ` by ${s.updatedBy}` : ""}</span>}
      </div>
      <div className="tw"><table className="acct-t aeng-t"><caption>Today (India time), members' answers written fresh (repeats from the cache cost nothing)</caption>
        <thead><tr><th scope="col">Engine</th><th scope="col">Questions</th><th scope="col">Tokens in</th><th scope="col">Cached</th><th scope="col">Out</th><th scope="col">Web searches</th>
          <th scope="col">Cost</th><th scope="col">Per question (at ₹{INR_PER_USD} a dollar)</th></tr></thead>
        <tbody>{ENGINES.map((e) => { const d = s.today[e];
          return <tr key={e}><th scope="row">{NAME[e]}{d?.model ? ` (${d.model})` : ""}</th><td>{d?.questions ?? 0}</td>
            <td>{k(d?.input)}</td><td>{k(d?.cache_read)}</td><td>{k(d?.output)}</td><td>{d?.web_searches ?? 0}</td><td>{usd(d?.cost ?? 0)}</td>
            <td>{d?.questions ? `${usd(d.cost / d.questions)} (₹${(d.cost / d.questions * INR_PER_USD).toFixed(2)})` : "—"}</td></tr>; })}</tbody></table></div>
    </section>
  );
}
