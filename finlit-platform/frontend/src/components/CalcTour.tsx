// Task #732 (the team's calculators QA report, 12 Dec 2026, "Guided tour for the calculator pages"): one short tour shared by the six calculators, so each
// explains itself the same way.
// - When it shows: a small "Take a 30-second tour" chip beside the page title on the first visit (never a blocking overlay); "done" or "dismissed" is
//   remembered per calculator (this browser), after which the chip reads "Tour" so it can be replayed.
// - Shape: 4 to 6 steps, one area lit at a time (the rest of the page dimmed), Next / Back / Skip, a "2 of 5" counter; Escape or a click outside closes
//   it; the keyboard focus moves to each lit area (→ and ← move between steps); the card sits above or below the area, never on it; both themes.
// - Measure it: started, each step, finished and skipped are sent as one analytics event (lib/analytics trackEvent: only after Accept).
// It describes the page; it says nothing about what to buy or sell.
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { trackEvent } from "../lib/analytics";
import "../styles/calc-tour.css";

export type TourStep = { sel: string; title: string; text: string };
const KEY = (id: string) => `finlit.tour.${id}`;
const readState = (id: string): string | null => { try { return localStorage.getItem(KEY(id)); } catch { return null; } };
const writeState = (id: string, v: "done" | "dismissed") => { try { localStorage.setItem(KEY(id), v); } catch { /* storage blocked: this visit only */ } };
const visible = (el: Element | null): el is HTMLElement => !!el && el instanceof HTMLElement && el.getClientRects().length > 0 && !el.closest("[hidden]");
const reduced = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Where the card goes: under the lit area when there is room, else above it, kept inside the window; never over the area itself. */
export function placeCard(r: { top: number; bottom: number; left: number; width: number }, card: { w: number; h: number }, view: { w: number; h: number }, gap = 12) {
  const left = Math.max(12, Math.min(view.w - card.w - 12, r.left + r.width / 2 - card.w / 2));
  const below = r.bottom + gap + card.h <= view.h - 8;
  const above = r.top - gap - card.h >= 8;
  const top = below || !above ? Math.min(r.bottom + gap, Math.max(8, view.h - card.h - 8)) : r.top - gap - card.h;
  return { left, top, side: below || !above ? "below" : "above" } as const;
}

/** The chip beside the title, and the tour itself. `steps` are the page's own areas; a step whose area is not on the page now (another tab) is skipped. */
export function CalcTour({ id, name, steps, openRef }: { id: string; name: string; steps: TourStep[]; openRef?: React.MutableRefObject<(() => void) | null> }) {
  const [seen, setSeen] = useState<string | null>(() => readState(id));
  const [at, setAt] = useState<number | null>(null);
  const live = useRef<TourStep[]>([]);
  const start = useCallback(() => {
    live.current = steps.filter((s) => visible(document.querySelector(s.sel)));
    if (!live.current.length) return;
    setAt(0); trackEvent("calc_tour", { calc: id, action: "start", step: 1 });
  }, [id, steps]);
  useEffect(() => { if (openRef) openRef.current = start; }, [openRef, start]);
  const end = (how: "done" | "dismissed") => {
    trackEvent("calc_tour", { calc: id, action: how === "done" ? "finish" : "skip", step: (at ?? 0) + 1 });
    writeState(id, how); setSeen(how); setAt(null);
  };
  return (<>
    <button type="button" className={"ctour-chip" + (seen ? " seen" : "")} onClick={start} aria-haspopup="dialog">
      <span aria-hidden="true">▶</span>{seen ? "Tour" : "Take a 30-second tour"}<span className="sr-only"> of the {name}</span>
    </button>
    {at != null && live.current[at] && <TourCard step={live.current[at]} n={at} total={live.current.length} name={name}
      onBack={() => setAt(Math.max(0, at - 1))} onNext={() => { if (at + 1 >= live.current.length) end("done"); else { setAt(at + 1); trackEvent("calc_tour", { calc: id, action: "step", step: at + 2 }); } }}
      onSkip={() => end("dismissed")} />}
  </>);
}

