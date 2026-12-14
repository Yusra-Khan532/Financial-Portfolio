// Task #714 (the pack's components/primitives.jsx): the tooltip, the call-type badge and the initials tile. Icons are the site's one set (lib/icons).
import { useEffect, useState, type ReactNode } from "react";
import { CALL_TYPES, type CallType } from "./content";

/** Hover / focus tooltip: 240 wide, 11.5px. `up` opens above, `right` aligns to the right edge. */
export function Tip({ text, up, right, children, focusable }: { text: ReactNode; up?: boolean; right?: boolean; children: ReactNode; focusable?: boolean }) {
  const cls = ["cdw-tip__box", up && "cdw-tip__box--up", right && "cdw-tip__box--right"].filter(Boolean).join(" ");
  return (
    <span className="cdw-tip" tabIndex={focusable ? 0 : undefined}>
      {children}
      <span className={cls} role="tooltip">{text}</span>
    </span>
  );
}

export function TypeBadge({ type }: { type: CallType }) {
  const t = CALL_TYPES[type];
  return <span className={`cdw-badge cdw-badge--${t.key}`}><i aria-hidden="true" />{t.label}</span>;
}

export function Tile({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <span className={`cdw-tile ${className}`.trim()} aria-hidden="true">{children}</span>;
}

/** True while the window is at most `px` wide (the phone layout); follows the window as it is resized. */
export function useNarrow(px = 640) {
  const q = `(max-width: ${px}px)`;
  const [n, setN] = useState(() => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(q).matches);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(q);
    const on = () => setN(m.matches);
    on();
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, [q]);
  return n;
}
