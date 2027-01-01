// Task #961, fix 15: no page shows this now, since nothing on the site opens by itself. Kept with its tests should the founders want it as something a visitor opens.
// Task #553 (point 65): the Launching soon pop-up, from the team's developer pack of 6 Dec 2026 (05-launch-popup/launch-soon.html; copy and timings
// as 07-design-source/Launch.dc.html). It was mounted by pages/Home.tsx only.
//  - Once per visit (sessionStorage LAUNCH_KEY), the first time the visitor scrolls past 60 px.
//  - Never while the opening animation plays or the tool clip player is open (<html data-fl-intro> / <html data-fl-player>): a scroll then is
//    remembered, and the pop-up comes as soon as both have cleared (a MutationObserver on <html>), not while they are there.
//  - Stays 8 s (the gold line counts down); the timer pauses while the mouse is on the card or the keyboard focus is in it. Close (×), Esc or the
//    button dismiss it at once; focus that was in it goes back to where it came from. It never takes the focus itself (role="status").
//  - Visitors: "Start free" (sign-up). Members: "Got it" (just closes).
//  - Only while paid plans are not launched (SHOW_PRICES false): its message is that they are coming. It names no price.
// The copy describes; it gives no advice.
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { SHOW_PRICES } from "../lib/config";
import { MARK_ARROW, MARK_BOTTOM, MARK_LEFT, MARK_RIGHT } from "../components/markPaths";
import { INTRO_ATTR, PLAYER_ATTR, screenBusy } from "./introState";
import "./launch-soon.css";

export const LAUNCH_KEY = "finlit-launch";
/** How long it stays, and how long it takes to leave. The countdown line starts 0.4 s after it rises (the pack's DUR + 400). */
export const LAUNCH_MS = 8000;
export const LAUNCH_OUT_MS = 460;
/** Scrolled this far down before it shows. */
export const LAUNCH_SCROLL_PX = 60;
/** Phones: the pop-up sits above the bottom bar (launch-soon.css: bottom 84px at 760 px and below). */
export const PHONE_QUERY = "(max-width: 760px)";
export const LAUNCH_BODY = "Free works today. Gold, Platinum and the one-need plans open soon, and we will let you know the day they do.";

function launchSeen(): boolean {
  try { return sessionStorage.getItem(LAUNCH_KEY) === "1"; } catch { return false; }
}

function isPhone(): boolean {
  try { return matchMedia(PHONE_QUERY).matches; } catch { return false; }
}

