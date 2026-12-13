// Task #621, pack 01: the (i) of a Phase 1 part. The button is the site's one info button (InfoButton: the 18 px circle with its 32 px tap area,
// InfoButton.test.tsx); `p1-i` is only the hook, and the note it opens is the part's own.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { InfoButton } from "../../components/InfoButton";
import { useOutside } from "../../lib/outside";
import { useHoverOpen } from "../../lib/hoverOpen";
import { useNotePlace } from "../../lib/notePlace";

/** The (i) of a Phase 1 part: a real button that opens a small note on a click, a tap, hover or Enter, and closes on Escape or a tap outside. */
export function P1Info({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLSpanElement>(null), btn = useRef<HTMLButtonElement>(null), note = useRef<HTMLSpanElement>(null);
  useNotePlace(open, note, btn);      // task #659 (09-ph1): it opens on screen
  useEffect(() => {
    if (!open) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("keydown", key); };
  }, [open]);
  useOutside(open, [box], () => setOpen(false));      // task #659 (B8): the screener's one outside-press rule
  // task #659 (09-ph1): hover opened it and the click then toggled it shut, so a click, or a tap (which also sends a mouse enter), closed it at once;
  // now the screener's one rule (lib/hoverOpen): hover opens, a click or tap pins it open, a second click closes it
  const hover = useHoverOpen(open, () => setOpen(true), () => setOpen(false));
  return (
    <span className="p1-ib" ref={box}>
      <InfoButton ref={btn} className="p1-i" label={`About ${label}`} aria-expanded={open} {...hover.trigger} onClick={(e) => { e.stopPropagation(); hover.click(() => setOpen((v) => !v)); }} />
      {open && <span ref={note} className="p1-ip" role="note" {...hover.note}>{children}</span>}
    </span>);
}