function TourCard({ step, n, total, name, onBack, onNext, onSkip }: { step: TourStep; n: number; total: number; name: string; onBack: () => void; onNext: () => void; onSkip: () => void }) {
  const card = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number; side: "below" | "above" } | null>(null);
  const target = useRef<HTMLElement | null>(null);
  const place = useCallback(() => {
    const el = target.current, c = card.current;
    if (!el || !c) return;
    setPos(placeCard(el.getBoundingClientRect(), { w: c.offsetWidth, h: c.offsetHeight }, { w: innerWidth, h: innerHeight }));
  }, []);
  useLayoutEffect(() => {
    const el = document.querySelector<HTMLElement>(step.sel);
    target.current = el;
    if (!el) return;
    el.classList.add("ctour-on");
    const hadTab = el.hasAttribute("tabindex");
    if (!hadTab) el.setAttribute("tabindex", "-1");
    el.scrollIntoView?.({ block: "center", behavior: reduced() ? "auto" : "smooth" });
    el.focus?.({ preventScroll: true });
    place();
    const t = window.setTimeout(place, reduced() ? 0 : 450);   // after the smooth scroll has settled
    return () => { window.clearTimeout(t); el.classList.remove("ctour-on"); if (!hadTab) el.removeAttribute("tabindex"); };
  }, [step.sel, place]);
  useEffect(() => {
    const on = () => place();
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); onSkip(); }
      else if (e.key === "ArrowRight" && !(e.target as Element)?.closest?.("input, textarea, select, [role=tablist], [role=radiogroup]")) { e.preventDefault(); onNext(); }
      else if (e.key === "ArrowLeft" && !(e.target as Element)?.closest?.("input, textarea, select, [role=tablist], [role=radiogroup]")) { e.preventDefault(); onBack(); }
    };
    const away = (e: PointerEvent) => { const t = e.target as Node; if (!card.current?.contains(t) && !target.current?.contains(t)) onSkip(); };
    addEventListener("scroll", on, { passive: true }); addEventListener("resize", on); addEventListener("keydown", key); addEventListener("pointerdown", away, true);
    return () => { removeEventListener("scroll", on); removeEventListener("resize", on); removeEventListener("keydown", key); removeEventListener("pointerdown", away, true); };
  }, [place, onNext, onBack, onSkip]);
  return createPortal(
    <div ref={card} className={"ctour-card" + (pos ? " " + pos.side : "")} role="dialog" aria-modal="false" aria-labelledby="ctour-t" aria-describedby="ctour-x"
      style={pos ? { left: pos.left, top: pos.top } : { visibility: "hidden" }}>
      <p className="ctour-n">{n + 1} of {total} · {name}</p>
      <h2 id="ctour-t">{step.title}</h2>
      <p id="ctour-x">{step.text}</p>
      <div className="ctour-acts">
        <button type="button" className="ctour-skip" onClick={onSkip}>Skip</button>
        <span>
          {n > 0 && <button type="button" className="ctour-b" onClick={onBack}>Back</button>}
          <button type="button" className="ctour-b go" onClick={onNext}>{n + 1 >= total ? "Done" : "Next"}</button>
        </span>
      </div>
    </div>, document.body);
}