export function LaunchSoon({ signedIn = false }: { signedIn?: boolean }) {
  const [state, setState] = useState<"off" | "in" | "out">("off");
  const [phone, setPhone] = useState(isPhone);
  const [paused, setPaused] = useState(false);
  const card = useRef<HTMLDivElement>(null);
  const timer = useRef(0), outTimer = useRef(0);
  const left = useRef(LAUNCH_MS + 400), started = useRef(0);
  const holds = useRef({ pointer: false, focus: false });
  const returnTo = useRef<HTMLElement | null>(null);

  const live = useRef<"off" | "in" | "out">("off");
  const go = useCallback((s: "off" | "in" | "out") => { live.current = s; setState(s); }, []);

  const close = useCallback(() => {
    window.clearTimeout(timer.current);
    if (live.current !== "in") return;
    const c = card.current;
    if (c && c.contains(document.activeElement)) {                     // the focus was in it: back to where it came from
      const back = returnTo.current;
      if (back && back.isConnected) back.focus(); else (document.activeElement as HTMLElement | null)?.blur();
    }
    go("out");
    outTimer.current = window.setTimeout(() => go("off"), LAUNCH_OUT_MS);
  }, [go]);

  const run = useCallback(() => { started.current = Date.now(); window.clearTimeout(timer.current); timer.current = window.setTimeout(close, left.current); }, [close]);
  const hold = useCallback((why: "pointer" | "focus", on: boolean) => {
    const was = holds.current.pointer || holds.current.focus;
    holds.current[why] = on;
    const now = holds.current.pointer || holds.current.focus;
    if (now === was) return;
    setPaused(now);
    if (now) { window.clearTimeout(timer.current); left.current = Math.max(600, left.current - (Date.now() - started.current)); }
    else run();
  }, [run]);

  // the trigger: once per visit, on the first scroll past 60 px, never while the animation or the player holds the screen
  useEffect(() => {
    if (SHOW_PRICES || launchSeen()) return;
    const root = document.documentElement;
    let waiting = false, done = false;
    const show = () => {
      if (done) return;
      done = true;
      try { sessionStorage.setItem(LAUNCH_KEY, "1"); } catch { /* private mode: once per page load */ }
      setPhone(isPhone());
      left.current = LAUNCH_MS + 400;
      go("in");
    };
    const onScroll = (e: Event) => {
      if (done) return;
      const t = e.target as Element | Document | null;
      const y = (t && t instanceof Element ? t.scrollTop : 0) || window.scrollY || root.scrollTop || 0;
      if (y <= LAUNCH_SCROLL_PX) return;
      if (screenBusy(root)) { waiting = true; return; }                 // try again when they clear
      show();
    };
    const mo = new MutationObserver(() => { if (waiting && !screenBusy(root)) show(); });
    mo.observe(root, { attributes: true, attributeFilter: [INTRO_ATTR, PLAYER_ATTR] });
    document.addEventListener("scroll", onScroll, { capture: true, passive: true });
    return () => { mo.disconnect(); document.removeEventListener("scroll", onScroll, { capture: true }); };
  }, [go]);

  // while it is up: its timer, Esc, and the phone layout
  useEffect(() => {
    if (state !== "in") return;
    run();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    document.addEventListener("keydown", onKey);
    let mq: MediaQueryList | null = null;
    const onMq = () => setPhone(!!mq?.matches);
    try { mq = matchMedia(PHONE_QUERY); mq.addEventListener("change", onMq); } catch { /* no matchMedia */ }
    return () => { window.clearTimeout(timer.current); document.removeEventListener("keydown", onKey); mq?.removeEventListener("change", onMq); };
  }, [state, run, close]);

  useEffect(() => () => { window.clearTimeout(timer.current); window.clearTimeout(outTimer.current); }, []);

  if (state === "off") return null;
  const body = <p className="fls-b">{LAUNCH_BODY}</p>;
  const arrow = <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M4 10h12M11 5l5 5-5 5" /></svg>;
  return (
    <div className="fls" data-testid="launch-soon">
      <div ref={card} className={"fls-card" + (phone ? " fls-ph" : "") + (state === "out" ? " fls-out" : "") + (paused ? " fls-paused" : "")} role="status" aria-live="polite"
        style={{ ["--fls-dur" as string]: LAUNCH_MS / 1000 + "s" }}
        onPointerEnter={(e) => { if (e.pointerType === "mouse") hold("pointer", true); }}
        onPointerLeave={() => hold("pointer", false)}
        onFocus={(e) => { if (!holds.current.focus && !card.current?.contains(e.relatedTarget as Node)) returnTo.current = e.relatedTarget as HTMLElement | null; hold("focus", true); }}
        onBlur={(e) => { if (!card.current?.contains(e.relatedTarget as Node)) hold("focus", false); }}>
        <span className="fls-mark" aria-hidden="true">
          <svg viewBox="0 0 440 365"><polygon style={{ fill: "var(--ui-fls-m1)" }} points={MARK_LEFT} /><polygon style={{ fill: "var(--ui-fls-m3)" }} points={MARK_RIGHT} /><polygon style={{ fill: "var(--ui-fls-m2)" }} points={MARK_BOTTOM} /><path style={{ fill: "var(--ui-fls-ma)" }} d={MARK_ARROW} /></svg>
        </span>
        <div>
          <p className="fls-eye"><span className="fls-dot" aria-hidden="true" />Launching soon</p>
          <p className="fls-t">The full FinLit is <em>almost here</em></p>
          {!phone && body}
        </div>
        {phone && body}
        <div className="fls-act">
          {signedIn
            ? <button type="button" className="fls-go" onClick={close}>Got it{arrow}</button>
            : <Link className="fls-go" to="/login?mode=signup" onClick={close}>Start free{arrow}</Link>}
        </div>
        <button type="button" className="fls-x" aria-label="Close" onClick={close}><svg width="14" height="14" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15" /></svg></button>
        <span className="fls-bar" aria-hidden="true"><i /></span>
      </div>
    </div>
  );
}
