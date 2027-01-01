// Task #961, fix 4: the one button of every locked part. While plans are not on sale (lib/config SHOW_PRICES, "plans on sale: yes or no") it reads
// "Notify me" and leaves an address for the one email that says the plan is open; on launch day the same setting turns every one back to "Unlock with ...".
// It promises no date, price or discount.
import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router";
import { apiSend, ApiError } from "../lib/api";
import { useAuthMaybe } from "../lib/auth";
import { SHOW_PRICES } from "../lib/config";
import { DEMO } from "../lib/demo";
import { Icon } from "../lib/icons";
import { planName } from "../lib/planNames";
import { TIER, useUI, type Gate as PlanGate } from "../lib/ui";
import "./planbutton.css";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const BAD_EMAIL = "Please enter a valid email address.";

type Props = {
  tier: PlanGate;
  /** The locked part, as the page names it: kept with the address. */
  feature: string;
  className?: string;
  /** The part opens with any paid plan, not one named plan. */
  anyPaid?: boolean;
  arrow?: boolean;
  /** What the button does once plans are on sale; by default the plan page for this tier. */
  onUnlock?: () => void;
};

export function PlanButton({ tier, feature, className = "btn primary", anyPaid = false, arrow = false, onUnlock }: Props) {
  const { upgrade } = useUI();
  const [open, setOpen] = useState(false), opener = useRef<HTMLButtonElement>(null);
  const look: PlanGate = tier === "silver" || tier === "equity" || tier === "combined" ? "gold" : tier, name = anyPaid ? "a paid plan" : TIER[look]?.n ?? planName(tier);
  if (SHOW_PRICES) return <button type="button" className={className} onClick={onUnlock ?? (() => upgrade(tier, `${feature} is part of ${name}.`))}>Unlock with {name}{arrow && <> <Icon name="arrow" /></>}</button>;
  return (<>
    <button ref={opener} type="button" className={className} aria-haspopup="dialog" onClick={() => setOpen(true)}>Notify me</button>
    {open && <NotifyBox plan={anyPaid ? "gold" : look} when={anyPaid ? "the paid plans open" : `${name} opens`} feature={feature} onClose={() => { setOpen(false); opener.current?.focus(); }} />}
  </>);
}

/** The small box. A signed-in member's one tap on the button has already sent it, so the box opens on its answer. */
export function NotifyBox({ plan, when, feature, onClose }: { plan: string; when: string; feature: string; onClose: () => void }) {
  const member = useAuthMaybe()?.user ?? null, page = useLocation().pathname, id = useId();
  const [email, setEmail] = useState(""), [trap, setTrap] = useState(""), [err, setErr] = useState("");
  const [state, setState] = useState<"ask" | "busy" | "done">(member ? "busy" : "ask");
  const box = useRef<HTMLDivElement>(null), sent = useRef(false);

  const send = async (to?: string) => {
    setState("busy"); setErr("");
    try { if (!DEMO) await apiSend("POST", "/api/notify/plan", { plan, feature: feature.slice(0, 120), page: page.slice(0, 200), ...(to ? { email: to, website: trap } : {}) }); setState("done"); }
    catch (e) {
      const s = e instanceof ApiError ? e.status : 0;
      setErr(s === 422 ? BAD_EMAIL : s === 429 ? "Too many tries from this network. Please try again in a little while." : "We could not save this just now. Please try again.");
      setState("ask");
    }
  };
  useEffect(() => { if (member && !sent.current) { sent.current = true; void send(); } }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { (box.current?.querySelector<HTMLElement>("input:not([tabindex='-1'])") ?? box.current?.querySelector<HTMLElement>("button"))?.focus(); }, [state === "done"]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.stopPropagation(); onClose(); return; }
      if (e.key !== "Tab" || !box.current) return;
      const f = [...box.current.querySelectorAll<HTMLElement>("a[href],button:not([disabled]),input:not([tabindex='-1'])")], on = document.activeElement;
      if (!f.length) return;
      if (e.shiftKey && on === f[0]) { e.preventDefault(); f[f.length - 1].focus(); } else if (!e.shiftKey && on === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    };
    document.addEventListener("keydown", key, true);
    return () => document.removeEventListener("keydown", key, true);
  }, [onClose]);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const to = email.trim();
    if (!EMAIL.test(to)) { setErr(BAD_EMAIL); return; }
    void send(to);
  };
  let body: ReactNode;
  if (state === "done") body = <p className="pnb-done" role="status"><Icon name="check" />Done. We will email you when {when}.</p>;
  else if (member) body = err
    ? <><p className="pnb-err" role="alert">{err}</p><div className="pnb-row"><button type="button" className="btn primary" onClick={() => void send()}>Try again</button></div></>
    : <p role="status">Saving…</p>;
  else body = (
    <form onSubmit={submit} noValidate>
      <label htmlFor={`${id}e`}>Email address</label>
      <input id={`${id}e`} type="email" inputMode="email" autoComplete="email" maxLength={254} placeholder="you@example.com" value={email} aria-invalid={!!err} aria-describedby={err ? `${id}x` : undefined}
        onChange={(e) => { setEmail(e.target.value); setErr(""); }} />
      <input className="pnb-trap" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" aria-label="Leave this field empty" value={trap} onChange={(e) => setTrap(e.target.value)} />
      {err && <p id={`${id}x`} className="pnb-err" role="alert">{err}</p>}
      <div className="pnb-row"><button className="btn primary" disabled={state === "busy"}>{state === "busy" ? "Saving…" : "Notify me"}</button></div>
    </form>);
  return createPortal(
    <div className="pnb-back" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div ref={box} className="pnb-dlg" role="dialog" aria-modal="true" aria-labelledby={`${id}t`}>
        <button type="button" className="pnb-x" aria-label="Close" onClick={onClose}>×</button>
        <h2 id={`${id}t`}>Get one email when {when}.</h2>
        {body}
        <p className="pnb-why">We use your address only for this notice. <Link to="/legal/privacy" onClick={onClose}>Privacy policy</Link></p>
      </div>
    </div>, document.body);
}
