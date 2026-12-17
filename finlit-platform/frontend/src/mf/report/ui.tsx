// Task #546: the small parts of the mutual fund report (the pack's dd / seg / fig / lead / bar helpers as components) and the one hover tip.
// Every element with a data-tip shows the tip on hover, on tap and on keyboard focus (the pack's interaction rule). Line 1 is the title; a line with
// a tab is "label<TAB>value".
import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { useUI } from "../../lib/ui";
import { fundBadgeParts } from "../../components/ScoreBadge";   // task #660 L (SW-15): the ring shows the score as the badge does, a whole number
import { Info } from "../../components/Info";   // task #660 part S: a figure's name may carry the shared i
import type { Glossary } from "../../lib/api";

export const tip = (title: string, ...lines: (string | null | undefined | false)[]) => ({ "data-tip": [title, ...lines.filter(Boolean)].join("\n") });

/** The one shared tip of the report: listens on the report's root, placed beside the pointer and kept inside the window. */
export function GTip({ root }: { root: React.RefObject<HTMLElement | null> }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = root.current, g = ref.current;
    if (!el || !g) return;
    let cur: Element | null = null;
    const place = (x: number, y: number) => {
      const w = g.offsetWidth, h = g.offsetHeight;
      g.style.left = Math.max(8, Math.min(innerWidth - w - 8, x + 14)) + "px";
      g.style.top = Math.max(8, y + 18 + h > innerHeight - 8 ? y - h - 14 : y + 18) + "px";
    };
    const show = (t: Element, x: number, y: number) => {
      cur = t;
      const [title, ...ls] = (t.getAttribute("data-tip") || "").split("\n");
      g.replaceChildren();
      const b = document.createElement("b"); b.className = "msr-gt"; b.textContent = title; g.appendChild(b);
      for (const l of ls) {
        const [k, v] = l.split("\t");
        const row = document.createElement("div");
        if (v == null) { row.className = "msr-gl"; row.textContent = k; }
        else { row.className = "msr-tl"; const s = document.createElement("span"); s.textContent = k; const vb = document.createElement("b"); vb.textContent = v; row.append(s, vb); }
        g.appendChild(row);
      }
      g.classList.add("on"); place(x, y);
    };
    const hide = () => { cur = null; g.classList.remove("on"); };
    // task #660 part S: the shared i (button.info) opens its own explanation; the report's tip stays shut over it, so two never open at once
    const at = (e: Event) => { const el = e.target as Element; return el.closest?.(".info") ? null : el.closest?.("[data-tip]") ?? null; };
    const over = (e: PointerEvent) => { const t = at(e); if (!t) { if (cur) hide(); return; } if (t !== cur) show(t, e.clientX, e.clientY); };
    const move = (e: PointerEvent) => { if (cur) place(e.clientX, e.clientY); };
    const down = (e: PointerEvent) => { const t = at(e); if (t) show(t, e.clientX, e.clientY); else hide(); };
    const fin = (e: FocusEvent) => { const t = at(e); if (t) { const r = t.getBoundingClientRect(); show(t, r.left + 12, r.top); } };
    el.addEventListener("pointerover", over); el.addEventListener("pointermove", move); el.addEventListener("pointerdown", down);
    el.addEventListener("focusin", fin); el.addEventListener("focusout", hide); el.addEventListener("pointerleave", hide);
    addEventListener("scroll", hide, { passive: true });
    return () => {
      el.removeEventListener("pointerover", over); el.removeEventListener("pointermove", move); el.removeEventListener("pointerdown", down);
      el.removeEventListener("focusin", fin); el.removeEventListener("focusout", hide); el.removeEventListener("pointerleave", hide); removeEventListener("scroll", hide);
    };
  }, [root]);
  return <div ref={ref} className="msr-gtip" role="tooltip" aria-hidden="true" />;
}

/** The width of a box, followed as it changes (charts are drawn at their real width and again on resize). */
export function useWidth<T extends HTMLElement>(fallback = 640): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [w, setW] = useState(0);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => setW(Math.round(el.clientWidth) || fallback);
    read();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, [fallback]);
  return [ref, w];
}

/** A drop-down (native details): a closed one still shows its summary text at the right. */
export function Dd({ title, sum, children, open = false, kind = "", id }: { title: ReactNode; sum?: ReactNode; children: ReactNode; open?: boolean; kind?: string; id?: string }) {
  const [on, setOn] = useState(open);
  return (
    <details className={"msr-dd " + kind} open={on} id={id} onToggle={(e) => setOn((e.currentTarget as HTMLDetailsElement).open)}>
      <summary><span className="msr-dt">{title}</span>{sum ? <span className="msr-ds">{sum}</span> : null}<span className="msr-chev" aria-hidden="true" /></summary>
      {on && <div className="msr-ddb">{children}</div>}
    </details>
  );
}

