// Task #816 (FinLit AI plan D14): link a broker to bring in holdings, read-only. The consent window and the helpers the Equity portfolio page uses.
//   The server (backend/finlit/brokerlink.py) reads the holdings once with the broker's one-day token, keeps nothing but those holdings for 10
//   minutes, and hands them back as a holdings CSV; the page then runs them through its usual import review, so the member sees every line first.
//   Offered only while the switch broker_link is on and FinLit's app with the broker is registered. Uses the live dialog (acc-dlg). Describes; never advice.
import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, apiSend } from "../lib/api";
import { useDialogFocus } from "../lib/useDialogFocus";
import "./holdings-kit.css";

export type BrokerStatus = { offered: boolean; why: string | null; broker: { id: string; name: string; reads: string[]; never: string[] }; stored: string };
export type BrokerImport = { csv: string; lines: number; skipped: number; broker: string; file: string };

/** Whether the link is offered (signed-in members on a plan with the Equity portfolio; never in the demo). */
export function useBrokerStatus(on: boolean) {
  return useQuery<BrokerStatus>({ queryKey: ["broker", "status"], queryFn: () => apiGet("/api/me/broker/status"), enabled: on, staleTime: 300_000, retry: 0 });
}

/** The words for a link that came back without holdings (?broker_error=). */
export const BACK_WORDS: Record<string, string> = {
  expired: "The broker link timed out or was opened in another tab. Link the broker again.",
  declined: "Nothing was brought in: the broker's page was closed or access was not allowed.",
  broker: "The broker did not send the holdings just now. Try again in a few minutes, or upload its holdings file.",
  not_offered: "Linking a broker is being set up; upload the broker's holdings file meanwhile.",
  signed_out: "Sign in again, then link the broker.",
};

/** The holdings the link brought, as a file the page's import reads (the same path as an uploaded broker file). */
export async function takeImport(nonce: string): Promise<{ file: File; data: BrokerImport }> {
  const data = await apiGet<BrokerImport>(`/api/me/broker/import/${encodeURIComponent(nonce)}`);
  return { file: new File([data.csv], data.file, { type: "text/csv" }), data };
}

export function BrokerConsent({ status, onClose }: { status: BrokerStatus; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [busy, setBusy] = useState(false), [err, setErr] = useState("");
  useDialogFocus(box, onClose, { first: "button.go" });
  const name = status.broker.name;
  const go = async () => {
    setBusy(true); setErr("");
    try { const r = await apiSend<{ url: string }>("POST", "/api/me/broker/upstox/start"); window.location.assign(r.url); }
    catch (e) { setErr(e instanceof Error && e.message ? e.message : `${name} could not be opened just now. Try again, or upload its holdings file.`); setBusy(false); }
  };
  return (
    <div className="acc-dlg" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="acc-dlg-in" role="dialog" aria-modal="true" aria-labelledby="brl-h" ref={box}>
        <h2 id="brl-h">Link {name}, read-only</h2>
        <p className="acc-dlg-p">You sign in on {name}'s own page; FinLit then reads your holdings once and shows them to you to check before anything is added.</p>
        <p className="acc-dlg-p"><b>FinLit reads</b></p>
        <ul className="acc-dlg-p">{status.broker.reads.map((x) => <li key={x}>{x}</li>)}</ul>
        <p className="acc-dlg-p"><b>FinLit never reads or asks for</b></p>
        <ul className="acc-dlg-p">{status.broker.never.map((x) => <li key={x}>{x}</li>)}</ul>
        <p className="acc-dlg-p">{status.stored}</p>
        {err && <p className="acc-err" role="alert">{err}</p>}
        <div className="acc-dlg-b"><button type="button" onClick={onClose}>Cancel</button>
          <button type="button" className="go" onClick={go} disabled={busy}>{busy ? "Opening…" : `Continue to ${name}`}</button></div>
      </div>
    </div>
  );
}
