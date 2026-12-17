// Task #715: the figures of figures.ts worked out once per board / price update and shared by the page top, Themes, What changed and Sectors.
import { createContext, useContext, useEffect, useMemo, type ReactNode } from "react";
import { useNavigate } from "react-router";
import { useDsc } from "../../../discovery/ctx";
import { broadSet, eventFigures, industryFigures, macroFigures, sectorFigures, sectorThemeMap, stripFigures, themeFigures, type EventFig, type IndustryFig, type MacroFig,
  themeCase, type SectorFig, type ThemeFig } from "./figures";
import { getUi, setUi } from "./store";
import type { TipCtx } from "./tips";

export type Figs = {
  themes: ThemeFig[]; byName: Map<string, ThemeFig>; strip: ReturnType<typeof stripFigures>; macros: MacroFig[]; sectors: SectorFig[]; industries: IndustryFig[];
  events: EventFig[]; map: ReturnType<typeof sectorThemeMap>; labelOf: (t: string) => string; tipCtx: TipCtx; reading: boolean; gold: boolean;
};
const C = createContext<Figs | null>(null);
export function FigProvider({ children }: { children: ReactNode }) {
  const c = useDsc(), b = c.d.board, rows = c.d.rows, gold = c.prismOpen;
  // 04 §2: going from Gold to Free clears the Gold-only choices (the uptrend sorts), so nothing stays chosen that the plan does not show
  useEffect(() => {
    if (gold) return;
    const u = getUi(), p: Parameters<typeof setUi>[0] = {};
    if (u.tsort === "up") p.tsort = "n";
    if (u.ssort === "up") p.ssort = "grp";
    if (u.isort === "up") p.isort = "n";
    if (Object.keys(p).length) setUi(p);
  }, [gold]);
  const v = useMemo<Figs | null>(() => {
    if (!b) return null;
    const themes = themeFigures(b, rows), broad = broadSet(themes), byName = new Map(themes.map((t) => [t.name, t]));
    const macros = macroFigures(rows, broad), industries = industryFigures(rows, broad), reading = industries.some((x) => x.reading);
    const labelOf = (t: string) => byName.get(t)?.label ?? themeCase(b.themes.find((x) => x.name === t)?.label ?? t);   // task #660 (11-3): sentence case
    const strip = stripFigures(b, themes);
    return { themes, byName, strip, macros, sectors: sectorFigures(rows, broad), industries, events: eventFigures(b, rows), map: sectorThemeMap(rows, themes, macros), labelOf,
      reading, gold, tipCtx: { specific: strip.specific, broad: strip.broad, industries: industries.length, reading } };
  }, [b, rows, gold]);
  return v ? <C.Provider value={v}>{children}</C.Provider> : <>{children}</>;
}
export const useFigsMaybe = () => useContext(C);
export const useFigs = () => { const v = useContext(C); if (!v) throw new Error("Discover figures missing"); return v; };

/** Opens a theme's panel on the Themes view (from the strip, the jump search, a chip): Cards, the panel open, scrolled to it. */
export function useOpenTheme() {
  const nav = useNavigate();
  return (name: string) => {
    setUi({ topen: name, tview: "cards", tq: "", tmove: "" });
    if (!/^\/discover\/?$/.test(location.pathname)) nav("/discover");
    setTimeout(() => document.querySelector(`[data-d7-panel="theme"]`)?.scrollIntoView?.({ block: "nearest", behavior: "smooth" }), 120);
  };
}
