// Analytics step 2 (task #685; the owner's choice of 27 Nov 2026, "both, in two steps": step 1 is our own cookie-free counter, lib/visits.ts).
// Google Analytics 4 (property "FinLit (finlitventures.com)", web stream "FinLit web", Measurement ID G-5LBVRHGNM0, made by the founder on
// 13 Dec 2026) runs ONLY for a visitor who chose Accept on the cookie banner (components/CookieBanner.tsx).
//   - Before a choice, after Decline, in the demo build, on the local dev server and in tests: nothing is loaded from Google and nothing is sent.
//   - Consent Mode starts at "denied" for everything; Accept grants analytics storage only. Ad storage, ad user data and ad personalisation
//     stay denied, Google signals and ad personalisation signals are off.
//   - Google gets the page address WITHOUT its query string (only the utm_ campaign tags are kept) and without the part after #, the page
//     title, and the previous page cut the same way. Never a member's id, name or email: no user_id, no custom data.
//   - On the sign-in and account-email pages, the admin pages and a member's own pages (HELD) Google Analytics sends nothing at all: it is not
//     loaded while the visit starts on one, and its kill switch (window["ga-disable-G-5LBVRHGNM0"]) is on while one of them is open, set before
//     the address changes (guardHistory).
//   - If Google's own history tracking is on in the stream's settings, Google Analytics switches itself off for the rest of the page load
//     (watchGoogle, below): it would otherwise send full addresses and remember the previous one. The founder turns that setting off.
//   - A choice is remembered in this browser for a year (lib/persist.ts, key finlit:ui:consent-analytics), then the banner asks again. The
//     footer's "Cookie settings" opens the banner again at any time; Decline after Accept switches Google Analytics off and removes its cookies.
//   - A browser that sends Global Privacy Control counts as Decline until the visitor chooses otherwise in Cookie settings.
import { useEffect, useSyncExternalStore } from "react";
import { useLocation } from "react-router";
import { loadUi, saveUi } from "./persist";
import { pageTitle } from "./title";

export const GA_ID = "G-5LBVRHGNM0";
export const GA_SCRIPT = `https://www.googletagmanager.com/gtag/js?id=${GA_ID}`;
const KILL = `ga-disable-${GA_ID}`;
const KEY = "consent-analytics";
const VERSION = 1;
const REMEMBER_DAYS = 365;
const UTM = ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"];

/** Pages where Google Analytics sends nothing (the address itself, or a page under it): sign-in and account-email pages (their links carry
 *  one-time tokens and email addresses), the admin pages, and the pages that show a member's own data. */
export const HELD = ["login", "forgot-password", "reset-password", "verify-email", "unsubscribe", "admin", "console", "account", "checkout", "receipt", "dashboard",
  "watchlist", "holdings", "mf-portfolio", "etf-portfolio", "my-investments", "alerts", "world/alerts", "world/digest", "world/brief", "brief"] as const;

export type Choice = "accepted" | "declined";
type Stored = { choice: Choice; at: string };   // at: the day of the choice, YYYY-MM-DD

type Win = Window & { dataLayer?: unknown[] } & Record<string, unknown>;
const win = (): Win => window as unknown as Win;

// ------------------------------------------------------------------------------------------------ where it runs
let activeOverride: boolean | null = null;
/** True on the live site only: the production build, not the demo build. Tests switch it on with setAnalyticsActiveForTest. */
export function analyticsActive(): boolean {
  if (activeOverride !== null) return activeOverride;
  return import.meta.env.PROD && import.meta.env.VITE_DEMO !== "1" && typeof window !== "undefined";
}

// ------------------------------------------------------------------------------------------------ the stored choice
const today = (): string => new Date().toISOString().slice(0, 10);
const isStored = (d: unknown): Stored | null => {
  if (!d || typeof d !== "object" || Array.isArray(d)) return null;
  const { choice, at } = d as Record<string, unknown>;
  if ((choice !== "accepted" && choice !== "declined") || typeof at !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(at)) return null;
  const days = (Date.now() - Date.parse(`${at}T00:00:00Z`)) / 86_400_000;
  return days > -2 && days <= REMEMBER_DAYS ? { choice, at } : null;   // older than a year (or a clock far off): ask again
};
const gpc = (): boolean => { try { return (navigator as Navigator & { globalPrivacyControl?: boolean }).globalPrivacyControl === true; } catch { return false; } };

