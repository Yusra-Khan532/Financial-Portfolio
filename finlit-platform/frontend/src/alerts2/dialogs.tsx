// Task #958: the pop-ups of the new Alerts page: Settings, Connect WhatsApp (number, then code), which company news is sent, and an alert of the old form.
import { useEffect, useId, useRef, useState } from "react";
import { buttonClass } from "../components/ui/Button";
import { describe, fixedTarget, isEvent } from "../lib/alertCatalog";
import { NewsList, Sheet, type Say } from "./parts";
import { clock, longDay, phoneText, useCatalog, useChange, why, type OldAlert, type Page } from "./data";

const QUIET = [["20:00-08:00", "8 pm to 8 am"], ["22:00-07:00", "10 pm to 7 am"], ["", "No quiet hours"]] as const;
const WEEKLY = [["fri_1900", "Friday, 7:00 pm"], ["sat_0900", "Saturday, 9:00 am"], ["sun_1800", "Sunday, 6:00 pm"]] as const;
const PAUSE = [["", "Not paused"], ["tomorrow", "Until tomorrow"], ["week", "For a week"], ["always", "Until I turn it on"]] as const;
export const pausedText = (until: string) => (until === "always" ? "until you turn them on" : `until ${longDay(until)}, ${clock(until)}`);
/** The words the member agrees to; stored with the time and the number. */
export const AGREED = "By tapping Send code you agree to get FinLit alerts on WhatsApp. Reply STOP to end them.";

