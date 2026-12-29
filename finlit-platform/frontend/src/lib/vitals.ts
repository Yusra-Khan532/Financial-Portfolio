// Real-visitor page speed, the page side (task #672, launch pipeline L6 part 1; finlit/vitals.py, POST /api/vitals).
// One page load in SAMPLE is measured with the browser's own performance tools (PerformanceObserver: no outside script, no outside host, so the
// content security policy is unchanged): LCP, INP, CLS, FCP and TTFB, the Core Web Vitals and their two helpers, read the way Google's field data
// reads them. When the page is hidden or closed, ONE small message goes to FinLit's own server: the page address it loaded on (the server keeps
// only its type), the screen width (phone or desktop) and the five numbers. Like the visitor counter (lib/visits.ts): no cookie, no identifier,
// nothing stored in the browser, so it needs no cookie consent. Never throws, never delays the page.

export const SAMPLE = 5;                       // one page load in five (finlit/vitals.py SAMPLE; a test keeps them equal)

export type Vitals = { lcp?: number; inp?: number; cls?: number; fcp?: number; ttfb?: number };
type Shift = { value: number; startTime: number; hadRecentInput?: boolean };
type Interaction = { interactionId?: number; duration: number };

/** CLS as Google defines it: shifts not caused by the visitor's own input, grouped in windows (gaps under 1 s, at most 5 s long); the largest window. */
export function clsOf(shifts: Shift[]): number {
  let best = 0, win = 0, first = -Infinity, last = -Infinity;
  for (const s of shifts) {
    if (s.hadRecentInput) continue;
    if (s.startTime - last < 1000 && s.startTime - first < 5000) win += s.value;
    else { win = s.value; first = s.startTime; }
    last = s.startTime;
    best = Math.max(best, win);
  }
  return best;
}

/** INP as Google defines it: each interaction's longest event; then the slowest, leaving out one for every 50 interactions (the 98th percentile). */
export function inpOf(events: Interaction[]): number | undefined {
  const by = new Map<number, number>();
  for (const e of events) if (e.interactionId) by.set(e.interactionId, Math.max(by.get(e.interactionId) ?? 0, e.duration));
  if (!by.size) return undefined;
  const d = [...by.values()].sort((a, b) => b - a);
  return d[Math.min(d.length - 1, Math.floor(by.size / 50))];
}

/** The message for one page load: the page address, the screen width and the measures that were seen, rounded. */
export function payload(path: string, width: number, v: Vitals): string {
  const out: Record<string, unknown> = { path: path.slice(0, 300), w: Math.round(width || 0) };
  for (const k of ["lcp", "inp", "fcp", "ttfb"] as const) if (v[k] !== undefined && Number.isFinite(v[k])) out[k] = Math.round(v[k]!);
  if (v.cls !== undefined && Number.isFinite(v.cls)) out.cls = Math.round(v.cls * 10000) / 10000;
  return JSON.stringify(out);
}

let started = false;

/** Starts measuring this page load (call once, as the app starts). `rand` decides the sample; tests pass their own. */
export function startVitals(rand: () => number = Math.random): void {
  try {
    if (started || (import.meta.env.DEV && import.meta.env.MODE !== "test")) return;   // the local dev server is not measured
    started = true;
    if (typeof PerformanceObserver === "undefined" || document.visibilityState === "hidden" || rand() >= 1 / SAMPLE) return;   // a page opened in the background has no real first paint
    const path = location.pathname, v: Vitals = {}, shifts: Shift[] = [], events: Interaction[] = [];
    const seen = (PerformanceObserver as unknown as { supportedEntryTypes?: string[] }).supportedEntryTypes || [];
    const watch = (type: string, cb: (list: PerformanceEntry[]) => void, extra: Record<string, unknown> = {}) => {
      if (!seen.includes(type)) return;
      try { new PerformanceObserver((l) => cb(l.getEntries())).observe({ type, buffered: true, ...extra } as PerformanceObserverInit); } catch { /* an old browser */ }
    };
    const nav = performance.getEntriesByType?.("navigation")?.[0] as (PerformanceNavigationTiming & { activationStart?: number }) | undefined;
    const since = nav?.activationStart || 0;   // a prerendered page counts from the moment it was shown
    if (nav && nav.responseStart > 0) v.ttfb = Math.max(0, nav.responseStart - since);
    watch("paint", (l) => { for (const e of l) if (e.name === "first-contentful-paint") v.fcp = Math.max(0, e.startTime - since); });
    watch("largest-contentful-paint", (l) => { const e = l[l.length - 1]; if (e) v.lcp = Math.max(0, e.startTime - since); });
    watch("layout-shift", (l) => { shifts.push(...(l as unknown as Shift[])); });
    watch("event", (l) => { events.push(...(l as unknown as Interaction[])); }, { durationThreshold: 40 });
    watch("first-input", (l) => { events.push(...(l as unknown as Interaction[])); });
    let sent = false;
    const send = () => {
      if (sent) return;
      sent = true;
      try {
        if (shifts.length || v.fcp !== undefined) v.cls = clsOf(shifts);
        const inp = inpOf(events);
        if (inp !== undefined) v.inp = inp;
        if (v.lcp === undefined && v.fcp === undefined && v.ttfb === undefined) return;
        const body = payload(path, window.innerWidth, v);
        const url = `${import.meta.env.BASE_URL}api/vitals`.replace(/\/{2,}/g, "/");
        if (!(navigator.sendBeacon && navigator.sendBeacon(url, new Blob([body], { type: "application/json" })))) {
          void fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true, credentials: "same-origin" }).catch(() => {});
        }
      } catch { /* measuring must never cause an error of its own */ }
    };
    document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") send(); }, true);
    window.addEventListener("pagehide", send, true);
  } catch { /* measuring must never cause an error of its own */ }
}

/** For tests: start as a fresh page load. */
export function resetVitalsForTest(): void { started = false; }
