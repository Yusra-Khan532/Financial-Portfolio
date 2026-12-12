// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), the page tour: "Before showing each step, scroll its target into view and
// anchor the card to that element (below it, flipping above when there is no room)", "Dim the rest of the page", "Close the tour if the user scrolls
// away; leave 'Take the tour' to restart it" and "Keep the launcher in the same spot on every page: the right end of the section strip, as SIP Pulse
// has it". SIP Pulse's tour lives in its own engine; this is the same behaviour for React pages (the ETF page first), on the same placement code
// (lib/pageTour). The tour starts only when the reader presses "Take the tour".
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { afterScroll, placeTourCard, tourFits, tourGone, tourScrollY, TourSpot, type TourBox } from "../lib/pageTour";
import "../styles/pagetour656.css";

export type TourStepDef = { sel: string; title: string; text: string };

const rectOf = (el: Element): TourBox => { const r = el.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, width: r.width, height: r.height }; };
const reduced = () => typeof window !== "undefined" && !!window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The launcher ("Take the tour") and, while it runs, the step card, the ring and the dim.
 *  `inset(el)`: the bottom edge of whatever is sticky at the top of the screen for that target (the site header and the section strip). */
export function PageTour({ steps, inset, name }: { steps: TourStepDef[]; inset: (el: Element) => number; name: string }) {
  const [live, setLive] = useState<TourStepDef[]>([]);
  const [i, setI] = useState(-1);
  const on = i >= 0 && i < live.length;
  const card = useRef<HTMLDivElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const spot = useRef<TourSpot | null>(null);
  const moving = useRef(false);
  const stopWait = useRef<(() => void) | null>(null);
  const target = useRef<Element | null>(null);

  useEffect(() => {
    spot.current = new TourSpot(document.body, "ptour-spot");
    return () => { spot.current?.remove(); spot.current = null; };
  }, []);

  const end = useCallback((refocus = false) => {
    stopWait.current?.(); stopWait.current = null; moving.current = false; target.current = null;
    spot.current?.hide(); setI(-1);
    if (refocus) launcher.current?.focus({ preventScroll: true });
  }, []);

  const start = () => {
    const found = steps.filter((s) => document.querySelector(s.sel));
    if (!found.length) return;
    setLive(found); setI(0);
  };

  const place = useCallback(() => {
    const c = card.current, el = target.current;
    if (!c || !el) return;
    const r = rectOf(el), vw = window.innerWidth, vh = window.innerHeight;
    const p = placeTourCard(r, c.offsetWidth, c.offsetHeight, vw, vh, inset(el));
    c.style.left = p.x + "px"; c.style.top = p.y + "px"; c.style.setProperty("--ax", p.ax + "px");
    c.dataset.side = p.side; c.style.visibility = "";
    spot.current?.show(r, vw, vh);
  }, [inset]);

  // each step: measure the card while it is hidden, scroll only when the target and the card do not already fit, then place once the scroll stops
  useLayoutEffect(() => {
    if (!on) return;
    const el = document.querySelector(live[i].sel), c = card.current;
    if (!el || !c) { end(); return; }
    target.current = el;
    stopWait.current?.(); stopWait.current = null;
    c.style.visibility = "hidden";
    const show = () => {
      stopWait.current = null; moving.current = false; place();
      c.querySelector<HTMLButtonElement>("[data-tour=next]")?.focus({ preventScroll: true });
    };
    const r = rectOf(el), vh = window.innerHeight, h = c.offsetHeight, top = inset(el);
    if (tourFits(r, h, vh, top)) { show(); return; }
    moving.current = true; spot.current?.hide();
    const maxY = Math.max(0, document.documentElement.scrollHeight - vh);
    window.scrollTo({ top: tourScrollY(window.scrollY, r, h, vh, top, maxY), behavior: reduced() ? "auto" : "smooth" });
    stopWait.current = afterScroll(window, show);
  }, [on, i, live, inset, place, end]);

  // while it runs: the card follows its target; the tour closes once the target leaves the screen, and on Escape
  useEffect(() => {
    if (!on) return;
    let raf = 0;
    const check = () => {
      raf = 0;
      const el = target.current;
      if (!el || moving.current) return;
      if (tourGone(rectOf(el), window.innerHeight, inset(el))) { end(); return; }
      place();
    };
    const follow = () => { if (!raf) raf = window.requestAnimationFrame ? window.requestAnimationFrame(check) : (check(), 0); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") end(true); };
    window.addEventListener("scroll", follow, { passive: true });
    window.addEventListener("resize", follow, { passive: true });
    document.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("scroll", follow); window.removeEventListener("resize", follow); document.removeEventListener("keydown", key);
      if (raf && window.cancelAnimationFrame) window.cancelAnimationFrame(raf);
    };
  }, [on, inset, place, end]);

  useEffect(() => () => { stopWait.current?.(); }, []);

  const st = on ? live[i] : null;
  const last = i === live.length - 1;
  return (
    <>
      <button type="button" ref={launcher} className="btn ptour-btn" onClick={() => (on ? end(true) : start())} aria-expanded={on}>
        <svg width="16" height="16" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="6" fill="none" stroke="currentColor" strokeWidth="1.5" /><path d="M5.5 4.5l4 2.5-4 2.5z" fill="currentColor" /></svg>
        <span className="ptour-l">Take the tour</span><span className="ptour-s">Tour</span>
      </button>
      {st && createPortal(
        <div ref={card} className="ptour-card" role="dialog" aria-modal="false" aria-label={`${name} tour, step ${i + 1} of ${live.length}: ${st.title}`}>
          <div className="ptour-h"><span className="ptour-n">{i + 1} of {live.length}</span><b>{st.title}</b>
            <button type="button" className="ptour-x" aria-label="Close tour" onClick={() => end(true)}>×</button></div>
          <p>{st.text}</p>
          <div className="ptour-nav">
            <button type="button" className="btn sm" data-tour="skip" onClick={() => end(true)}>Skip tour</button>
            <span className="ptour-dots" aria-hidden="true">{live.map((s, k) => <i key={s.sel} className={k === i ? "on" : undefined} />)}</span>
            {i > 0 && <button type="button" className="btn sm" data-tour="back" onClick={() => setI(i - 1)}>Back</button>}
            <button type="button" className="btn sm primary" data-tour="next" onClick={() => (last ? end(true) : setI(i + 1))}>{last ? "Done" : "Next"}</button>
          </div>
        </div>, document.body)}
    </>);
}
