// The Global Desk's one widget wrapper (Part 25, docs/WORLD.md). Every TradingView widget on the site goes through it, so Part 7 (world markets
// screen) and Part 8 (economic calendar) drop it in as it is:
//   * consent and page weight: nothing is requested from TradingView until the reader can see the widget (desktop: an IntersectionObserver) or
//     asks for it with a tap (phones and touch screens: "Show live prices"; the tap is remembered for the visit, so the page's other widgets then load
//     as they come into view);
//   * the site's theme (light or dark) is passed to the widget and the widget is drawn again when the reader switches it;
//   * the locale, the symbols, fixed attributes and the partner referral id come from the register (GET /api/world/widgets, lib/liveWidgets.ts);
//   * a widget that is blocked, fails to load, does not start within LOAD_TIMEOUT_MS or is paused by FinLit shows `fallback(why, keys)` instead:
//     a tile of FinLit's own figures with its as-of date and that one-line reason (components/world/LiveFallback.tsx), and "Try again".
// The head of every widget names what it shows, its delay and its source, as the rest of the Global Desk does. Describes; never advises.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { LOAD_TIMEOUT_MS, loadWidgetScript, scriptUrl, useConsent, useLiveWidgets, usePhone, useSiteTheme, whenDefined, widgetAttributes,
  type LiveWidgetConfig, type LoadFailure, type WidgetSlot } from "../../lib/liveWidgets";
import "../../styles/live-widgets.css";
import { capFirst } from "../../lib/dots";

type Phase = "wait" | "loading" | "ready" | "failed";
const TAP_TEXT: Record<WidgetSlot, string> = { strip: "Show live prices", board: "Show the live board", calendar: "Show the live calendar" };