type State = { choice: Choice | null; open: boolean; focus: number };
let state: State | null = null;
const listeners = new Set<() => void>();
function read(): State {
  if (!state) {
    const saved = loadUi<Stored | null>(KEY, VERSION, isStored, null)?.choice ?? null;
    const choice = saved ?? (gpc() ? "declined" : null);
    state = { choice, open: choice === null, focus: 0 };
  }
  return state;
}
function update(next: Partial<State>): void { state = { ...read(), ...next }; listeners.forEach((f) => f()); }
const subscribe = (f: () => void) => { listeners.add(f); return () => { listeners.delete(f); }; };

/** The visitor's choice (null: none yet) and whether the banner is open. */
export function useConsent(): State { return useSyncExternalStore(subscribe, read, read); }
export function consentChoice(): Choice | null { return read().choice; }

/** Record Accept or Decline, close the banner, and start or stop Google Analytics to match. */
export function choose(choice: Choice): void {
  saveUi<Stored>(KEY, VERSION, { choice, at: today() });
  update({ choice, open: false });
  if (choice === "accepted") { startAnalytics(); notePage(location.href, true); } else stopAnalytics();
}

/** The footer's "Cookie settings": open the banner again (and move the keyboard focus to it). */
export function openCookieSettings(): void { update({ open: true, focus: read().focus + 1 }); }

// ------------------------------------------------------------------------------------------------ what Google may see
/** The address as Google Analytics may see it: no query string except the utm_ campaign tags, nothing after #. "" when there is none. */
export function cleanUrl(href: string): string {
  if (!href) return "";
  try {
    const u = new URL(href, location.href);
    if (u.protocol !== "https:" && u.protocol !== "http:") return "";
    const keep = new URLSearchParams();
    for (const k of UTM) { const v = u.searchParams.get(k); if (v) keep.set(k, v.slice(0, 100)); }
    const q = keep.toString();
    return `${u.origin}${u.pathname}${q ? `?${q}` : ""}`;
  } catch { return ""; }
}

/** True on the pages where Google Analytics sends nothing (HELD). */
export function isHeld(pathname: string): boolean {
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  let p = pathname.startsWith(base) ? pathname.slice(base.length) : pathname;
  try { p = decodeURIComponent(p); } catch { /* keep it as it is */ }
  p = p.replace(/^\/+|\/+$/g, "").toLowerCase();
  return HELD.some((x) => p === x || p.startsWith(`${x}/`));
}

// ------------------------------------------------------------------------------------------------ Google Analytics
// Google Analytics never learns of a change of address from the browser: the page views are ours (notePage), with clean addresses.
//   - The script loads only on a page that is not HELD (an Accept on the sign-in page waits for the next page).
//   - Google's own "page changes based on browser history events" (a setting of the web stream, on by default) wraps history.pushState and
//     listens to popstate and hashchange. It would send the full address, query string and all, and remember the previous address (an email
//     or a one-time token on the account pages) to send as the next page's referrer. Measured with the stream's own script on 13 Dec 2026.
//     So when the script turns out to have wrapped the history (watchGoogle), Google Analytics is switched off for the rest of that page load:
//     at most the first page view has gone, with its clean address. With the setting off (the founder's browser prompt), nothing is wrapped
//     and every page view is sent.
let wanted = false;     // the visitor accepted, on the live site
let loaded = false;     // the script tag is on the page
let hooked = false;     // Google's history tracking is on: off for this page load (fail closed)
let withdrawn = false;  // declined after accepting, on this page load
let lastSent = "";
let pending: string | null = null;
let timer: ReturnType<typeof setTimeout> | undefined;
// Each page view carries its own page's title (task #692). A page sets its title (lib/title.ts) once its code has arrived and it has drawn, which
// on a first visit to a lazily loaded page (Screener, About) took longer than the 1 s this used to wait: the founder's live test of 13 Dec 2026
// (browser prompt P8 part 2) saw every page after the first recorded under the previous page's title. So a page view now waits until the title
// is no longer the one the last page view carried (on the first page: the one the page arrived with, the crawler title) and has held for
// SETTLE ms, at most CEILING ms. Leaving the page or moving on sends it at once, as before.
const SETTLE = 800;
const CEILING = 5000;
const STEP = 100;
let bootTitle = typeof document !== "undefined" ? document.title : "";
let lastTitle = "";         // the title the last page view carried
let before = "";            // the title the pending page must move away from
let seen = "";              // the title last seen while waiting, and since when
let seenAt = 0;
let notedAt = 0;
let guards: { push: History["pushState"]; replace: History["replaceState"] } | null = null;

