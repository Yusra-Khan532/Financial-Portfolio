// Console > WhatsApp (backend finlit/whatsapp.py; docs/WHATSAPP.md): the WAHA gateway that sends members' WhatsApp alerts. Shows whether the
// FinLit number is linked, the QR to scan with that phone (WhatsApp > Linked devices > Link a device) while it waits, the counts of the last 24
// hours, and start / stop / log out / a test message to your own linked WhatsApp. Every action is admin + MFA, CSRF checked and audited.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiError, apiGet, apiSend } from "../../lib/api";
import type { WaAdmin } from "../../lib/whatsapp";
import "../../styles/whatsapp.css";

const msg = (e: unknown) => (e instanceof ApiError ? e.body.detail || e.body.status || "Failed" : "Could not reach the server.");
const SAYS: Record<string, string> = {
  WORKING: "Linked and sending.", SCAN_QR_CODE: "Waiting for the QR to be scanned by FinLit's WhatsApp phone.", STARTING: "Starting…",
  STOPPED: "Stopped. Press Start.", FAILED: "Failed. If WhatsApp logged it out, press Log out, then Start, and scan the new QR.",
  MISSING: "No session yet. Press Start.", UNREACHABLE: "The gateway does not answer. Is the waha container running (COMPOSE_PROFILES=whatsapp)?",
  NOT_CONFIGURED: "Not set up: add WAHA_URL, WAHA_API_KEY and WAHA_HOOK_KEY to /opt/finlit/.env.aws (docs/WHATSAPP.md).",
};

export function WhatsAppAdmin() {
  const qc = useQueryClient();
  const st = useQuery({ queryKey: ["wa-admin"], queryFn: () => apiGet<WaAdmin>("/api/admin/whatsapp"),
    refetchInterval: (q) => (["SCAN_QR_CODE", "STARTING"].includes(q.state.data?.status ?? "") ? 5_000 : 30_000) });
  const s = st.data;
  const qr = useQuery({ queryKey: ["wa-qr"], queryFn: () => apiGet<{ image: string }>("/api/admin/whatsapp/qr"), enabled: s?.status === "SCAN_QR_CODE",
    refetchInterval: 15_000, retry: false });
  const act = useMutation({ mutationFn: (a: "start" | "stop" | "logout" | "test") => apiSend("POST", `/api/admin/whatsapp/${a}`),
    onSettled: () => { qc.invalidateQueries({ queryKey: ["wa-admin"] }); qc.invalidateQueries({ queryKey: ["wa-qr"] }); } });
  const busy = act.isPending;
  return (
    <section className="card acct-c" aria-label="WhatsApp gateway">
      <h2>WhatsApp alerts</h2>
      <p className="muted">FinLit's own WhatsApp number, linked through the WAHA gateway on the server. Members opt in from Alerts with START and a code; only paid plans are sent to.</p>
      {st.isError && <p className="err" role="alert">{msg(st.error)}</p>}
      {!s && !st.isError && <p className="muted">Loading…</p>}
      {s && (
        <>
          <dl className="wa-kv">
            <dt>Status</dt><dd><b>{s.status}</b> · {SAYS[s.status] ?? ""}{s.error ? ` (${s.error})` : ""}</dd>
            <dt>Number</dt><dd>{s.number ?? "Not linked"}{s.me?.pushName ? ` · ${s.me.pushName}` : ""}</dd>
            <dt>Members</dt><dd>{s.active} connected · {s.pending} with a code waiting · {s.stopped} stopped</dd>
            <dt>Last 24 hours</dt><dd>{s.sent24h} sent · {s.failed24h} failed · {s.received24h} received</dd>
            <dt>Daily caps</dt><dd>{s.caps.memberDaily} a member · {s.caps.daily} in all</dd>
            <dt>Webhook key</dt><dd>{s.hookKey ? "Set" : "Missing: START and STOP messages cannot be read (WAHA_HOOK_KEY)"}</dd>
            {s.lastEvent && <><dt>Last gateway event</dt><dd>{s.lastEvent.status} · {new Date(s.lastEvent.at).toLocaleString("en-IN")}{s.lastEvent.detail && s.lastEvent.detail !== '""' ? ` · ${s.lastEvent.detail}` : ""}</dd></>}
          </dl>
          {s.status === "SCAN_QR_CODE" && (
            <div className="wa-qr">
              {qr.data ? <img src={qr.data.image} alt="QR code to link FinLit's WhatsApp number" width={264} height={264} /> : <p className="muted">{qr.isError ? msg(qr.error) : "Loading the QR…"}</p>}
              <p className="muted">On FinLit's WhatsApp phone: Settings › Linked devices › Link a device, then scan. The code changes every few seconds; this refreshes by itself.</p>
            </div>
          )}
          {s.configured && (
            <div className="row-gap">
              <button className="btn primary" disabled={busy} onClick={() => act.mutate("start")}>Start</button>
              <button className="btn" disabled={busy} onClick={() => act.mutate("stop")}>Stop</button>
              <button className="btn" disabled={busy} onClick={() => { if (window.confirm("Log FinLit's number out of the gateway? You will need to scan a new QR.")) act.mutate("logout"); }}>Log out</button>
              <button className="btn" disabled={busy || s.status !== "WORKING"} onClick={() => act.mutate("test")}>Send me a test</button>
            </div>
          )}
          {act.isError && <p className="err" role="alert">{msg(act.error)}</p>}
          {act.isSuccess && <p className="muted" role="status">Done.</p>}
        </>
      )}
    </section>
  );
}