export function LiveWidget({ slot, height, fallback, title, timeoutMs = LOAD_TIMEOUT_MS }: {
  slot: WidgetSlot;
  /** the room kept for the widget, so nothing below it moves when it loads */
  height: number;
  /** FinLit's own figures, shown when the widget cannot be (why: the one-line reason; keys: the register's fallback rows for this widget) */
  fallback: (why: string, keys: string[]) => ReactNode;
  title?: string;
  timeoutMs?: number;
}) {
  const q = useLiveWidgets();
  const cfg = q.data;
  const w: LiveWidgetConfig | undefined = cfg?.widgets?.[slot];
  const phone = usePhone();
  const [consent, consentNow] = useConsent();
  const theme = useSiteTheme();
  const box = useRef<HTMLDivElement>(null);
  const host = useRef<HTMLDivElement>(null);
  const [visible, setVisible] = useState(false);
  const [phase, setPhase] = useState<Phase>("wait");
  const [why, setWhy] = useState("");
  const [attempt, setAttempt] = useState(0);
  const on = !!w?.on;
  const want = on && visible && (!phone || consent);

  // load when the widget's place comes within 200 px of the screen (on a phone, once the reader has also tapped, now or earlier in the visit)
  useEffect(() => {
    if (visible || !on) return;
    const el = box.current;
    if (!el) return;
    if (typeof IntersectionObserver === "undefined") { setVisible(true); return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { setVisible(true); io.disconnect(); } }, { rootMargin: "200px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [visible, on]);

  // load the script, then wait for the element to be defined; either step failing or running late shows the fallback with its reason
  const element = w?.element, locale = cfg?.locale;
  useEffect(() => {
    if (!want || !element) return;
    const url = scriptUrl(element, locale);
    if (!url) { setWhy("this live widget is not one FinLit can show"); setPhase("failed"); return; }
    let live = true;
    const started = Date.now();
    setPhase("loading");
    loadWidgetScript(url, timeoutMs)
      .then(() => whenDefined(element, Math.max(1000, timeoutMs - (Date.now() - started))))
      .then(() => { if (live) setPhase("ready"); },
        (e: LoadFailure) => { if (live) { setWhy(e?.why || "the live widget could not be loaded"); setPhase("failed"); } });
    return () => { live = false; };
  }, [want, element, locale, attempt, timeoutMs]);

  // draw the widget, and draw it again in the new theme when the reader switches
  useEffect(() => {
    const h = host.current;
    if (phase !== "ready" || !w || !cfg || !h) return;
    const el = document.createElement(w.element);
    for (const [k, v] of Object.entries(widgetAttributes(w, cfg, theme))) el.setAttribute(k, v);
    el.setAttribute("aria-label", `${w.what}, from TradingView`);
    h.replaceChildren(el);
    return () => { el.remove(); };
  }, [phase, theme, w, cfg]);

  const reason = q.isError ? "FinLit's live widget settings did not load" : cfg && !w ? "this live widget is not set up" : w && !w.on ? (w.why || "FinLit has paused this live widget.").replace(/\.$/, "") : phase === "failed" ? why : "";
  const head = (live: boolean) => (
    <div className="lw-head">
      {live ? <span className="lw-live"><i aria-hidden="true" />Live</span> : <span className="lw-own">FinLit data</span>}
      <b>{live ? (title ?? w?.what ?? "Live prices") : slot === "calendar" ? "India's latest releases" : "World markets, daily closes"}</b>
      {live && w && <span className="lw-src">{w.delay} · {capFirst(w.attribution)}</span>}
    </div>
  );

  if (reason) {
    return (
      <div className="lw lw-off" data-slot={slot} data-phase="fallback">
        {head(false)}
        {fallback(reason, w?.fallback ?? [])}
        {phase === "failed" && <button type="button" className="lw-retry" onClick={() => { setPhase("wait"); setAttempt((n) => n + 1); }}>Try the live widget again</button>}
      </div>
    );
  }
  return (
    <div className="lw" data-slot={slot} data-phase={phase} ref={box}>
      {head(true)}
      {/* the widget's own height once it is drawn; before that the box is at least that tall and grows with its message, so on a phone the
          ask and its button are never cut off (the 46 px strip held three lines of text and hid "Show live prices", seen live 7 Dec 2026) */}
      <div className="lw-frame" style={phase === "ready" ? { height } : { minHeight: height }}>
        {phase !== "ready" && (q.isLoading || !w ? <p className="lw-msg" role="status">Loading the live widget settings…</p>
          : phone && !consent ? (
            <div className="lw-ask">
              <p className="lw-msg">{w.what} from TradingView. They load only when you ask, so the page stays light on a phone.</p>
              <button type="button" className="lw-tap" onClick={() => { setVisible(true); consentNow(); }}>{TAP_TEXT[slot]}</button>
            </div>)
          : <p className="lw-msg" role="status">{phase === "loading" ? "Loading live prices from TradingView…" : "Live prices load when this part of the page is on screen."}</p>)}
        <div className="lw-host" ref={host} hidden={phase !== "ready"} />
      </div>
      {w && <p className="lw-note">{noteFor(w)}</p>}
      {w && <WhatsIn w={w} />}
    </div>
  );
}

/** One short line under the widget: what a CFD quote is, and which Indian markets the widget lacks (FinLit's own figures cover them). */
export function noteFor(w: LiveWidgetConfig): string {
  if (w.slot === "calendar") return "Release times, forecasts and prior figures for India, the US, the euro area, the UK, Japan and China, as TradingView publishes them.";
  const cfd = allSymbols(w).some((s) => /\(CFD\)/.test(s.label));
  return `${cfd ? "A CFD is a broker's quote that follows the index or commodity; it is not the exchange's own level. " : ""}NSE, NSE IX and MCX are not in the widget; FinLit's own figures cover them.`;
}
const allSymbols = (w: LiveWidgetConfig) => (w.symbols ?? []).concat(...(w.sections ?? []).map((s) => s.symbols));

/** What the widget holds, in FinLit's own words (the widget shows the provider's short tickers such as SPX500), folded away until asked. */
function WhatsIn({ w }: { w: LiveWidgetConfig }) {
  if (w.slot === "calendar") return null;
  return (
    <details className="lw-what">
      <summary>{w.slot === "strip" ? "What the strip shows" : "What the board shows"}</summary>
      {w.sections?.length
        ? <ul>{w.sections.map((s) => <li key={s.name}><b>{s.name}:</b> {s.symbols.map((x) => x.label).join(", ")}</li>)}</ul>
        : <p>{(w.symbols ?? []).map((x) => x.label).join(", ")}.</p>}
    </details>
  );
}

export default LiveWidget;
