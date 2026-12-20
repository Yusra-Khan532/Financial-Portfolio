// The Alerts page's "WhatsApp alerts" card (backend finlit/whatsapp.py). Shown only when the server has the WhatsApp gateway set up. A paid member
// presses Connect, gets a one-time code and a wa.me link, and sends "START <code>" from their own WhatsApp; the card turns to Connected by itself.
// Owner, 20 Dec 2026: members gave their mobile at sign-up, so the first choice is one tap, "Send my alerts to +91 ••••5678" (the server checks
// the number is on WhatsApp and sends a welcome); the code route stays for another number. STOP in WhatsApp, or Disconnect here, ends it at once. Free members see what it is and the plan it needs; nothing is ever sent to them.
import { Icon } from "../lib/icons";
import { useUI } from "../lib/ui";
import { ApiError } from "../lib/api";
import { useWhatsApp } from "../lib/whatsapp";
import "../styles/whatsapp.css";

const err = (e: unknown) => (e instanceof ApiError ? e.body.detail || "That did not work. Please try again." : "Could not reach FinLit. Please try again.");

export function WhatsAppAlerts() {
  const { wa, connect, useMobile, setAuto, stop } = useWhatsApp();
  const { upgrade, toast } = useUI();
  if (!wa || !wa.available) return null;
  const head = (
    <div className="wa-h">
      <span className="wa-ic" aria-hidden="true"><Icon name="chat" /></span>
      <div><h2>WhatsApp alerts</h2><p className="muted">Your alerts on WhatsApp too, a few short messages a day at most. They stay in the bell as well.</p></div>
      <span className={"wa-st wa-st-" + (wa.paid ? wa.state : "locked")} role="status">{!wa.paid ? "Paid plans" : wa.state === "active" ? "Connected" : wa.state === "pending" && wa.code ? "Waiting for your message" : "Off"}</span>
    </div>
  );
  if (!wa.paid) {
    return (
      <section className="card wa" aria-label="WhatsApp alerts">
        {head}
        <p className="wa-p">WhatsApp alerts are part of every paid plan. Bell and browser alerts are free.</p>
        <button className="btn" onClick={() => upgrade("silver", "WhatsApp alerts")}><Icon name="lock" /> See the plans</button>
      </section>
    );
  }
  if (wa.state === "active") {
    return (
      <section className="card wa" aria-label="WhatsApp alerts">
        {head}
        <p className="wa-p">Sending to <b>{wa.number || "your WhatsApp"}</b>{wa.sent30d ? <> · {wa.sent30d} message{wa.sent30d === 1 ? "" : "s"} in the last 30 days</> : null}. Tick <b>WhatsApp</b> on any alert to have it sent here.</p>
        <label className="wa-tg"><input type="checkbox" checked={wa.auto} disabled={setAuto.isPending} onChange={(e) => setAuto.mutate(e.target.checked, { onError: (x) => toast(err(x)) })} />
          <span>Also send my automatic alerts (portfolio, saved screens and baskets)</span></label>
        <div className="wa-b">
          <button className="btn" disabled={stop.isPending} onClick={() => stop.mutate(undefined, { onSuccess: () => toast("WhatsApp alerts are off."), onError: (x) => toast(err(x)) })}>Disconnect</button>
          <span className="faint">Or reply STOP in WhatsApp.</span>
        </div>
      </section>
    );
  }
  if (wa.state === "pending" && wa.code) {
    return (
      <section className="card wa" aria-label="WhatsApp alerts">
        {head}
        <ol className="wa-steps">
          <li>Open WhatsApp on the phone with your number.</li>
          <li>Send <b className="wa-code">START {wa.code}</b> to FinLit{wa.botNumber ? <> at <b>{wa.botNumber}</b></> : null}.</li>
          <li>This card turns to <b>Connected</b> within a few seconds.</li>
        </ol>
        <div className="wa-b">
          {wa.link && <a className="btn primary" href={wa.link} target="_blank" rel="noopener noreferrer"><Icon name="chat" /> Open WhatsApp</a>}
          <button className="btn" disabled={connect.isPending} onClick={() => connect.mutate(undefined, { onError: (x) => toast(err(x)) })}>New code</button>
        </div>
        <p className="faint wa-fine">The code works once, for 24 hours. FinLit messages you only after you send it.</p>
      </section>
    );
  }
  const busy = connect.isPending || useMobile.isPending;
  const code = () => connect.mutate(undefined, { onError: (x) => toast(err(x)) });
  return (
    <section className="card wa" aria-label="WhatsApp alerts">
      {head}
      <p className="wa-p">{wa.state === "stopped" ? "WhatsApp alerts are off. Switch them back on below." : wa.mobile
        ? <>Get them on the mobile number you gave when you signed up, <b>{wa.mobile}</b>. FinLit messages it only after you press the button.</>
        : "Connect once from your own WhatsApp; FinLit never messages a number that has not asked."}</p>
      <div className="wa-b">
        {wa.mobile
          ? <>
              <button className="btn primary" disabled={busy} onClick={() => useMobile.mutate(undefined, { onSuccess: () => toast("Connected. FinLit sent a welcome message to your WhatsApp."), onError: (x) => toast(err(x)) })}>
                <Icon name="chat" /> {useMobile.isPending ? "Connecting…" : `Send my alerts to ${wa.mobile}`}</button>
              <button className="btn" disabled={busy} onClick={code}>Use another WhatsApp number</button>
            </>
          : <button className="btn primary" disabled={busy} onClick={code}><Icon name="chat" /> Connect WhatsApp</button>}
      </div>
    </section>
  );
}
