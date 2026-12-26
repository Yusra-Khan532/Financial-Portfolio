// Task #794 (FinLit AI plan F2, docs/finlit-ai/NO-API.md "The switch"): Console > Data health > FinLit AI modes. One row per feature that can call
// an outside AI model, each outside / local / off, and one global switch: outside AI off forces every feature to local. Local mode never reaches
// an outside AI host (the server's network guard refuses it); the "refused" count shows each feature's refused calls in the web process.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend } from "../../lib/api";
import { useUI } from "../../lib/ui";

export type AiMode = "outside" | "local" | "off";
export type AiFeatureRow = { key: string; label: string; provider: string; local: string; mode: AiMode; now: AiMode; updatedBy: string | null;
  updatedAt: string | null; blocked: number };
export type AiModesBody = { outside: boolean; outsideBy: string | null; outsideAt: string | null; features: AiFeatureRow[] };
/** The owner, 22 Dec 2026 (PR #2163): the Privacy notice and the research Disclosures say FinLit AI's answers are built from FinLit's own data and
 *  handled on FinLit's own server, which holds only while outside AI is off. Shown while it is on, and asked before it is switched on, here and in
 *  Console > Feature switches. */
export const AI_OUTSIDE_WARNING = "The Privacy page says that questions in the FinLit AI chat and on the Global Desk may be sent to an outside AI service, and that account data is never sent. "
  + "Every other feature must stay on Local. Set a daily budget first.";
/** Asks before outside AI is switched on (true: go ahead). */
export const confirmOutsideOn = (): boolean => window.confirm(`Switch outside AI on? ${AI_OUTSIDE_WARNING}`);
const MODES: { id: AiMode; label: string }[] = [{ id: "outside", label: "Outside" }, { id: "local", label: "Local" }, { id: "off", label: "Off" }];
/** What a row says it runs as now. Pure: tested. */
export const nowText = (r: AiFeatureRow, outside: boolean): string =>
  r.now === "outside" ? `Outside: ${r.provider}` : r.now === "off" ? "Off: nothing new is made" : `Local: ${r.local}${!outside && r.mode === "outside" ? " (outside AI is off)" : ""}`;

export function AiModes() {
  const qc = useQueryClient(); const { toast } = useUI();
  const q = useQuery({ queryKey: ["admin-ai-modes"], queryFn: () => apiGet<AiModesBody>("/api/admin/ai-modes"), retry: false });
  const done = () => qc.invalidateQueries({ queryKey: ["admin-ai-modes"] });
  const setMode = useMutation({ mutationFn: (v: { key: string; mode: AiMode }) => apiSend("PUT", `/api/admin/ai-modes/${v.key}`, { mode: v.mode }),
    onSuccess: (_d, v) => { void done(); toast(`${v.key}: ${v.mode}.`); }, onError: () => toast("The mode could not be saved. Try again.") });
  const setAll = useMutation({ mutationFn: (enabled: boolean) => apiSend("PUT", "/api/admin/ai-modes/outside", { enabled }),
    onSuccess: (_d, on) => { void done(); toast(on ? "Outside AI is on: each feature follows its own mode." : "Outside AI is off: every feature runs locally."); },
    onError: () => toast("The switch could not be saved. Try again.") });
  if (q.isError) return null;
  const d = q.data;
  return (
    <section className="card acct-c aimd" aria-labelledby="aimd-h">
      <h2 id="aimd-h">FinLit AI modes</h2>
      <p className="muted">Each feature that can call an outside AI model runs <b>outside</b> (today's model), <b>local</b> (no outside model: rules, templates,
        FinLit's own data) or <b>off</b>. Local never reaches an outside AI host. The plan: docs/finlit-ai/NO-API.md.</p>
      {!d ? <div className="skeleton" style={{ height: 50 }} /> : <>
        <p className="aimd-all"><b>Outside AI: {d.outside ? "on" : "off (every feature local)"}</b>
          {d.outsideBy ? <span className="muted"> · changed by {d.outsideBy}</span> : null}
          <button type="button" className={"btn" + (d.outside ? "" : " primary")} disabled={setAll.isPending}
            onClick={() => { if (d.outside || confirmOutsideOn()) setAll.mutate(!d.outside); }}>
            {d.outside ? "Switch outside AI off" : "Switch outside AI on"}</button></p>
        {d.outside && <p className="aimd-warn" role="alert">{AI_OUTSIDE_WARNING}</p>}
        <ul className="aimd-list">
          {d.features.map((r) => (
            <li key={r.key} className="aimd-row" data-key={r.key}>
              <div className="aimd-name"><b>{r.label}</b><span className="muted">{nowText(r, d.outside)}{r.blocked ? ` · ${r.blocked} refused` : ""}</span></div>
              <div className="seg aimd-seg" role="radiogroup" aria-label={`${r.label}: mode`}>
                {MODES.map((m) => <button key={m.id} type="button" role="radio" aria-checked={r.mode === m.id} className={r.mode === m.id ? "on" : ""}
                  disabled={setMode.isPending} onClick={() => r.mode !== m.id && setMode.mutate({ key: r.key, mode: m.id })}>{m.label}</button>)}
              </div>
            </li>))}
        </ul></>}
    </section>
  );
}
