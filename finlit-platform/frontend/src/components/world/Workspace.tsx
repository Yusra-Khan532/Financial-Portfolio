// Global Desk Part 21 (task #650, docs/WORLD.md D125-D132): the terminal layout of /world. On a computer the desk becomes one workspace: the
// markets strip across the top, then the feed, the reading pane and a rail (calendar, sector heat, coverage and tone, the brief) side by side, with
// the feed and the rail resizable (drag the bars or use the arrow keys; sizes kept in this browser), a density switch (comfortable or compact), the
// language (English or Hindi for FinLit's own words), the theme, and a "?" list of the keys. On a phone (768 px and narrower) the same parts are a
// World hub with bottom tabs: Desk, Markets, Calendar, Drivers, Brief; the tabs sit above the site's own bottom bar and never over the page's end.
// Panels that are not on screen are not loaded: their code is one lazy chunk (WorkspacePanels.tsx) and each rail panel mounts when it scrolls
// into view. Every panel asks its own route, so each keeps its own gate and plan check. Styles: styles/world-workspace.css (wsx-). Describes; never advises.
import { Suspense, lazy, useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useUIMaybe } from "../../lib/ui";
import { useWorldT, type Lang } from "../../lib/worldI18n";
import type { GoPanel } from "../../lib/worldDesk";
import "../../styles/world-workspace.css";

export const Panels = lazy(() => import("./WorkspacePanels"));

// ------------------------------------------------------------------------------------------------ what the reader chose, kept in this browser
export const DENSITY_KEY = "finlit-world-density";
export const LAYOUT_KEY = "finlit-world-layout";
export type Density = "comfortable" | "compact";
export interface Sizes { feed: number; rail: number }
export const SIZES: Sizes = { feed: 560, rail: 300 };
export const LIMITS = { feed: [360, 900], rail: [240, 460] } as const;

const clamp = (v: number, [lo, hi]: readonly [number, number]) => Math.round(Math.min(hi, Math.max(lo, v)));

/** Read a stored value; a private window, blocked storage or a broken value gives the default. */
export function readStored<T>(key: string, parse: (raw: string) => T | null, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (raw == null) return fallback;
    return parse(raw) ?? fallback;
  } catch { return fallback; }
}
export function writeStored(key: string, value: string | null): void {
  try { if (value == null) localStorage.removeItem(key); else localStorage.setItem(key, value); } catch { /* the choice lasts for this page only */ }
}
export const parseDensity = (raw: string): Density | null => (raw === "compact" || raw === "comfortable" ? raw : null);
export function parseSizes(raw: string): Sizes | null {
  try {
    const v = JSON.parse(raw) as Partial<Sizes>;
    if (typeof v?.feed !== "number" || typeof v?.rail !== "number" || !Number.isFinite(v.feed) || !Number.isFinite(v.rail)) return null;
    return { feed: clamp(v.feed, LIMITS.feed), rail: clamp(v.rail, LIMITS.rail) };
  } catch { return null; }
}

export function useDensity(): [Density, (d: Density) => void] {
  const [d, setD] = useState<Density>(() => readStored(DENSITY_KEY, parseDensity, "comfortable"));
  return [d, (v: Density) => { setD(v); writeStored(DENSITY_KEY, v); }];
}

export function useSizes(): [Sizes, (k: keyof Sizes, v: number) => void, () => void] {
  const [s, setS] = useState<Sizes>(() => readStored(LAYOUT_KEY, parseSizes, SIZES));
  const set = useCallback((k: keyof Sizes, v: number) => setS((cur) => {
    const next = { ...cur, [k]: clamp(v, LIMITS[k]) };
    writeStored(LAYOUT_KEY, JSON.stringify(next));
    return next;
  }), []);
  const reset = useCallback(() => { setS(SIZES); writeStored(LAYOUT_KEY, null); }, []);
  return [s, set, reset];
}

