// Task #715 part B (02): the i buttons of All companies and Earnings calls. The site's one InfoButton (components/InfoButton.tsx), with the pack's text
// word for word. One opens at a time on the page; Escape, the × or a click outside closes it; on a phone it opens as a bottom sheet. Its spoken name is
// "About <name>". The box opens under the i and turns to the left near the right edge, so it never runs off the screen.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { InfoButton } from "../../InfoButton";
import { Sheet } from "./Sheet";
import { aboutLabel, tipOf, type TipKey } from "./texts";
import { usePhone } from "./data";

type Opts = Parameters<typeof tipOf>[1];
let closeOpen: (() => void) | null = null;
/** Closes the open i box, if any (a popover opening closes it: one thing open at a time). */
export const closeTips = () => closeOpen?.();

export function Tip({ k, o, up }: { k: TipKey; o?: Opts; up?: boolean }) {
  const [open, setOpen] = useState(false), [side, setSide] = useState<"l" | "r">("l");
  const btn = useRef<HTMLButtonElement>(null), box = useRef<HTMLDivElement>(null);
  const phone = usePhone(), tip = tipOf(k, o);
  const close = (focus = false) => { setOpen(false); if (closeOpen === closer.current) closeOpen = null; if (focus) btn.current?.focus(); };
  const closer = useRef(() => close());
  closer.current = () => close();
  useEffect(() => {
    if (!open || phone) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); close(true); } };
    const down = (e: MouseEvent) => { const t = e.target as Node; if (!btn.current?.contains(t) && !box.current?.contains(t)) close(); };
    document.addEventListener("keydown", key); document.addEventListener("mousedown", down);
    return () => { document.removeEventListener("keydown", key); document.removeEventListener("mousedown", down); };
  }, [open, phone]); // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => {
    if (!open || phone || !btn.current) return;
    const r = btn.current.getBoundingClientRect(), vw = document.documentElement.clientWidth;
    setSide(r.left + 340 + 16 > vw ? "r" : "l");
  }, [open, phone]);
  const toggle = (e: React.MouseEvent) => {
    e.preventDefault(); e.stopPropagation();
    if (open) { close(true); return; }
    const was = closeOpen; closeOpen = () => closer.current(); was?.();
    closeOpen = () => closer.current();
    setOpen(true);
  };
  return <span className="d7b-iw" onClick={(e) => e.stopPropagation()}>
    <InfoButton ref={btn} className="d7b-ib" label={aboutLabel(k, o)} aria-expanded={open} data-tip={k} onClick={toggle} />
    {open && !phone && <div ref={box} className={"d7b-tip " + side + (up ? " up" : "")} role="dialog" aria-label={tip.t}>
      <div className="d7b-tip-h"><b>{tip.t}</b><button type="button" className="d7b-x" aria-label="Close" onClick={() => close(true)}>×</button></div>
      <p>{tip.b}</p>
    </div>}
    {open && phone && <Sheet title={tip.t} onClose={() => close(true)}><p className="d7b-tip-sb">{tip.b}</p></Sheet>}
  </span>;
}