// ------------------------------------------------------------------------------------------------------------- the six calculators' steps
const SAVE = "Results are scenarios from your numbers, not forecasts.";
export const TOURS: Record<string, TourStep[]> = {
  eps: [
    { sel: ".eps .dcf-co", title: "Start from a company", text: "Search a company to fill the fields with its latest figures, or type your own numbers." },
    { sel: ".eps .eps-top", title: "The inputs", text: "Net profit, shares and the share price matter most. The quick picks (5% to 25%) set the growth you assume." },
    { sel: ".eps .eps-kpis", title: "The answer", text: "EPS, P/E, PEG and the 5-year EPS stay in view. If a field is wrong, the card says which one (\"Fix net profit\") and takes you to it." },
    { sel: ".eps #eps-t-valuation", title: "Try a scenario", text: "Scenarios & valuation and Sensitivity change one assumption at a time. Change growth to 15% and watch the value move." },
    { sel: ".eps .eps-res", title: "Read the working", text: "Every result shows its formula with your numbers under it, so you can check it." },
    { sel: ".eps #eps-t-export", title: "Save or share", text: `Copy a link, download a CSV or print. ${SAVE}` },
  ],
  dcf: [
    { sel: ".dcx .dcx-co", title: "Start from a company", text: "Search a company to fill the fields with its latest figures, or type your own numbers." },
    { sel: ".dcx .dcx-in", title: "The inputs", text: "Starting free cash flow, growth and the discount rate matter most. The 5% / 10% / 15% chips are quick presets." },
    { sel: '.dcx [data-k="gT"]', title: "Terminal growth", text: "Terminal growth must stay below the discount rate: it is the most common error, and the field says so when it happens." },
    { sel: ".dcx .dcx-res", title: "The answer", text: "The value per share and its one-line meaning (\"Price above value by 72.5%\"). A field that is wrong is listed here." },
    { sel: ".dcx .dcx-detail", title: "Try a scenario, read the working", text: "Bear, base, bull and the sensitivity grid change one assumption at a time; How it is built and Year by year show every number, so you can check it." },
    { sel: ".dcx .dcx-acts", title: "Save or share", text: `Copy a link, download a CSV, print, or save the scenario. ${SAVE}` },
  ],
  reverse: [
    { sel: ".rv .rv-modes", title: "What to solve for", text: "Pick the one number the price needs: revenue growth, the final-year margin, the exit multiple or the return. The others stay as you set them." },
    { sel: ".rv .rv-co", title: "Start from a company", text: "Search a company to fill the fields with its reported figures; every field stays editable." },
    { sel: ".rv .rv-as", title: "The inputs", text: "Growth, margin, exit multiple and discount rate. A box with a wrong value turns red and says why." },
    { sel: ".rv .rv-res", title: "The answer", text: "The number today's price needs, in one sentence, with the other assumptions beside it." },
    { sel: ".rv .rv-miss", title: "Try a scenario", text: "What a miss (or a beat) on each assumption does to the value and the return; try your own change at the foot of the table." },
    { sel: ".rv .rv-dr", title: "Save or share", text: `Every assumption with its source, a link to this view and the working as a CSV. ${SAVE}` },
  ],
  sip: [
    { sel: ".sip-page .sip-mode", title: "Normal or Step-up", text: "A Normal SIP puts in the same amount every month; a Step-up SIP raises it once a year." },
    { sel: ".sip-page .sip-in", title: "The inputs", text: "The monthly amount, the period and the return you assume. A box outside its range says so, and the last valid value is used until then." },
    { sel: ".sip-page .sip-out", title: "The answer", text: "What the plan could grow to, what you put in and the gain, plus the amount in today's money." },
    { sel: ".sip-page .sip-tabs", title: "Try a scenario", text: "The goal planner, the cost of waiting and the after-tax estimate each change one thing about the plan." },
    { sel: ".sip-page .sip-pane", title: "Read the working", text: "The year-by-year table shows every number, so you can check it." },
    { sel: ".sip-page .sip-acts", title: "Save or share", text: `Copy a link or download a CSV. ${SAVE}` },
  ],
  ratio: [
    { sel: ".rrc-page .rrc-in", title: "The inputs", text: "Paste the returns (or prices) and choose their frequency; the rate turns into a rate for each period." },
    { sel: ".rrc-page .rrc-res", title: "The answer", text: "The ratio, how it is usually read, and the figures behind it. A wrong entry is named under its box." },
    { sel: ".rrc-page .rrc-grid", title: "Try a scenario", text: "Change the frequency or the rate and watch the ratio move." },
    { sel: ".rrc-page .rrc-tpane", title: "Read the working", text: "Each period's return, its excess and its square, so you can check every number." },
    { sel: ".rrc-page .rrc-adv", title: "Save or share", text: "Copy a link or download a CSV under Advanced options. The ratio describes past returns; it is not a forecast." },
  ],
};