// ------------------------------------------------------------------------------------------------ the bars between panels
/** A vertical bar that resizes the panel on its `side`: drag it, or focus it and use the arrow keys (Shift for bigger steps); Home resets. */
export function Splitter({ label, value, limits, side, onChange, onReset }: {
  label: string; value: number; limits: readonly [number, number]; side: "before" | "after"; onChange: (v: number) => void; onReset: () => void;
}) {
  const t = useWorldT();
  const start = useRef<{ x: number; v: number } | null>(null);
  const sign = side === "before" ? 1 : -1;      // the feed is before its bar (dragging right widens it); the rail is after its bar
  return (
    <div role="separator" aria-orientation="vertical" aria-label={label} aria-valuenow={value} aria-valuemin={limits[0]} aria-valuemax={limits[1]}
      title={t.t("desk.resize")} tabIndex={0} className={`wsx-split wsx-split-${side === "before" ? "feed" : "rail"}`}
      onPointerDown={(e) => { start.current = { x: e.clientX, v: value }; e.currentTarget.setPointerCapture?.(e.pointerId); }}
      onPointerMove={(e) => { if (start.current) onChange(start.current.v + sign * (e.clientX - start.current.x)); }}
      onPointerUp={() => { start.current = null; }} onPointerCancel={() => { start.current = null; }}
      onDoubleClick={onReset}
      onKeyDown={(e) => {
        const step = e.shiftKey ? 64 : 16;
        if (e.key === "ArrowLeft") { e.preventDefault(); onChange(value - sign * step); }
        else if (e.key === "ArrowRight") { e.preventDefault(); onChange(value + sign * step); }
        else if (e.key === "Home") { e.preventDefault(); onReset(); }
      }}>
      <span aria-hidden="true" />
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ a panel that loads when it comes into view
/** Mounts its children once its box is within 200 px of the screen (or at once where the browser cannot tell). */
export function WhenVisible({ id, title, children, className = "" }: { id: string; title: string; children: ReactNode; className?: string }) {
  const ref = useRef<HTMLElement>(null);
  const [seen, setSeen] = useState(() => typeof IntersectionObserver === "undefined");
  useEffect(() => {
    if (seen || !ref.current) return;
    const io = new IntersectionObserver((es) => { if (es.some((x) => x.isIntersecting)) { setSeen(true); io.disconnect(); } }, { rootMargin: "200px" });
    io.observe(ref.current);
    return () => io.disconnect();
  }, [seen]);
  const t = useWorldT();
  return (
    <section ref={ref} id={id} tabIndex={-1} className={`card wsx-panel ${className}`.trim()} aria-labelledby={`${id}-h`}>
      <h2 id={`${id}-h`} className="wsx-panel-h">{title}</h2>
      {seen ? <Suspense fallback={<div className="skeleton wsx-skel" aria-label={t.t("panel.loading")} />}>{children}</Suspense>
        : <div className="skeleton wsx-skel" aria-hidden="true" />}
    </section>
  );
}

// ------------------------------------------------------------------------------------------------ the toolbar
export function WorkspaceBar({ density, setDensity, lang, setLang, onKeys, onReset, hub }: {
  density: Density; setDensity: (d: Density) => void; lang: Lang; setLang: (l: Lang) => void; onKeys: () => void; onReset: () => void; hub: boolean;
}) {
  const t = useWorldT();
  const ui = useUIMaybe();      // the site's own theme switch (the header's sun and moon); absent only in a test without the provider
  return (
    <div className="wsx-bar" role="toolbar" aria-label={t.t("desk.toolbar")}>
      <div className="wsx-seg" role="group" aria-label={t.t("desk.density")}>
        <span className="wsx-seg-l">{t.t("desk.density")}</span>
        {(["comfortable", "compact"] as const).map((d) => (
          <button key={d} type="button" aria-pressed={density === d} onClick={() => setDensity(d)}>{t.t(`desk.${d}`)}</button>))}
      </div>
      <div className="wsx-seg" role="group" aria-label={t.t("desk.langGroup")}>
        <span className="wsx-seg-l">{t.t("desk.language")}</span>
        <button type="button" aria-pressed={lang === "en"} lang="en" onClick={() => setLang("en")}>English</button>
        <button type="button" aria-pressed={lang === "hi"} lang="hi" onClick={() => setLang("hi")}>हिन्दी</button>
      </div>
      {ui && <div className="wsx-seg" role="group" aria-label={t.t("desk.theme")}>
        <span className="wsx-seg-l">{t.t("desk.theme")}</span>
        <button type="button" aria-pressed={ui.theme === "light"} onClick={() => { if (ui.theme !== "light") ui.toggleTheme(); }}>{t.t("desk.light")}</button>
        <button type="button" aria-pressed={ui.theme === "dark"} onClick={() => { if (ui.theme !== "dark") ui.toggleTheme(); }}>{t.t("desk.dark")}</button>
      </div>}
      {!hub && <>
        <button type="button" className="wsx-btn" onClick={onReset}>{t.t("desk.reset")}</button>
        <button type="button" className="wsx-btn" onClick={onKeys} aria-keyshortcuts="Shift+?" aria-haspopup="dialog">
          {t.t("desk.keys")} <kbd aria-hidden="true">?</kbd></button>
      </>}
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the keys list
export function KeysDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const t = useWorldT();
  const box = useRef<HTMLDivElement>(null);
  const back = useRef<Element | null>(null);
  useEffect(() => {
    if (!open) return;
    back.current = document.activeElement;
    box.current?.querySelector<HTMLElement>("button")?.focus();
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopImmediatePropagation(); onClose(); }
      if (e.key === "Tab") { e.preventDefault(); box.current?.querySelector<HTMLElement>("button")?.focus(); }   // one control: the focus stays on it
    };
    addEventListener("keydown", k, true);
    return () => { removeEventListener("keydown", k, true); (back.current as HTMLElement | null)?.focus?.(); };
  }, [open, onClose]);
  if (!open) return null;
  const K = ({ k }: { k: string }) => <kbd>{k}</kbd>;
  const rows: [ReactNode, string][] = [
    [<><K k="j" /> / <K k="k" /></>, t.t("keys.move")],
    [<><K k="o" /> {t.t("keys.or")} <K k="Enter" /></>, t.t("keys.open")],
    [<K k="/" />, t.t("keys.search")],
    [<><K k="g" /> {t.t("keys.then")} <K k="m" /></>, t.t("keys.markets")],
    [<><K k="g" /> {t.t("keys.then")} <K k="c" /></>, t.t("keys.calendar")],
    [<><K k="g" /> {t.t("keys.then")} <K k="d" /></>, t.t("keys.desk")],
    [<><K k="g" /> {t.t("keys.then")} <K k="b" /></>, t.t("keys.brief")],
    [<><K k="Alt" />+<K k="Shift" />+<K k="F" /></>, t.t("keys.filters")],
    [<K k="?" />, t.t("keys.help")],
    [<K k="Esc" />, t.t("keys.close")],
  ];
  return (
    <div className="wsx-scrim" onClick={onClose}>
      <div ref={box} className="wsx-dlg" role="dialog" aria-modal="true" aria-labelledby="wsx-keys-h" onClick={(e) => e.stopPropagation()}>
        <div className="wsx-dlg-top">
          <h2 id="wsx-keys-h">{t.t("keys.title")}</h2>
          <button type="button" className="wsx-btn" onClick={onClose}>{t.t("desk.close")}</button>
        </div>
        <table className="wsx-keys">
          <tbody>{rows.map(([k, what]) => <tr key={what}><th scope="row">{k}</th><td>{what}</td></tr>)}</tbody>
        </table>
        <p className="wsx-dlg-note">{t.t("keys.typing")}</p>
      </div>
    </div>
  );
}

// ------------------------------------------------------------------------------------------------ the phone hub's bottom tabs
export const HUB_TABS: { id: GoPanel | "drivers"; key: string }[] = [
  { id: "desk", key: "panel.desk" }, { id: "markets", key: "panel.markets" }, { id: "calendar", key: "panel.calendar" },
  { id: "drivers", key: "panel.drivers" }, { id: "brief", key: "panel.brief" },
];
export type HubTab = (typeof HUB_TABS)[number]["id"];
export const hubTab = (v: string | null): HubTab => (HUB_TABS.find((x) => x.id === v)?.id ?? "desk");

const ICON: Record<HubTab, string> = {
  desk: "M4 5h16M4 10h16M4 15h10M4 20h7",
  markets: "M4 19l5-6 4 3 7-9M15 7h5v5",
  calendar: "M5 6h14v14H5zM5 10h14M9 3v5M15 3v5",
  drivers: "M12 3v18M5 8h14M7 14h10",
  brief: "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
};

export function HubTabs({ tab, onTab }: { tab: HubTab; onTab: (t: HubTab) => void }) {
  const t = useWorldT();
  return (
    <nav className="wsx-tabs" aria-label={t.t("panel.sections")}>
      <div role="tablist" aria-label={t.t("panel.sections")}>
        {HUB_TABS.map((x) => (
          <button key={x.id} type="button" role="tab" id={`wsx-tab-${x.id}`} aria-selected={tab === x.id} aria-controls="wsx-hub-panel" onClick={() => onTab(x.id)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={ICON[x.id]} /></svg>
            <span>{t.t(x.key)}</span>
          </button>))}
      </div>
    </nav>
  );
}
