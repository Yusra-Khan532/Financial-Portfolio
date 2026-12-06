// The Global Desk's widget layer (Part 25, docs/WORLD.md; backend finlit/world/widgets.py, GET /api/world/widgets). TradingView's free web
// components show live FX, crypto, CFD world indices and the economic calendar at no server cost. This file holds what the one wrapper
// (components/world/LiveWidget.tsx) needs: the configuration from the register (symbols, attributes, referral id), the script loader (one request per
// script, an error or a timeout says why), the site theme, the phone rule (a phone loads a widget only on a tap) and the tap remembered for the visit.
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiGet, type ApiError } from "./api";

export type WidgetSlot = "strip" | "board" | "calendar";
export interface WidgetSymbol { symbol: string; label: string }
export interface LiveWidgetConfig {
  id: string; slot: WidgetSlot; element: string; name: string; what: string;
  attrs: Record<string, string | boolean>; symbols: WidgetSymbol[]; sections: { name: string; symbols: WidgetSymbol[] }[];
  /** keys of FinLit's own /api/global-markets rows shown in the fallback tile (empty = all) */
  fallback: string[];
  delay: string; attribution: string; limits: string;
  /** false when FinLit has paused the widget in the Console; `why` says so */
  on: boolean; why: string | null;
}
export interface LiveWidgets {
  widgets: Partial<Record<WidgetSlot, LiveWidgetConfig>>;
  referral: string | null; symbolUrl: string | null; scriptHost: string; locale: string; asOf: string;
}

/** The only host a widget script is ever loaded from (the site's CSP allows it, backend finlit/web.py), whatever the configuration says. */
export const SCRIPT_HOST = "https://widgets.tradingview-widget.com";
/** How long a widget has to load its script and start before the page shows FinLit's own figures instead. */
export const LOAD_TIMEOUT_MS = 12_000;
/** A phone (or any touch screen without hover): widgets load on a tap, so the page weighs the same as before until the reader asks. */
export const PHONE_QUERY = "(max-width: 760px), (hover: none) and (pointer: coarse)";
/** The reader's tap on "Show live prices", kept for this visit (this tab), so the other widgets on the page then load on their own. */
export const CONSENT_KEY = "finlit-live-widgets";

export const useLiveWidgets = () => useQuery<LiveWidgets, ApiError>({
  queryKey: ["world", "widgets"], queryFn: () => apiGet<LiveWidgets>("/api/world/widgets"), staleTime: 5 * 60_000, retry: 1,
});

const TAG = /^tv-[a-z][a-z-]*$/, LOCALE = /^[a-z]{2}(_[A-Z]{2})?$/;
/** The script address of a widget: always on SCRIPT_HOST, the locale only when it is a plain code (else English). Null for an element that is not a TradingView one. */
export function scriptUrl(element: string, locale: string | null | undefined): string | null {
  if (!TAG.test(element)) return null;
  return `${SCRIPT_HOST}/w/${locale && LOCALE.test(locale) ? locale : "en"}/${element}.js`;
}

/** Every attribute the widget element gets: the register's fixed ones, then theme, a transparent background (it sits on FinLit's own card),
 *  the symbols (a comma list) or the board's sections (JSON), and the symbol link with the partner referral id when one is set. */
export function widgetAttributes(w: LiveWidgetConfig, cfg: Pick<LiveWidgets, "symbolUrl">, theme: "light" | "dark"): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [k, v] of Object.entries(w.attrs || {})) { if (v === true) out[k] = ""; else if (v !== false) out[k] = String(v); }
  out.theme = theme;
  out.transparent = "";
  if (w.sections?.length) out["symbol-sectors"] = JSON.stringify(w.sections.map((s) => ({ sectionName: s.name, symbols: s.symbols.map((x) => x.symbol) })));
  else if (w.symbols?.length) out.symbols = w.symbols.map((x) => x.symbol).join(",");
  if (cfg.symbolUrl && /^https:\/\/www\.tradingview\.com\//.test(cfg.symbolUrl)) out["symbol-url"] = cfg.symbolUrl;
  return out;
}