function gtag(..._args: unknown[]): void {
  // gtag.js reads the arguments object itself (not an array), as in Google's own snippet
  // eslint-disable-next-line prefer-rest-params
  (win().dataLayer = win().dataLayer || []).push(arguments);
}

function setKill(on: boolean): void { try { win()[KILL] = on || withdrawn || hooked; } catch { /* ignore */ } }

/** True (and Google Analytics off for this page load) once the script has wrapped the browser history: Google's own history tracking is on. */
function watchGoogle(): boolean {
  if (hooked) return true;
  if (!loaded || !guards) return false;
  const h = window.history;
  if (h.pushState === guards.push && h.replaceState === guards.replace) return false;
  hooked = true;
  pending = null;
  setKill(true);
  h.pushState = guards.push;   // and the page's own changes of address go straight to the browser again
  h.replaceState = guards.replace;
  return true;
}

/** Installed before the script loads, so these run before anything the script adds: the kill switch is set before an address change reaches it. */
function guardHistory(): void {
  if (guards) return;
  const h = window.history;
  const wrap = (original: History["pushState"]): History["pushState"] => function (this: History, data: unknown, unused: string, url?: string | URL | null) {
    try {
      if (!watchGoogle() && url != null && isHeld(new URL(String(url), location.href).pathname)) { flush(); setKill(true); }
    } catch { /* never block the page */ }
    return original.call(this, data, unused, url);
  };
  guards = { push: wrap(h.pushState), replace: wrap(h.replaceState) };
  h.pushState = guards.push;
  h.replaceState = guards.replace;
  const moved = () => { if (!watchGoogle() && isHeld(location.pathname)) setKill(true); };
  addEventListener("popstate", moved);
  addEventListener("hashchange", moved);
  addEventListener("pagehide", flush);
  addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(); });
}

