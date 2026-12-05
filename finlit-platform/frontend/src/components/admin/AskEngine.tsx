// Console > FinLit AI > Engine (the founder, 3 Dec 2026: "make a button of the admin's console"): who answers members' questions: Claude only, ChatGPT
// only, or both (each member always gets the same engine, a share of members on ChatGPT), with the other engine standing in when one fails before any
// text is written. Same rules, same tools and the same data for both (backend ask/engine.py); nothing is kept at OpenAI. Claude only is the default.
// The founder, 5 Dec 2026: the Claude model is picked here too (Haiku, Sonnet or Opus; the server default is Sonnet).
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import { useUI } from "../../lib/ui";
import { dateFormat } from "../../lib/format";

export type Mode = "claude" | "openai" | "both";
type Day = { questions?: number; input?: number; output?: number; cache_read?: number; cache_write?: number; web_searches?: number; model: string | null; cost: number };
export type EngineState = { mode: Mode; share: number; fallback: boolean; openaiModel: string; claudeSelected: string; updatedBy?: string | null; updatedAt?: string | null;
  keys: { claude: boolean; openai: boolean }; claudeModel: string; claudeDefault: string; claudeModels: string[]; openaiModels: string[]; openaiDefault: string; openaiModelInUse: string;
  prices: Record<string, [number, number, number]>; today: { claude?: Day; openai?: Day } };
type Form = { mode: Mode; share: number; fallback: boolean; openaiModel: string; claudeSelected: string };

const MODES: [Mode, string, string][] = [
  ["claude", "Claude only", "Every answer by Claude, as today."],
  ["openai", "ChatGPT only", "Every answer by ChatGPT."],
  ["both", "Both", "A share of members get ChatGPT, the rest Claude; each member always gets the same one, so their answers stay consistent."],
];
const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const usd = (n: number) => "$" + (n < 1 ? n.toFixed(4) : n.toFixed(2));
const k = (n: number | undefined) => (n == null ? "0" : n >= 10000 ? `${Math.round(n / 1000)}k` : String(n));
const price = (p?: [number, number, number]) => (p ? `$${p[0]} in, $${p[1]} cached, $${p[2]} out per million tokens` : "price not listed");

const formOf = (d: EngineState): Form => ({ mode: d.mode, share: d.share, fallback: d.fallback, openaiModel: d.openaiModel, claudeSelected: d.claudeSelected || "" });

/** How many times Haiku's price a Claude model costs per token, for the picker ("" for Haiku itself or an unlisted model). Pure: tested. */
export function costNote(model: string, prices: Record<string, [number, number, number]>): string {
  const base = prices["claude-haiku-5-5"], p = prices[model];
  if (!base || !p || model === "claude-haiku-5-5") return model === "claude-haiku-5-5" ? " (lowest cost)" : "";
  return ` (${Math.round(p[2] / base[2])}× Haiku's cost)`;
}

/** What the switch means in plain words (pure: tested on its own). */
export function sayMode(f: Form, s: Pick<EngineState, "claudeDefault" | "openaiModelInUse">): string {
  const gpt = `ChatGPT (${f.openaiModel || s.openaiModelInUse})`, cl = `Claude (${f.claudeSelected || s.claudeDefault})`;
  const back = f.fallback ? " If one engine fails before it writes anything, the other answers instead." : " No stand-in: an engine that fails shows the usual error.";
  if (f.mode === "claude") return `Every member's question is answered by ${cl}.` + back;
  if (f.mode === "openai") return `Every member's question is answered by ${gpt}.` + back;
  return `About ${f.share}% of members get ${gpt} and ${100 - f.share}% get ${cl}; a member always gets the same one.` + back;
}

