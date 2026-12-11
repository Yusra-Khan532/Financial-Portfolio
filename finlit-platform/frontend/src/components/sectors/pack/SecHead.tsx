// Task #537 (dev pack 47 v4.4, S1 + J1 + H1): one section header on Sector Pulse and Sector Rotation.
//   <div class="sp-sec-h spx-h spx-h9">
//     <div class="spx-h-text"><h2><span class="spx-h-n">3</span>Title <i></h2><p class="sp-sub">One line</p></div>
//     <div class="spx-h-side">[the view tabs] [tools: Why it matters, things to know, Alert me]</div>
//   </div>
// The step number sits first in the title of a step's first section; a box's view tabs (SxBox, TabGroup) move from the bar above the card into the
// header of the section that is showing. Both arrive through portals into two empty slots the header leaves for them, so the section components do not
// need to know which step or which box they are in, and a second section in the same view keeps a plain header. A page opts in with SpxHeads; without
// it (the industry page, the portfolio and fund pages that share Section) every header stays exactly as before.
import { createContext, useContext, useLayoutEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

/** The two sector pages turn the new header on for everything under them. */
export const SpxHeads = createContext(false);
export const useSpxHeads = () => useContext(SpxHeads);

/** The header of a section. `tools` sit at the right end; `after` follows the header row (Your sectors' share pickers). */
export function SecHead({ id, title, sub, tools, after, className }: { id: string; title: ReactNode; sub?: ReactNode; tools?: ReactNode; after?: ReactNode; className?: string }) {
  return (
    <div className={"sp-sec-h spx-h spx-h9 spx-h-hasside" + (className ? " " + className : "")}>
      <div className="spx-h-text"><h2 id={id}><span className="spx-nslot" /><span className="sp-h2-t">{title}</span></h2>{sub}</div>
      <div className="spx-h-side"><span className="spx-vslot" />{tools}</div>
      {after}
    </div>
  );
}

/** The first visible section header inside `box` (a step, or the open panel of a box), followed as the content loads and the panels switch. */
export function useLeadHead(box: HTMLElement | null, on = true, at?: string): HTMLElement | null {
  const [lead, setLead] = useState<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (!box || !on) { setLead(null); return; }
    let raf = 0;
    const pick = () => {
      raf = 0;
      // a header inside a hidden panel of this box does not count; the box itself being hidden (a step not open) does not matter
      const h = Array.from(box.querySelectorAll<HTMLElement>(".spx-h")).find((e) => { const hid = e.parentElement?.closest("[hidden]"); return !hid || hid === box || !box.contains(hid); }) ?? null;
      setLead((p) => (p === h ? p : h));
    };
    pick();
    if (typeof MutationObserver === "undefined") return;
    const mo = new MutationObserver(() => { if (!raf) raf = requestAnimationFrame(pick); });
    mo.observe(box, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] });
    return () => { mo.disconnect(); if (raf) cancelAnimationFrame(raf); };
  }, [box, on, at]);   // `at`: the open tab, so a switch moves the tabs in the same render pass, not a frame later
  return lead;
}

/** The step number, into the first title of a step (aria-hidden: the step bar already names it). */
export function StepNumber({ box, n }: { box: HTMLElement | null; n: number }) {
  const lead = useLeadHead(box);
  const slot = lead?.querySelector<HTMLElement>(".spx-nslot");
  return slot ? createPortal(<span className="spx-h-n" aria-hidden="true">{n}</span>, slot) : null;
}

/** A box's view tabs: into the open section's header when it has one, else in place above the panel (a panel still loading, or a page without SpxHeads). */
export function ViewsInHead({ box, on, at, children, fallback }: { box: HTMLElement | null; on: boolean; at?: string; children: ReactNode; fallback: (tabs: ReactNode) => ReactNode }) {
  const lead = useLeadHead(box, on, at);
  const slot = on ? lead?.querySelector<HTMLElement>(".spx-vslot") : null;
  if (slot) return createPortal(children, slot);
  return <>{fallback(children)}</>;
}

/** A section's header wherever it is drawn by hand: the new header under SpxHeads, else the markup it had (`bare`: a title and line with no header box). */
/** `after`: a row under the header row (task #537, B11: Your sectors' Sectors of and Count by); without SpxHeads it follows the header as it is. */
export function SecH({ id, title, sub, tools, after, className, bare }: { id: string; title: ReactNode; sub?: ReactNode; tools?: ReactNode; after?: ReactNode; className?: string; bare?: boolean }) {
  if (useSpxHeads()) return <SecHead id={id} title={title} sub={sub} tools={tools} after={after} className={className} />;
  // task #542 (R4): the title is one item of the heading's flex row (.sp-h2-t), so a wrapped title's i follows its last word, not the row's far end
  if (bare) return <><h2 id={id}><span className="sp-h2-t">{title}</span></h2>{sub}{after}</>;
  return <><div className={"sp-sec-h" + (className ? " " + className : "")}><div><h2 id={id}><span className="sp-h2-t">{title}</span></h2>{sub}</div>{tools}</div>{after}</>;
}