function load(): void {
  if (loaded) return;
  loaded = true;
  try {
    gtag("consent", "default", { ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied", analytics_storage: "denied" });
    gtag("consent", "update", { analytics_storage: "granted" });
    // send_page_view false as a "set" BEFORE config: this Google tag ignores it inside config and would send its own first page view, with the
    // title of whatever page was showing (measured 13 Dec 2026). The page views are ours (notePage), each with its own page's title.
    gtag("set", "send_page_view", false);
    gtag("set", { page_location: cleanUrl(location.href), page_referrer: cleanUrl(document.referrer) });
    gtag("js", new Date());
    gtag("config", GA_ID, { send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false,
      cookie_expires: REMEMBER_DAYS * 86_400, cookie_flags: "secure;samesite=lax" });   // its cookies last no longer than the choice
    const s = document.createElement("script");
    s.async = true;
    s.src = GA_SCRIPT;
    s.dataset.finlit = "ga4";
    s.onload = () => { watchGoogle(); };
    document.head.appendChild(s);
  } catch { /* analytics must never break the page */ }
}

/** After Accept, on the live site: get ready, and load Google Analytics now unless this page is HELD (then at the next page that is not). */
export function startAnalytics(): void {
  if (!analyticsActive()) return;
  wanted = true;
  withdrawn = false;
  try {
    guardHistory();
    if (loaded) { gtag("consent", "update", { analytics_storage: "granted" }); setKill(isHeld(location.pathname)); return; }   // Accept again after a Decline
    if (isHeld(location.pathname)) { setKill(true); return; }
    load();
  } catch { /* analytics must never break the page */ }
}

/** Decline (or a withdrawn Accept): Google Analytics stops sending for the rest of this page load, and its cookies are removed. */
export function stopAnalytics(): void {
  withdrawn = true;
  wanted = false;
  pending = null;
  if (timer) clearTimeout(timer);
  if (loaded) { setKill(true); gtag("consent", "update", { analytics_storage: "denied" }); }
  clearGaCookies();
}

/** Remove Google Analytics' cookies (_ga, _ga_<id>) for this host and each parent domain they may have been set on. */
export function clearGaCookies(): void {
  try {
    const names = document.cookie.split(";").map((c) => c.split("=")[0].trim()).filter((n) => n === "_ga" || n.startsWith("_ga_") || n === "_gid");
    if (!names.length) return;
    const parts = location.hostname.split(".");
    const domains = [""];
    for (let i = 0; i < parts.length - 1; i++) domains.push(`; domain=.${parts.slice(i).join(".")}`);
    for (const n of names) for (const d of domains) document.cookie = `${n}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/${d}`;
  } catch { /* ignore */ }
}

function flush(): void {
  if (timer) { clearTimeout(timer); timer = undefined; }
  if (!pending || withdrawn || watchGoogle()) { pending = null; return; }
  const loc = pending;
  pending = null;
  const ref = lastSent || cleanUrl(document.referrer);
  lastSent = loc;
  lastTitle = pageTitle();
  gtag("set", { page_location: loc, page_referrer: ref });
  gtag("event", "page_view", { page_location: loc, page_referrer: ref, page_title: lastTitle.slice(0, 300) });
}

/** While a page view waits: send it once the page has its own title and it has held for SETTLE ms, or at CEILING ms whatever the title. */
function tick(): void {
  timer = undefined;
  if (!pending) return;
  const now = Date.now();
  const t = pageTitle();
  if (t !== seen) { seen = t; seenAt = now; }
  if ((t !== before && now - seenAt >= SETTLE) || now - notedAt >= CEILING) { flush(); return; }
  timer = setTimeout(tick, STEP);
}

/** A page was shown. Its page view is sent once the page has set its own title (tick), or at once with `now`. Nothing for HELD pages. */
export function notePage(href: string, now = false): void {
  if (!wanted || withdrawn || watchGoogle()) return;
  try {
    const u = new URL(href, location.href);
    const held = isHeld(u.pathname);
    if (held) { flush(); setKill(true); return; }
    load();   // the first page that is not HELD, when the visit began on one
    setKill(false);
    const loc = cleanUrl(u.href);
    if (!loc || loc === (pending ?? lastSent)) return;   // only a query string changed: the same page for Google Analytics
    flush();
    pending = loc;
    if (now) { flush(); return; }
    before = lastTitle || bootTitle;
    seen = pageTitle();
    notedAt = seenAt = Date.now();
    timer = setTimeout(tick, STEP);
  } catch { /* ignore */ }
}

/** Mounted once in the layout: starts Google Analytics when the stored choice is Accept, and notes every page shown. Draws nothing. */
export function AnalyticsPageViews(): null {
  const { pathname, search } = useLocation();
  const { choice } = useConsent();
  useEffect(() => { if (choice === "accepted") startAnalytics(); }, [choice]);
  useEffect(() => { notePage(location.href); }, [pathname, search, choice]);
  return null;
}

// ------------------------------------------------------------------------------------------------ tests
/** Task #732 (the QA report's guided tour, "Measure it"): one named event, such as the calculators' tour started, a step seen, finished or skipped. Sent
 *  only on the live site, after Accept, with Google's script on the page, and never from a held page; otherwise nothing happens. */
export function trackEvent(name: string, params: Record<string, string | number> = {}): void {
  try { if (!analyticsActive() || !loaded || read().choice !== "accepted" || isHeld(location.pathname)) return; gtag("event", name, params); } catch { /* never breaks the page */ }
}

export function setAnalyticsActiveForTest(on: boolean | null): void { activeOverride = on; }
export function resetAnalyticsForTest(): void {
  state = null; wanted = false; loaded = false; hooked = false; withdrawn = false; lastSent = ""; pending = null;   // the history guard stays: one per window
  bootTitle = document.title; lastTitle = ""; before = ""; seen = ""; seenAt = 0; notedAt = 0;
  if (timer) clearTimeout(timer);
  timer = undefined;
  listeners.clear();
}
