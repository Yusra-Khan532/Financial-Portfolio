// Task #753 (developer packs of 17 Dec 2026): Sector Pulse (/sectors) and Sector Rotation (/sectors/rotation) as the approved preview draws them. The two pages
// share one frame, one stylesheet and one data model, so one component serves both: it asks GET /api/sectors/pages once (the whole model, every section of
// both pages), puts the member's own shares in (holdings.ts) and runs the preview's own page code (engine.js, ported by scripts/port-sector-pack-js.mjs)
// inside the site's frame. Styles: sector-pages.css (the pack's style.css, scoped; scripts/port-sector-pack-css.mjs) and sector-pages-site.css (the site's
// frame: header height, the windows' layer). Gold and Platinum only (SectorGoldOnly). Describes past prices; never advice.
import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { apiGet, type ApiError } from "../lib/api";
import { prefs } from "../lib/prefs";
import { useDocTitle } from "../lib/title";
import { OpenSectors } from "../components/sectors/OpenSectors";
import { SectorGoldOnly } from "../components/sectors/SectorGoldOnly";
import { createSectorPages, type AlertChoice, type AlertTarget, type Engine, type Host, type PageKey, type SectorPagesData } from "./engine";
import { useSectorHoldings, withHoldings } from "./holdings";
import "./sector-pages.css";
import "./sector-pages-site.css";

const TITLE: Record<PageKey, string> = { pulse: "Sector Pulse", rot: "Sector Rotation" };
const DESC: Record<PageKey, string> = {
  pulse: "Which sectors are below trend, bouncing back or rising together, as of the latest close.",
  rot: "Which sectors lead the market, which lag, and which are changing places over the months.",
};
const PATH: Record<PageKey, string> = { pulse: "/sectors", rot: "/sectors/rotation" };
/** The preview's loading state (U-14): a skeleton for the header and the first section. */
const SKELETON = '<div class="card phead skel"><div class="sk w40"></div><div class="sk w70"></div><div class="sk w90"></div></div><div class="card sec skel"><div class="sk w30"></div><div class="sk w90"></div><div class="sk w80"></div><div class="sk w60"></div></div>';
const LAYER = '<div id="fhead" class="fhead" aria-hidden="true" hidden></div><div id="ttkPop" class="ttk-pop" role="dialog" hidden></div><div id="tipbox" class="tipbox" role="tooltip" hidden></div><div id="toast" class="toast" role="status" aria-live="polite"></div><div id="modal" class="modal" hidden><div id="modalCard" class="mcard" role="dialog" aria-modal="true"></div></div><div id="drawer" class="drawer" hidden><div id="drawerCard" class="dcard" role="dialog" aria-modal="true" aria-label="Sector page"></div></div>';

/** What a page switch hands to the other page (open rows, the chosen sector), kept for one mount. */
let handoff: Record<string, unknown> | null = null;

// ---------- alerts: the preview's alert windows saved as the member's sector alerts (finlit/sector_alerts.py) ----------
const entry = (kind: string, slug: string) => `${kind}:sectors:${slug}`;
/** Each window's check boxes and the alert each one is. */
const WINDOWS: Record<string, Record<string, (slug: string) => string>> = {
  sector: { st: (s) => entry("state", s), bx: (s) => entry("box", s), fl: (s) => entry("flag", s) },
  sectors: { st: () => entry("state", "mine"), bb: () => entry("bounce", "any"), wk: () => entry("week", "all") },
  boxes: { bx: () => entry("box", "mine"), top: () => entry("top3", "any"), wk: () => entry("week", "all") },
};

function choicesOf(list: string[], win: string, slug: string): AlertChoice | null {
  const m = WINDOWS[win]; const o: AlertChoice = {}; let any = false;
  for (const k of Object.keys(m)) { o[k] = list.includes(m[k](slug)); any ||= o[k]; }
  return any ? o : null;
}

export function saveAlerts(target: AlertTarget, choice: AlertChoice): Promise<void> {
  const win = target.kind, slug = target.kind === "sector" ? target.slug : "", m = WINDOWS[win];
  const mineKeys = new Set(Object.values(m).map((f) => f(slug)));
  const list = (prefs.get().sectorAlerts ?? []).filter((x) => !mineKeys.has(x));
  for (const k of Object.keys(m)) if (choice[k]) list.push(m[k](slug));
  prefs.set({ sectorAlerts: list });
  return Promise.resolve();
}

function bellAlert(kind: "sector" | "industry", slug: string, on: boolean): Promise<void> {
  const e = `state:${kind === "sector" ? "sectors" : "industries"}:${slug}`;
  const list = (prefs.get().sectorAlerts ?? []).filter((x) => x !== e);
  if (on) list.push(e);
  prefs.set({ sectorAlerts: list });
  return Promise.resolve();
}

