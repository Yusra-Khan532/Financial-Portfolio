import { MEDIA_V } from "../landing/mediaVersion";
import { lazy, Suspense, useInsertionEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import { PageLoading } from "../components/LogoLoader";
import { useAuthMaybe } from "../lib/auth";
import { apiGet, type SearchIndex } from "../lib/api";
import { notifyPlan } from "../lib/account";
import { firstName } from "../lib/personName";   // task #660 (01-6): "Welcome back, Dash" for a name typed "dash check", as the Dashboard greets
import type { GoLiveOptions } from "../landing/golive";   // types only: the script itself loads after the first paint (S6)
import { landingPage, loadLanding } from "../landing/r926/early";
import { OpeningAnimation } from "../landing/OpeningAnimation";
import { LaunchSoon } from "../landing/LaunchSoon";
import "../styles/human-home.css";
import "../styles/explore-tools.css";
import "../styles/prism-showcase.css";
import "../styles/mf-showcase.css";
import "../landing/golive.css";
import "../landing/landing-overrides.css";   // task #553: the pack's changes, loaded after the live landing CSS

/** Task #926: the page itself is a file of its own (95 KB that no other page needs). public/theme-init.js asks for it in the page head on "/", so it
 *  comes with the main script, not after it (vite.config.ts writes its names there). */
const LandingLater = lazy(loadLanding);

/** The product tour per page theme (the dark recording on the light page, the light one on the dark). The posters are the recordings' webp stills
 *  (the same frames as landing/golive/tour-*-poster.jpg, half the bytes; S6, task #666). public/theme-init.js asks for the same poster in the page
 *  head on the landing page, so it is already there when the tour is drawn (Home.speed666.test.ts keeps the two in step). */
export const TOURS = {
  light: { src: `/landing/finlit-tour-dark-720p.mp4${MEDIA_V}`, poster: "/landing/finlit-tour-dark-poster.webp" },
  dark: { src: `/landing/finlit-tour-light-720p.mp4${MEDIA_V}`, poster: "/landing/finlit-tour-light-poster.webp" },
} as const;
export const tourFor = (theme: string | undefined) => (theme === "dark" ? TOURS.dark : TOURS.light);

type QuoteRows = { fields: string[]; rows: (string | number | null)[][] };

/** The landing page is being removed for another page. It is hidden first: a phone's "Watch FinLit" button would otherwise show again for a moment, without
 *  the page's own class, and its picture (65 KB) was fetched beside the code of the page being opened, which came 0.2 to 0.4 s later for it (S6, 22 Dec 2026).
 *  Only for an insertion effect's cleanup: a layout effect's also runs when React merely hides the page, which would then stay blank. */
export function leaveHome() {
  const page = document.querySelector<HTMLElement>(".hh");
  if (page) page.style.display = "none";
}

/** The landing page, its Compare page (/#compare-hub) and its plans view (/#pricing): task #926, landing/r926. This gives them the site's data. */
export function Home() {
  // already here on a first load of "/" (main.tsx waits for it): drawn at once, with no loading screen before it
  const [Landing926] = useState(() => landingPage() ?? LandingLater);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const user = useAuthMaybe()?.user, signedIn = !!user;   // task #542 item 15: a member's start buttons read "Go to dashboard"
  // the tour for the theme the page opens in, so only one recording loads (the pack: the dark recording on the light page, the light one on the dark)
  const [tour] = useState(() => tourFor(typeof document !== "undefined" ? document.documentElement.dataset.theme : undefined));
  useInsertionEffect(() => leaveHome, []);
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
    redesign: true,   // task #926
  }), [navigate, qc, signedIn]);
  // the Launching soon pop-up (task #553: once per visit); the opening animation only for ?splash=1 (task #926: "Skip the 4.7-second logo intro")
  return <><Suspense fallback={<div style={{ minHeight: "100svh" }}><PageLoading label="Loading the page" /></div>}><Landing926 tour={tour} live={goLiveOptions} member={user ? firstName(user.name) : null} /></Suspense><OpeningAnimation /><LaunchSoon signedIn={signedIn} /></>;
}
