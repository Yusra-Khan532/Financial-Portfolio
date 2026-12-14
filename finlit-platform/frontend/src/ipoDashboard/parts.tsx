// Task #716: the pack's small shared pieces (src/components/ui.jsx and lib/useToast.js): tooltip, tile, meter, icons, the toast.
import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode, type SVGProps } from "react";
import { ONE_X } from "./model";

/** Hover / focus tooltip (240px, 11.5px). `short`: a one-line label that sizes to its text. */
export function Tip({ text, right, up, short, focusable, className = "", children }: { text: ReactNode; right?: boolean; up?: boolean; short?: boolean; focusable?: boolean; className?: string; children: ReactNode }) {
  return (
    <span className={`ipd-tip ${className}`} tabIndex={focusable ? 0 : undefined}>
      {children}
      <span className={["ipd-tb", right && "ipd-tb--rt", up && "ipd-tb--up", short && "ipd-tb--one"].filter(Boolean).join(" ")} role="tooltip">{text}</span>
    </span>
  );
}

export const Tile = ({ size = 36, children }: { size?: 30 | 36 | 44; children: ReactNode }) => <span className={`ipd-tile ipd-tile--${size}`} aria-hidden="true">{children}</span>;

/** Subscription meter with a tick at 1x. */
export const Meter = ({ width, color, className = "" }: { width: number; color?: string; className?: string }) => (
  <span className={`ipd-meter ${className}`}>
    <span className="ipd-meter__fill" style={{ width: `${width}%`, ...(color ? { background: color } : null) } as CSSProperties} />
    <span className="ipd-meter__onex" style={{ left: `${ONE_X}%` }} />
  </span>
);

export const Icon = ({ d, size = 15, ...p }: { d: string; size?: number } & SVGProps<SVGSVGElement>) => (
  <svg width={size} height={size} fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" viewBox="0 0 24 24" aria-hidden="true" {...p}><path d={d} /></svg>
);
export const I = {
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-3.5-3.5",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  cal: "M3 5h18v16H3zM3 10h18M8 3v4M16 3v4",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 8h.01M11 12h1v5h1",
  star: "M12 3l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.4 6.8 19.1l1-5.8L3.5 9.2l5.9-.9z",
  close: "M18 6 6 18M6 6l12 12", left: "m15 18-6-6 6-6", right: "m9 18 6-6-6-6",
};

/** A short status message shown for 2.4 s. */
export function useToast(): [string, (m: string) => void] {
  const [msg, setMsg] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const say = useCallback((m: string) => {
    clearTimeout(timer.current);
    setMsg(m);
    timer.current = setTimeout(() => setMsg(""), 2400);
  }, []);
  useEffect(() => () => clearTimeout(timer.current), []);
  return [msg, say];
}

/** True below `px` wide (the phone placeholder and the like). */
export function useNarrow(px: number) {
  const q = `(max-width: ${px}px)`;
  const get = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(q).matches;
  const [on, setOn] = useState(get);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const m = window.matchMedia(q), f = () => setOn(m.matches);
    m.addEventListener?.("change", f);
    return () => m.removeEventListener?.("change", f);
  }, [q]);
  return on;
}
