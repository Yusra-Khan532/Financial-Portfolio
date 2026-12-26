import { MEDIA_V } from "../landing/mediaVersion";
import { useEffect, useInsertionEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { Icon } from "../lib/icons";
import { useDocTitle } from "../lib/title";
import { useAuthMaybe } from "../lib/auth";
import { apiGet, type SearchIndex } from "../lib/api";
import { notifyPlan } from "../lib/account";
import { firstName } from "../lib/personName";   // task #660 (01-6): "Welcome back, Dash" for a name typed "dash check", as the Dashboard greets
import { GoLiveMarkup } from "../landing/GoLiveMarkup";
import type { GoLiveOptions } from "../landing/golive";   // types only: the script itself loads after the first paint (S6)
import { OpeningAnimation } from "../landing/OpeningAnimation";
import { LaunchSoon } from "../landing/LaunchSoon";
import "../styles/human-home.css";
import "../styles/explore-tools.css";
import "../styles/prism-showcase.css";
import "../styles/mf-showcase.css";
import "../landing/golive.css";
import "../landing/landing-overrides.css";   // task #553: the pack's changes, loaded after the live landing CSS

/** On a phone (mobile-app.css shows it under 860px only): the landing's first doors. A member sees "Continue to your dashboard" first; everyone sees
 *  the three places people start most (Markets today, a company, the screener). Owner, 25 Nov 2026: open on the landing, go on from there. */
function PhoneDoors() {
  const user = useAuthMaybe()?.user;
  return (
    <div className="ma-doors">
      {user && <Link to="/dashboard" className="ma-door ma-door--me"><span className="ma-door-i"><Icon name="table" /></span><span className="ma-door-t"><b>Continue to your dashboard</b><small>{firstName(user.name) ? `Welcome back, ${firstName(user.name)}` : "Welcome back"}: your stocks, alerts and portfolio</small></span><Icon name="arrow" /></Link>}
      <nav className="ma-door-row" aria-label="Start here">
        <Link to="/markets" className="ma-door-s"><Icon name="activity" /><span>Markets today</span></Link>
        <Link to="/research" className="ma-door-s"><Icon name="search" /><span>Find a company</span></Link>
        <Link to="/screener" className="ma-door-s"><Icon name="table" /><span>Screener</span></Link>
      </nav>
    </div>
  );
}

/** The product tour per page theme (the dark recording on the light page, the light one on the dark). The posters are the recordings' webp stills
 *  (the same frames as landing/golive/tour-*-poster.jpg, half the bytes; S6, task #666). public/theme-init.js asks for the same poster in the page
 *  head on the landing page, so it is already there when the tour is drawn (Home.speed666.test.ts keeps the two in step). */
export const TOURS = {
  light: { src: `/landing/finlit-tour-dark-720p.mp4${MEDIA_V}`, poster: "/landing/finlit-tour-dark-poster.webp" },
  dark: { src: `/landing/finlit-tour-light-720p.mp4${MEDIA_V}`, poster: "/landing/finlit-tour-light-poster.webp" },
} as const;
export const tourFor = (theme: string | undefined) => (theme === "dark" ? TOURS.dark : TOURS.light);

/** golive.js place(), done before the first paint: on a phone (760px or narrower, Data Saver off) the tour figure goes under the start buttons and
 *  the page gets lp-vph (which hides the phone's "Watch FinLit" button; public/theme-init.js sets it already on a first load of /). place() then
 *  finds it done. Leaving the page takes lp-vph away (golive.js's cleanup did, but that script may not have arrived yet). */
export function placeTourEarly() {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return;
  const fig = document.getElementById("lp-vid");
  const aft = document.querySelector(".hh-top .cta-row") || document.querySelector(".hh-top .hh-lede");
  const saveData = !!(navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData;
  if (!fig || !aft || saveData || !window.matchMedia("(max-width:760px)").matches) return;
  if (fig.previousElementSibling !== aft) aft.parentNode!.insertBefore(fig, aft.nextSibling);
  document.documentElement.classList.add("lp-vph");
}

type QuoteRows = { fields: string[]; rows: (string | number | null)[][] };

/** The landing page is being removed for another page. It is hidden first: a phone's "Watch FinLit" button would otherwise show again for a moment, without
 *  the page's own class, and its picture (65 KB) was fetched beside the code of the page being opened, which came 0.2 to 0.4 s later for it (S6, 22 Dec 2026).
 *  Only for an insertion effect's cleanup: a layout effect's also runs when React merely hides the page, which would then stay blank. */
export function leaveHome() {
  const page = document.querySelector<HTMLElement>(".hh");
  if (page) page.style.display = "none";
}

/** The address inside the site that a click on one of the landing page's plain links asks for; null for any other click (another button, a modifier key,
 *  a link to a new tab, one already handled). The same rule as landing/golive.js, for the moments before that script runs: until then a quick tap on
 *  "See a sample company report" or "Start free" loaded the whole site again (task #666). */
export function siteLink(e: MouseEvent): string | null {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return null;
  const a = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>('.hh a[href^="/"]') : null;
  return !a || a.target || a.dataset.notify != null ? null : a.getAttribute("href");
}

/** Task #407: the landing page from the team's go-live pack (finlit-landing-golive-26nov.zip, 26 Nov 2026): hero with a company check and the product
 *  tour, "Six areas. N tools." (counted from goliveData since task #550), FinLit Scores (Prism and Mutual Fund Score), "Where would you like to begin?", the plans and the closing line. The
 *  markup is in landing/GoLiveMarkup.tsx; its interactive parts are run by landing/golive.js on the site's own data. */
export function Home() {
  useDocTitle("Research deeper, invest with clarity", "Explore statistical scoring models, customizable analytical tools, comprehensive company reports, sector insights and much more for every listed Indian company, all in one platform. Information only, not investment advice.");
  const navigate = useNavigate();
  const qc = useQueryClient();
  const signedIn = !!useAuthMaybe()?.user;   // task #542 item 15: a member's start buttons read "Go to dashboard"
  // the tour for the theme the page opens in, so only one recording loads (the pack: the dark recording on the light page, the light one on the dark)
  const [tour] = useState(() => tourFor(typeof document !== "undefined" ? document.documentElement.dataset.theme : undefined));
  // S6 (task #666): on a phone the tour sits under the start buttons from the first paint (golive.js place() moved it there only after the page had
  // painted, so the phone first drew the "Watch FinLit" button, fetching a second poster, and showed the tour about 0.4 s later)
  useInsertionEffect(() => leaveHome, []);
  useLayoutEffect(() => { placeTourEarly(); return () => document.documentElement.classList.remove("lp-vph"); }, []);
  const goLiveOptions = useMemo<GoLiveOptions>(() => ({
    navigate: (to: string) => { void navigate(to); },
    // the same cached list as the header search (lib/api useSearchIndex)
    searchIndex: () => qc.fetchQuery({ queryKey: ["search-index"], queryFn: () => apiGet<SearchIndex>("/api/stocks/search-index"), staleTime: 3_600_000 }),
    quote: async (symbol: string) => {
      const q = await apiGet<QuoteRows>(`/api/search/quotes?symbols=${encodeURIComponent(symbol)}`);
      const row = q.rows.find((r) => r[q.fields.indexOf("symbol")] === symbol);
      if (!row) return null;
      const at = (f: string) => row[q.fields.indexOf(f)];
      return { price: (at("price") as number | null) ?? null, changePct: (at("changePct") as number | null) ?? null, priceDate: (at("priceDate") as string | null) ?? null };
    },
    // task #553: the plan table's prices follow the site's one switch (lib/config SHOW_PRICES), as /plans does; task #542's pricesLive is gone
    notify: notifyPlan,   // task #631 H11: a member's Notify me registers in place
    signedIn,
  }), [navigate, qc, signedIn]);
  const live = useRef(false);   // golive.js is running and opens the page's links itself
  useLayoutEffect(() => {
    const open = (e: MouseEvent) => {
      const to = live.current ? null : siteLink(e);
      if (to) { e.preventDefault(); void navigate(to); }
    };
    document.addEventListener("click", open);
    return () => document.removeEventListener("click", open);
  }, [navigate]);
  // S6 (task #666): the interactive parts' script (landing/golive.js, about 15 KB compressed, and 0.15 to 0.4 s of work on a mid-range phone) is
  // fetched after the first view instead of in it, and runs once the page has loaded and drawn two more frames, so the tour's poster (the main
  // picture) is on screen before that work starts. It always ran after the first paint (an effect); its video already waited for the load event.
  useEffect(() => {
    let stop: (() => void) | undefined, gone = false, frame = 0, cancelWait = () => {};
    const code = import("../landing/golive");
    const drawn = new Promise<void>((done) => {
      const frames = () => { frame = requestAnimationFrame(() => { frame = requestAnimationFrame(() => done()); }); };
      if (document.readyState === "complete") frames(); else window.addEventListener("load", frames, { once: true });
      cancelWait = () => window.removeEventListener("load", frames);
    });
    void Promise.all([code, drawn]).then(([{ initGoLive }]) => { if (!gone) { stop = initGoLive(goLiveOptions); live.current = true; } });
    return () => { gone = true; live.current = false; cancelWait(); cancelAnimationFrame(frame); stop?.(); };
  }, [goLiveOptions]);
  // task #553: the opening animation (once per session) and the Launching soon pop-up (once per visit, after it), on the landing page only
  return <><GoLiveMarkup doors={<PhoneDoors />} tour={tour} signedIn={signedIn} /><OpeningAnimation /><LaunchSoon signedIn={signedIn} /></>;
}