export function AskEngine() {
  const qc = useQueryClient(); const { toast } = useUI();
  const q = useQuery({ queryKey: ["ask-engine"], queryFn: () => apiGet<EngineState>("/api/admin/ask-engine"), retry: false });
  const [f, setF] = useState<Form | null>(null);
  useEffect(() => { if (q.data && !f) setF(formOf(q.data)); }, [q.data, f]);
  const save = useMutation({
    mutationFn: (body: Form) => apiSend<EngineState>("PUT", "/api/admin/ask-engine", body),
    onSuccess: (d) => { qc.setQueryData(["ask-engine"], d); setF(formOf(d));
      toast("Saved. New questions use it within a minute."); },
    onError: (e) => toast(msg(e)),
  });
  if (q.isError) return <section className="card acct-c"><h2>FinLit AI engine</h2><p className="muted">{msg(q.error)}</p></section>;
  const s = q.data;
  if (!s || !f) return <section className="card acct-c"><h2>FinLit AI engine</h2><p className="muted">Loading…</p></section>;
  const noKey = !s.keys.openai, set = (p: Partial<Form>) => setF({ ...f, ...p });
  const changed = f.mode !== s.mode || f.share !== s.share || f.fallback !== s.fallback || f.openaiModel !== s.openaiModel || f.claudeSelected !== (s.claudeSelected || "");
  const cm = f.claudeSelected || s.claudeDefault;
  const days = (["claude", "openai"] as const).map((e) => [e, s.today[e]] as const);
  return (
    <section className="card acct-c aeng">
      <h2>FinLit AI engine</h2>
      <p className="muted">Who answers members' questions. Both engines get the same rules, the same tools and the same FinLit data, and the same no-advice
        check runs on every answer. Nothing is kept at OpenAI. Compare them first with the answer check below (choose the engine there).</p>
      <ul className="aeng-keys" aria-label="Keys on the server">
        <li className={s.keys.claude ? "ok" : "no"}>Claude: {s.keys.claude ? "key set" : "key missing"} · {s.claudeModel}</li>
        <li className={s.keys.openai ? "ok" : "no"}>ChatGPT: {s.keys.openai ? "key set" : "key missing"} · {s.openaiModelInUse}</li>
      </ul>
      {noKey && <p className="aeng-warn" role="note">ChatGPT cannot answer yet: <b>OPENAI_API_KEY</b> is not set on the server. Add it to
        <code> /opt/finlit/.env.aws</code> and restart the API; then ChatGPT and Both can be chosen here.</p>}
      <fieldset className="aeng-modes"><legend>Who answers</legend>
        {MODES.map(([m, label, help]) => <label key={m} className={"aeng-m" + (f.mode === m ? " on" : "")}>
          <input type="radio" name="aeng-mode" value={m} checked={f.mode === m} disabled={m !== "claude" && noKey} onChange={() => set({ mode: m })} />
          <span><b>{label}</b><small>{help}</small></span></label>)}
      </fieldset>
      {f.mode === "both" && <label className="aeng-row">Members on ChatGPT: <b>{f.share}%</b>
        <input type="range" min={0} max={100} step={5} value={f.share} onChange={(e) => set({ share: Number(e.target.value) })} aria-label="Share of members on ChatGPT" /></label>}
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
      <p className="muted aeng-p" id="aeng-cprice">{cm}: {price(s.prices[cm])}. {f.openaiModel || s.openaiModelInUse}: {price(s.prices[f.openaiModel || s.openaiModelInUse])}.
        A web search costs $10 per 1,000 on both.</p>
      <label className="aeng-row aeng-chk"><input type="checkbox" checked={f.fallback} onChange={(e) => set({ fallback: e.target.checked })} />
        If one engine fails before writing anything, the other answers</label>
      <p className="aeng-say" role="status">{sayMode(f, s)}</p>
      <div className="aeng-go">
        <button className="btn primary" disabled={!changed || save.isPending} onClick={() => save.mutate(f)}>{save.isPending ? "Saving…" : "Save"}</button>
        {changed && <button className="btn" onClick={() => setF(formOf(s))}>Undo</button>}
        {s.updatedAt && <span className="muted">Last changed {dateFormat({ day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(new Date(s.updatedAt))}
          {s.updatedBy ? ` by ${s.updatedBy}` : ""}</span>}
      </div>
      <div className="tw"><table className="acct-t aeng-t"><caption>Today (India time), members' answers written fresh (repeats from the cache cost nothing)</caption>
        <thead><tr><th>Engine</th><th>Questions</th><th>Tokens in</th><th>Cached</th><th>Out</th><th>Web searches</th><th>Cost (estimate)</th><th>Per question (at ₹85 a dollar)</th></tr></thead>
        <tbody>{days.map(([e, d]) => <tr key={e}><td>{e === "claude" ? "Claude" : "ChatGPT"}{d?.model ? ` (${d.model})` : ""}</td><td>{d?.questions ?? 0}</td>
          <td>{k(d?.input)}</td><td>{k(d?.cache_read)}</td><td>{k(d?.output)}</td><td>{d?.web_searches ?? 0}</td><td>{usd(d?.cost ?? 0)}</td>
          <td>{d?.questions ? `${usd(d.cost / d.questions)} (₹${(d.cost / d.questions * 85).toFixed(2)})` : "—"}</td></tr>)}</tbody></table></div>
    </section>
  );
}
