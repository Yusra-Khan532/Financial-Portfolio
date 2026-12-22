import { MEDIA_V } from "../landing/mediaVersion";
import { useEffect, useInsertionEffect, useLayoutEffect, useMemo, useState } from "react";
import { sheetOn } from "../lib/wholeSheet";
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

/** The element's own fade-in is over (at once when it has none; 1.5 s at most, so a stopped animation never holds anything back). */
export function fadedIn(el: Element | null): Promise<unknown> {
  const running = el?.getAnimations?.() ?? [];
  return Promise.race([Promise.allSettled(running.map((a) => a.finished)), new Promise((done) => { setTimeout(done, 1500); })]);
}

/** The landing page is being removed for another page. It is hidden first: a phone's "Watch FinLit" button would otherwise show again for a moment, without
 *  the page's own class, and its picture (65 KB) was fetched beside the code of the page being opened, which came 0.2 to 0.4 s later for it (S6, 22 Dec 2026).
 *  Only for an insertion effect's cleanup: a layout effect's also runs when React merely hides the page, which would then stay blank. */
export function leaveHome() {
  const page = document.querySelector<HTMLElement>(".hh");
  if (page) page.style.display = "none";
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
  // then the whole style sheet goes on, before the next page is laid out or measured. This order: with the page still showing, the browser styled it all
  // over again (558 of the 705 elements) just before it was dropped, and the longest task while the next page drew was twice as long
  useInsertionEffect(() => sheetOn, []);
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
  // S6 (task #666): the interactive parts' script (landing/golive.js, about 15 KB compressed, and 0.15 to 0.4 s of work on a mid-range phone) is
  // fetched after the first view instead of in it, and runs once the page has loaded and drawn two more frames, so the tour's poster (the main
  // picture) is on screen before that work starts. It always ran after the first paint (an effect); its video already waited for the load event.
  useEffect(() => {
    let stop: (() => void) | undefined, gone = false, frame = 0, cancelWait = () => {};
    const code = import("../landing/golive");
    const drawn = new Promise<void>((done) => {
      const frames = () => { frame = requestAnimationFrame(() => { frame = requestAnimationFrame(() => done()); }); };
      // The page's top fades in (.hh, about half a second), and this work in the middle of it drew the fade, and the picture in it, out: wait for its
      // end too. The load event used to come after it; with the page's own first style sheet it comes before the app has drawn (22 Dec 2026).
      const pageIn = () => { void fadedIn(document.querySelector(".hh")).then(() => { if (!gone) frames(); }); };
      if (document.readyState === "complete") pageIn(); else window.addEventListener("load", pageIn, { once: true });
      cancelWait = () => window.removeEventListener("load", pageIn);
    });
    void Promise.all([code, drawn]).then(([{ initGoLive }]) => { if (!gone) stop = initGoLive(goLiveOptions); });
    return () => { gone = true; cancelWait(); cancelAnimationFrame(frame); stop?.(); };
  }, [goLiveOptions]);
  // task #553: the opening animation (once per session) and the Launching soon pop-up (once per visit, after it), on the landing page only
  return <><GoLiveMarkup doors={<PhoneDoors />} tour={tour} signedIn={signedIn} /><OpeningAnimation /><LaunchSoon signedIn={signedIn} /></>;
}