export type LoadFailure = { kind: "blocked" | "timeout"; why: string };
const lateWhy = (ms: number) => { const s = Math.max(1, Math.round(ms / 1000)); return `the live widget did not start within ${s} second${s === 1 ? "" : "s"}`; };
const loads = new Map<string, Promise<void>>();
/** Load a widget's ES module once per page (a second widget of the same kind reuses the request). Rejects with a LoadFailure when the script
 *  cannot be loaded (blocked by an extension or a network filter, offline, the provider down) or has not loaded within `timeoutMs`. A failed or
 *  slow load is forgotten, so "Try again" asks afresh. */
export function loadWidgetScript(url: string, timeoutMs = LOAD_TIMEOUT_MS): Promise<void> {
  const had = loads.get(url);
  if (had) return had;
  const p = new Promise<void>((resolve, reject) => {
    const old = document.querySelector<HTMLScriptElement>(`script[data-lw-src="${url}"]`);
    old?.remove();
    const s = document.createElement("script");
    s.type = "module"; s.src = url; s.async = true; s.dataset.lwSrc = url;
    const t = window.setTimeout(() => { loads.delete(url); s.remove(); reject({ kind: "timeout", why: lateWhy(timeoutMs) } as LoadFailure); }, timeoutMs);
    s.addEventListener("load", () => { window.clearTimeout(t); resolve(); });
    s.addEventListener("error", () => { window.clearTimeout(t); loads.delete(url); s.remove(); reject({ kind: "blocked", why: "the live widget could not be loaded (a content blocker, a network filter or the provider may be stopping it)" } as LoadFailure); });
    document.head.appendChild(s);
  });
  loads.set(url, p);
  return p;
}
/** Tests only: forget every load. */
export const resetWidgetScripts = () => { loads.clear(); document.querySelectorAll("script[data-lw-src]").forEach((s) => s.remove()); };

/** Wait until the custom element is defined (its script registers it), or fail after `ms`. */
export function whenDefined(tag: string, ms: number): Promise<void> {
  if (typeof customElements === "undefined") return Promise.reject({ kind: "blocked", why: "this browser cannot show the live widget" } as LoadFailure);
  if (customElements.get(tag)) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const t = window.setTimeout(() => reject({ kind: "timeout", why: lateWhy(ms) } as LoadFailure), ms);
    customElements.whenDefined(tag).then(() => { window.clearTimeout(t); resolve(); });
  });
}

/** The site's theme as the page shows it now (html[data-theme], set by lib/ui and public/theme-init.js); follows every switch. */
export function useSiteTheme(): "light" | "dark" {
  const read = () => (typeof document !== "undefined" && document.documentElement.dataset.theme === "dark" ? "dark" : "light");
  const [t, setT] = useState<"light" | "dark">(read);
  useEffect(() => {
    if (typeof MutationObserver === "undefined") return;
    const mo = new MutationObserver(() => setT(read()));
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    setT(read());
    return () => mo.disconnect();
  }, []);
  return t;
}

/** True on a phone or a touch screen without hover (PHONE_QUERY); false where the browser cannot say. */
export function usePhone(): boolean {
  const mq = () => (typeof window !== "undefined" && typeof window.matchMedia === "function" ? window.matchMedia(PHONE_QUERY) : null);
  const [phone, setPhone] = useState(() => mq()?.matches ?? false);
  useEffect(() => {
    const m = mq(); if (!m) return;
    const on = () => setPhone(m.matches);
    on();
    m.addEventListener?.("change", on);
    return () => m.removeEventListener?.("change", on);
  }, []);
  return phone;
}

const listeners = new Set<() => void>();
export const hasConsent = () => { try { return sessionStorage.getItem(CONSENT_KEY) === "1"; } catch { return false; } };
/** The reader asked for live prices: remembered for this visit, and every wrapper on the page hears it. */
export function giveConsent() { try { sessionStorage.setItem(CONSENT_KEY, "1"); } catch { /* storage blocked: this page only */ } listeners.forEach((f) => f()); }
export function useConsent(): [boolean, () => void] {
  const [c, setC] = useState(hasConsent);
  useEffect(() => { const f = () => setC(true); listeners.add(f); return () => { listeners.delete(f); }; }, []);
  return [c, () => { setC(true); giveConsent(); }];
}