export function Seg<T extends string>({ value, options, onChange, label, disabled }: { value: T; options: [T, string][]; onChange: (v: T) => void; label: string; disabled?: (v: T) => boolean }) {
  return (
    <span className="msr-seg" role="group" aria-label={label}>
      {options.map(([v, t]) => <button type="button" key={v} aria-pressed={value === v} disabled={disabled?.(v)} onClick={() => onChange(v)}>{t}</button>)}
    </span>
  );
}

export const Lead = ({ t, sub }: { t: ReactNode; sub?: ReactNode }) => <p className="msr-lead">{t}{sub ? <span>{sub}</span> : null}</p>;

/** One figure of a ruled strip; a missing figure shows a dash and, under it, why. */
export const Fig = ({ label, value, sub, cls = "", why, g }: { label: string; value: ReactNode; sub?: ReactNode; cls?: string; why?: string | null; g?: Glossary }) => (
  <div className="msr-fig"><span className="msr-fl">{label}{g && <Info g={g} />}</span>
    {value == null || value === "—" ? <b className="na" aria-label={`No figure. ${why || ""}`}>—</b> : <b className={cls}>{value}</b>}
    <span className="msr-fs">{value == null || value === "—" ? why || sub : sub}</span></div>
);

/** A labelled horizontal bar (value as a share of `max`). */
export function HBar({ name, value, max, text, cls = "", me = false, tipLines }: { name: ReactNode; value: number; max: number; text: string; cls?: string; me?: boolean; tipLines?: ReturnType<typeof tip> }) {
  const w = max > 0 ? Math.max(0, Math.min(100, (Math.abs(value) / max) * 100)) : 0;
  return (
    <div className={"msr-hbar" + (me ? " me" : "")} {...(tipLines ?? tip(typeof name === "string" ? name : "", text))} tabIndex={0}>
      <span className="n">{me ? <b>{name}</b> : name}</span><span className="t"><i className={cls} style={{ width: `${w}%` }} /></span><span className="v">{text}</span>
    </div>
  );
}

export const LockIcon = () => (
  <svg width="10" height="12" viewBox="0 0 10 12" aria-hidden="true"><rect x="1" y="5" width="8" height="6" rx="1.5" fill="currentColor" /><path d="M3 5V3.5a2 2 0 0 1 4 0V5" fill="none" stroke="currentColor" strokeWidth="1.4" /></svg>
);
/** The Gold lock in place of a score the reader's plan does not include: never an estimate. Pressing it opens the plan card. */
export function GoldLock({ what = "The Mutual Fund Score" }: { what?: string }) {
  const { upgrade } = useUI();
  return <button type="button" className="msr-lock" onClick={() => upgrade("gold", `${what} is part of Gold.`)} aria-label={`${what}: part of the Gold plan`}><LockIcon />Gold</button>;
}

/** The score ring: the fund's score as an arc in its band colour, or an empty ring with a dash. */
export function Ring({ score, label, size, stroke = 11, color }: { score: number | null; label: string | null; size: number; stroke?: number; color: string }) {
  const r = size / 2 - stroke, c = 2 * Math.PI * r, frac = score == null ? 0 : Math.max(0, Math.min(1, score / 100));
  return (
    <svg className="msr-ring" width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={score == null ? "No score shown" : `Mutual Fund Score ${fundBadgeParts(score, label).n} out of 100, ${label}`}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--msr-line)" strokeWidth={stroke} />
      {score != null && <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke={color} strokeWidth={stroke} strokeLinecap="round" strokeDasharray={`${c * frac} ${c}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} />}
      {/* sizes are set in the stylesheet (msr-rv-l / msr-rv-s): the site's chart-label fitter (lib/svgText) replaces any inline font size */}
      <text className={size >= 120 ? "msr-rv-l" : "msr-rv-s"} x="50%" y={size / 2 + size * 0.07} textAnchor="middle">{score == null ? "—" : fundBadgeParts(score, label).n}</text>
      {size >= 120 && <text className="msr-rv-u" x="50%" y={size / 2 + size * 0.21} textAnchor="middle">{score == null ? "no score" : "out of 100"}</text>}
    </svg>
  );
}
/** The score label's colour (the pack's five bands) and the matching badge class. */
export const BAND_COLOR: Record<string, string> = { Poor: "var(--msr-b-poor)", Weak: "var(--msr-b-weak)", Average: "var(--msr-b-average)", Healthy: "var(--msr-b-healthy)", Strong: "var(--msr-b-strong)" };
export const labelOf = (v: number) => (v < 35 ? "Poor" : v < 50 ? "Weak" : v < 65 ? "Average" : v < 80 ? "Healthy" : "Strong");
export const labelCls = (l: string | null | undefined) => (l === "Poor" || l === "Weak" ? "msr-down" : l === "Average" ? "msr-amber" : l === "Healthy" ? "msr-mintc" : l === "Strong" ? "msr-up" : "msr-muted");
export const labelBadge = (l: string | null | undefined) => (l === "Poor" ? "neg" : l === "Weak" ? "weak" : l === "Average" ? "amber" : l ? "" : "grey");