export function SectorPagesRoute({ page }: { page: PageKey }) {
  return <SectorGoldOnly title={TITLE[page]} description={DESC[page]} open={page === "pulse" ? <OpenSectors /> : undefined}><SectorPagesBody page={page} /></SectorGoldOnly>;
}

function SectorPagesBody({ page }: { page: PageKey }) {
  useDocTitle(TITLE[page], DESC[page]);
  const nav = useNavigate();
  const root = useRef<HTMLDivElement>(null);
  const q = useQuery<SectorPagesData, ApiError>({ queryKey: ["sector-pages"], queryFn: () => apiGet<SectorPagesData>("/api/sectors/pages"), staleTime: 10 * 60_000, retry: 1 });
  const h = useSectorHoldings(q.isSuccess);
  // drawn once per release and set of shares: a later quote refresh never redraws the page under the member (open rows and scroll stay)
  const data = useMemo(() => (q.data && h.ready ? withHoldings(q.data, h) : null), [q.dataUpdatedAt, h.ready, h.key]);   // eslint-disable-line react-hooks/exhaustive-deps

  // the site header's height: the section bar sticks right under it (01 §0.2, F-08: no gap)
  useLayoutEffect(() => {
    const el = root.current; if (!el) return;
    const set = () => { const hd = document.querySelector<HTMLElement>("header.top"); const b = hd ? Math.max(0, Math.round(hd.getBoundingClientRect().height)) : 0; document.documentElement.style.setProperty("--sp-hb", b + "px"); };
    set(); addEventListener("resize", set);
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(set) : null; const hd = document.querySelector("header.top"); if (ro && hd) ro.observe(hd);
    return () => { removeEventListener("resize", set); ro?.disconnect(); document.documentElement.style.removeProperty("--sp-hb"); };
  }, []);

  useLayoutEffect(() => {
    const el = root.current; if (!el) return;
    if (!data) {
      el.innerHTML = q.isError
        ? `<div class="card phead"><div class="pht"><h1 class="ui-title">${TITLE[page]}</h1><p class="psub">The readings could not be loaded just now. Please try again in a minute.</p></div></div>`
        : SKELETON;
      return;
    }
    const layer = document.createElement("div");
    layer.className = "sector-pages sector-pages-layer";
    layer.id = "sp-layer";
    layer.innerHTML = LAYER;
    document.body.appendChild(layer);
    const host: Host = {
      page, data, handoff,
      go: (p, query, hand) => { handoff = hand; nav(`${PATH[p]}${query ? "?" + query : ""}`); },
      openCompany: (sym) => { window.open(`/stocks/${encodeURIComponent(sym)}`, "_blank", "noopener"); },
      nav: (path) => nav(path),
      openGroup: (kind, slug) => nav(kind === "sector" ? `/sectors/${slug}?show=sectors` : `/sectors/${slug}`),
      alerts: {
        initial: (secs, inds) => {
          const list = prefs.get().sectorAlerts ?? [], out: Record<string, unknown> = {};
          for (const s of secs) {
            const c = choicesOf(list, "sector", s.slug); if (c) out[`a:sector:${s.i}`] = c;
            if (list.includes(`state:sectors:${s.slug}`)) out[`ssector${s.i}`] = true;
          }
          for (const x of inds) if (list.includes(`state:industries:${x.slug}`)) out[`sindustry${x.i}`] = true;
          const a = choicesOf(list, "sectors", ""), b = choicesOf(list, "boxes", "");
          if (a) out["a:sectors"] = a; if (b) out["a:boxes"] = b;
          return out;
        },
        save: saveAlerts,
        bell: bellAlert,
      },
    };
    handoff = null;
    el.innerHTML = "";
    let eng: Engine | null = null;
    try { eng = createSectorPages(host); } catch (e) {
      console.error(e);
      el.innerHTML = `<div class="card phead"><div class="pht"><h1 class="ui-title">${TITLE[page]}</h1><p class="psub">This page could not be drawn just now. Please reload it.</p></div></div>`;
    }
    return () => { eng?.destroy(); layer.remove(); };
  }, [data, page, nav, q.isError]);

  // fonts loaded later change widths: the pinned header and the fitted lists are measured again
  useEffect(() => { document.fonts?.ready?.then(() => { /* engine.relayout runs on resize; a resize event covers it */ dispatchEvent(new Event("resize")); }); }, []);

  return <div className="sector-pages" id="content" ref={root} tabIndex={-1} />;
}