export function SettingsSheet({ p, say, onClose, onPhone }: { p: Page; say: Say; onClose: () => void; onPhone: () => void }) {
  const change = useChange(), s = p.settings, w = p.whatsapp, [err, setErr] = useState(""), [busy, setBusy] = useState(false);
  const quiet = s.quiet_from ? `${s.quiet_from}-${s.quiet_to}` : "";
  const save = async (b: Parameters<typeof change.settings>[0], back?: Parameters<typeof change.settings>[0]) => {
    setErr("");
    try { await change.settings(b); say("Settings saved", back && (() => change.settings(back).catch((e) => say(why(e))))); } catch (e) { setErr(why(e)); }
  };
  const quietOf = (v: string) => { const [from, to] = v.split("-"); return { quiet_from: from || null, quiet_to: to || null }; };
  const off = async () => { setBusy(true); try { await change.disconnect(); say("WhatsApp is off. Alerts stay on the dashboard."); } catch (e) { setErr(why(e)); } finally { setBusy(false); } };
  return (
    <Sheet title="Settings" onClose={onClose} foot={<><p className={"al2-note" + (err ? " bad" : "")} role="status">{err || "Reply STOP on WhatsApp to end all alerts."}</p><button type="button" className={buttonClass("secondary")} onClick={onClose}>Done</button></>}>
      <div>
        <div className="al2-setr"><div><b>WhatsApp</b><p className="al2-sm">{!w.in_plan ? "Part of every paid plan" : w.connected ? `${phoneText(w.phone_end)}. ${w.used} of ${w.limit} messages used` : w.stopped ? "You replied STOP, so it is off" : "Not connected"}</p></div>
          {w.in_plan && <span className="al2-ac"><button type="button" className={buttonClass("secondary", "sm")} onClick={onPhone}>{w.connected ? "Change" : "Connect"}</button>{w.connected && <button type="button" className={buttonClass("secondary", "sm")} disabled={busy} onClick={off}>Turn off</button>}</span>}</div>
        <div className="al2-setr"><div><b>Pause everything</b><p className="al2-sm">Your choices stay as they are</p></div>
          <select className="al2-sel" aria-label="Pause everything" value={s.paused_until ? (s.paused_until === "always" ? "always" : "now") : ""}
            onChange={(e) => save({ pause: e.target.value || null }, !s.paused_until ? { pause: null } : s.paused_until === "always" ? { pause: "always" } : undefined)}>
            {s.paused_until && s.paused_until !== "always" && <option value="now" disabled>Paused {pausedText(s.paused_until)}</option>}{PAUSE.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
        <div className="al2-setr"><div><b>Quiet hours</b><p className="al2-sm">Held, then sent in the morning</p></div>
          <select className="al2-sel" aria-label="Quiet hours" value={quiet} onChange={(e) => save(quietOf(e.target.value), quietOf(quiet))}>
            {!QUIET.some((x) => x[0] === quiet) && <option value={quiet} disabled>{s.quiet_from} to {s.quiet_to}</option>}{QUIET.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
        <div className="al2-setr"><div><b>Weekly message</b><p className="al2-sm">Big deals and fund scores together</p></div>
          <select className="al2-sel" aria-label="Weekly message time" value={s.weekly_at} onChange={(e) => save({ weekly_at: e.target.value }, { weekly_at: s.weekly_at })}>{WEEKLY.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
      </div>
    </Sheet>
  );
}

export function PhoneSheet({ say, onClose }: { say: Say; onClose: () => void }) {
  const change = useChange(), id = useId();
  const [step, setStep] = useState<1 | 2>(1), [phone, setPhone] = useState(""), [code, setCode] = useState(""), [note, setNote] = useState<[string, boolean]>(["", false]), [busy, setBusy] = useState(false);
  const box = useRef<HTMLInputElement>(null), digits = phone.replace(/\D/g, "").replace(/^(?:91|0)(?=\d{10}$)/, "");
  useEffect(() => { box.current?.focus(); }, [step]);
  const send = async (again = false) => {
    if (!/^[6-9]\d{9}$/.test(digits)) {
      setNote([digits.length < 10 ? `${10 - digits.length} more digit${digits.length === 9 ? "" : "s"} needed.` : digits.length > 10 ? "A mobile number has 10 digits." : "Indian mobile numbers start with 6, 7, 8 or 9.", true]);
      box.current?.focus(); return;
    }
    setBusy(true);
    try { await change.code(digits, AGREED); setNote([again ? "A new code is on its way." : "", false]); setCode(""); setStep(2); } catch (e) { setNote([why(e, "The code could not be sent. Try again."), true]); } finally { setBusy(false); }
  };
  const verify = async () => {
    if (!/^\d{6}$/.test(code)) { setNote(["Enter all 6 digits.", true]); box.current?.focus(); return; }
    setBusy(true);
    try { await change.verify(code); say("WhatsApp is connected"); onClose(); } catch (e) { setNote([why(e, "That did not work. Try again."), true]); setBusy(false); }
  };
  return (
    <Sheet title={step === 1 ? "Connect WhatsApp" : "Enter the code"} sub={step === 1 ? "We send a 6-digit code to check the number is yours." : `Sent to the number ending ${digits.slice(-4)}.`} onClose={onClose}
      foot={<>{step === 2 && <span className="al2-ac"><button type="button" className="al2-lk" onClick={() => { setNote(["", false]); setStep(1); }}>Change number</button><button type="button" className="al2-lk" disabled={busy} onClick={() => send(true)}>Send again</button></span>}
        <button type="button" className={buttonClass("primary", "md", "al2-go")} disabled={busy} onClick={() => (step === 1 ? send() : verify())}>{busy ? "One moment…" : step === 1 ? "Send code" : "Connect"}</button></>}>
      <form className="al2-fld" onSubmit={(e) => { e.preventDefault(); void (step === 1 ? send() : verify()); }}>
        <label htmlFor={id}>{step === 1 ? "Mobile number" : "6-digit code"}</label>
        {step === 1 ? <div className="al2-unit"><i>+91</i><input ref={box} id={id} className="al2-inp" inputMode="numeric" autoComplete="tel-national" maxLength={14} aria-describedby={id + "n"} value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
          : <input ref={box} id={id} className="al2-inp" inputMode="numeric" autoComplete="one-time-code" maxLength={6} aria-describedby={id + "n"} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} />}
        <p id={id + "n"} className={"al2-note" + (note[1] ? " bad" : "")} role="status">{note[0] || (step === 2 ? "The code works for 10 minutes." : "")}</p>
        {step === 1 && <p className="al2-note">{AGREED}</p>}
      </form>
    </Sheet>
  );
}

export function NewsSheet({ onClose }: { onClose: () => void }) {
  const c = useCatalog().data;
  return <Sheet title="Company news we send" sub="Only filings of these 10 kinds." onClose={onClose}>{c ? <NewsList kinds={c.news} left={c.news_left_out} /> : null}</Sheet>;
}

/** An alert of the old form that has no exact match among the ready-made ones: its value can change, and it can be deleted. */
export function OldSheet({ a, say, onClose }: { a: OldAlert; say: Say; onClose: () => void }) {
  const change = useChange(), [v, setV] = useState(String(a.value ?? "")), [err, setErr] = useState(""), [sure, setSure] = useState(false), [busy, setBusy] = useState(false);
  const may = !isEvent(a.metric) && fixedTarget(a.metric, a.op) == null && !a.retired, n = Number(v), ok = may && v.trim() !== "" && Number.isFinite(n) && n !== a.value;
  const run = async (f: () => Promise<unknown>, done: string) => { setBusy(true); try { await f(); say(done); onClose(); } catch (e) { setErr(why(e)); setBusy(false); } };
  return (
    <Sheet title="Edit alert" sub={`${a.name ?? "Your list"}. ${describe(a)}`} onClose={onClose}
      foot={<><button type="button" className="al2-lk bad" disabled={busy} onClick={() => (sure ? run(() => change.oldRemove(a.id), "Deleted") : setSure(true))}>{sure ? "Yes, delete it" : "Delete"}</button>
        <p className={"al2-note" + (err ? " bad" : "")} role="status">{err || (sure ? "This alert cannot be brought back." : "")}</p>{may && <button type="button" className={buttonClass("primary", "md", "al2-go")} disabled={!ok || busy} onClick={() => run(() => change.old(a.id, { value: n }), "Saved")}>Save</button>}</>}>
      {may ? <label className="al2-fld"><span>{a.label}{a.unit ? `, ${a.unit}` : ""}</span><input className="al2-inp" inputMode="decimal" value={v} onChange={(e) => setV(e.target.value.replace(/[^0-9.\-]/g, ""))} /></label>
        : <p className="al2-note">This alert has no value to change. You can turn it on or off in the list, or delete it.</p>}
    </Sheet>
  );
}
