// Task #854 (FinLit AI plan D15): Account > Appearance > "Notifications on this device". Web push on the installable app: switch it on for this
// browser or phone, choose what it gets (my alerts; reminders the evening before a holding's or watchlist company's results or call), send a test,
// switch it off; and see every device it is on, with a way to stop one that is not here (a lost phone). Describes; never advises.
import { useEffect, useState } from "react";
import { Button, Card, H2 } from "./ui";
import { ApiError } from "../lib/api";
import { dateFormat } from "../lib/format";
import { PUSH_KINDS, currentSubscription, endpointRef, pushDevices, pushKey, pushSupport, sendTest, setDeviceKinds, switchOff, switchOn, type PushDevice, type PushKind } from "../lib/push";
import "../styles/push.css";

const why = (e: unknown, fallback: string) => (e instanceof ApiError && e.body?.detail ? e.body.detail : fallback);
const when = (iso: string) => dateFormat({ day: "numeric", month: "short", year: "numeric" }).format(new Date(iso));

export function AccountPush() {
  const support = pushSupport();
  const [off, setOff] = useState<string | null>(null);              // the team has not switched web push on: its words
  const [devices, setDevices] = useState<PushDevice[] | null>(null);
  const [here, setHere] = useState<string | null>(null);            // the short name of this browser's subscription, if it has one
  const [kinds, setKinds] = useState<PushKind[]>(["alerts", "reminders"]);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  const load = async () => {
    const [k, d, sub] = await Promise.all([pushKey(), pushDevices(), currentSubscription().catch(() => null)]);
    setOff(k.enabled ? null : k.note);
    setDevices(d.devices);
    setHere(sub ? await endpointRef(sub.endpoint) : null);
  };
  useEffect(() => { let live = true; load().catch(() => { if (live) setFailed(true); }); return () => { live = false; }; }, []);

  const run = async (f: () => Promise<void>, fail: string) => {
    setBusy(true); setMsg(null);
    try { await f(); } catch (e) { setMsg({ ok: false, text: why(e, fail) }); } finally { setBusy(false); }
  };
  const thisDevice = devices?.find((d) => d.on && here !== null && d.ref === here) ?? null;
  const on = !!here && !!thisDevice;
  const others = (devices ?? []).filter((d) => d.on && d.id !== thisDevice?.id);

  const turnOn = () => run(async () => {
    const r = await switchOn(kinds);
    if ("why" in r) { setMsg({ ok: false, text: r.why === "denied" ? "Notifications are blocked for FinLit in this browser's settings. Allow them there, then try again." : (r.note || "Notifications are not switched on yet.") }); return; }
    await load(); setMsg({ ok: true, text: "Notifications are on for this device." });
  }, "Notifications could not be switched on just now. Please try again.");
  const turnOff = () => run(async () => { await switchOff(); await load(); setMsg({ ok: true, text: "Notifications are off for this device." }); },
    "Notifications could not be switched off just now. Please try again.");
  const toggle = (d: PushDevice, k: PushKind) => run(async () => {
    const next = d.kinds.includes(k) ? d.kinds.filter((x) => x !== k) : [...d.kinds, k];
    const r = await setDeviceKinds(d.id, next);
    setDevices((l) => (l ?? []).map((x) => (x.id === d.id ? r.device : x)));
  }, "This could not be saved just now. Please try again.");
  const stop = (d: PushDevice) => run(async () => { const r = await setDeviceKinds(d.id, []); setDevices((l) => (l ?? []).map((x) => (x.id === d.id ? r.device : x))); setMsg({ ok: true, text: `${d.label || "That device"} gets nothing from now on.` }); },
    "This could not be saved just now. Please try again.");
  const test = () => run(async () => { const r = await sendTest(); setMsg({ ok: r.sent > 0, text: r.sent > 0 ? `A test notification was sent to ${r.sent} device${r.sent === 1 ? "" : "s"}.` : "The test could not reach your devices. Try switching notifications off and on again." }); },
    "The test could not be sent just now. Please try again.");

  return (
    <Card as="section" className="acct-c psh" aria-labelledby="psh-h">
      <H2 id="psh-h">Notifications on this device</H2>
      <p className="muted">Your alerts and reminders as notifications on this phone or computer, even when FinLit is closed. They say what happened or what is
        due; they never advise.</p>
      {failed ? <p className="formerr" role="alert">Your notification settings could not be read just now. Please try again later.</p>
        : devices === null ? <p className="psh-note" role="status">Reading your notification settings…</p>
        : off ? <p className="psh-note" role="note">{off}</p>
        : support === "no" ? <p className="psh-note" role="note">This browser cannot show notifications from FinLit. Chrome, Edge, Firefox and Safari can.</p>
        : support === "ios-install" ? <p className="psh-note" role="note">On an iPhone or iPad, add FinLit to your Home Screen first (Share, then Add to Home Screen), open it from there, and switch notifications on here.</p>
        : !on ? (
          <div className="psh-on">
            <fieldset className="psh-kinds"><legend>What this device gets</legend>
              {PUSH_KINDS.map((k) => (
                <label key={k.key} className="sw"><input type="checkbox" checked={kinds.includes(k.key)} onChange={() => setKinds((l) => (l.includes(k.key) ? l.filter((x) => x !== k.key) : [...l, k.key]))} /><span aria-hidden="true" />
                  <b>{k.label}</b><small className="psh-hint">{k.hint}</small></label>))}
            </fieldset>
            <div className="psh-row"><Button variant="primary" onClick={() => void turnOn()} disabled={busy || kinds.length === 0}>Switch on notifications here</Button></div>
          </div>
        ) : (
          <div className="psh-on">
            <p className="psh-state"><b>On for this device</b> ({thisDevice!.label || "this browser"}, since {when(thisDevice!.since)}{thisDevice!.lastSent ? `; last sent ${when(thisDevice!.lastSent)}` : ""}).</p>
            <fieldset className="psh-kinds"><legend>What this device gets</legend>
              {PUSH_KINDS.map((k) => (
                <label key={k.key} className="sw"><input type="checkbox" checked={thisDevice!.kinds.includes(k.key)} disabled={busy} onChange={() => void toggle(thisDevice!, k.key)} /><span aria-hidden="true" />
                  <b>{k.label}</b><small className="psh-hint">{k.hint}</small></label>))}
            </fieldset>
            <div className="psh-row"><Button onClick={() => void test()} disabled={busy}>Send a test</Button><Button variant="quiet" onClick={() => void turnOff()} disabled={busy}>Switch off here</Button></div>
          </div>
        )}
      {!failed && !off && others.length > 0 && (
        <div className="psh-others">
          <h3>Your other devices</h3>
          <ul>{others.map((d) => (
            <li key={d.id}><span><b>{d.label || d.service}</b><small className="psh-hint">{d.kinds.length ? d.kinds.map((k) => PUSH_KINDS.find((x) => x.key === k)?.label).join(", ") : "Gets nothing"} · since {when(d.since)}{d.lastSent ? ` · last sent ${when(d.lastSent)}` : ""}</small></span>
              {d.kinds.length > 0 && <Button variant="quiet" size="sm" onClick={() => void stop(d)} disabled={busy} aria-label={`Stop notifications on ${d.label || d.service}`}>Stop</Button>}</li>))}</ul>
        </div>)}
      {msg && <p className={msg.ok ? "formok" : "formerr"} role={msg.ok ? "status" : "alert"}>{msg.text}</p>}
    </Card>
  );
}
