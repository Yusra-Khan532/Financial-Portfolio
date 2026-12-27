import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "./App";
import { onLanding } from "./landing/introState";
import { landingReady } from "./landing/r926/early";
import { apiGet } from "./lib/api";
import { politeDelay } from "./lib/retryRules";
import { filtersFromParams, listPath, summaryPath } from "./lib/deals";
import { earlyAnswer } from "./lib/earlyData";
import { startEarly } from "./lib/earlyStore";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { UIProvider } from "./lib/ui";
import { AuthProvider } from "./lib/auth";
import { StateSync } from "./lib/sync";
import { VisitCounter } from "./lib/visits";
import { startVitals } from "./lib/vitals";
import { handOverSplash, SplashDone } from "./lib/splash";
import { textFirst } from "./lib/textFirst";
import { takeHome } from "./landing/r926/homePage";
import "@fontsource-variable/inter/wght.css";
import "./styles/rupee.css";   // S6 (task #666): the rupee sign from its own small file (after the font's sheet, so it wins)
import { aliasInter } from "./lib/interAlias";
import { keepServerPage } from "./lib/serverPage";
import "./lib/title";   // reads the canonical address the server sent before any navigation (one address per page)
import "@fontsource-variable/source-serif-4/wght.css";
import "./styles/typescale.css";
import "./styles/finlit.css";
import "./styles/icons.css";   // task #626: the icon set's one rule set (sizes 16 / 20 / 24, one weight, whole pixels)
import "./styles/site.css";
import "./styles/stock2.css";
import "./styles/ownership.css";
import "./styles/tools.css";
import "./styles/charthelp.css";
import "./styles/premium.css";
import "./styles/account.css";
import "./styles/human-pages.css";
import "./styles/theme.css";
import "./styles/depth3d.css";
import "./styles/leadership.css";
import "./styles/prism.css";
import "./styles/pagefaqs.css";
import "./styles/luxe.css";
import "./styles/design-system.css";
import { installDemo } from "./lib/demo";
import { installResilience } from "./lib/resilience";
import { dropFreshMark } from "./lib/freshReload";
import { installSvgTextFit } from "./lib/svgText";
// Loaded last so these (sidebar, earnings dialog, opaque overlays) win over the page styles above. Kept apart from the style list so a team change there never collides with it.
import "./styles/sidebar.css";
import "./styles/earnings.css";
import "./styles/calm.css";
import "./styles/type227.css";   // task #227: serif section titles, readable placeholders (after calm.css, which sets the type roles)
import "./styles/chartzoom.css";
import "./styles/site-green.css";   // task #161: the landing green is the dark background of every page (after the theme layers; overlay.css stays last)
import "./styles/ui-tokens.css";   // task #310: the design rules as variables (after every theme layer, so they win)
import "./styles/ui.css";   // task #310: the shared ui- pieces (Button, Tabs, Card, PageTitle, Input, Chip in components/ui)
import "./styles/task370.css";   // task #370: .btn.sm is the small button on every page (was only in dcf.css)
import "./styles/phone310.css";   // task #310 part E: the phone layer under 860px (header, bottom bar, toasts, 44px taps)
import "./styles/nav43.css";   // task #499 (developer file 43): the side menu and All pages (task #553: the header is styles/flh.css)
import "./styles/mobile-app.css";   // the phone app (docs/MOBILE-APP.md): section chips, Tools button, slim footer, under 860px (task #553: the tabs and Menu sheet are the header's)
import "./styles/social-follow.css";   // task #549: Follow on LinkedIn and Follow on Instagram in every footer (after mobile-app.css)
import "./styles/ask-check.css";
import "./styles/ask-engine.css";
import "./styles/research-reports.css";
// Task #553: the one header (components/header), after every page sheet so the older global button, link and focus rules do not reach into it; every
// rule is .flh-scoped. overlay.css and the premium layer stay last: they style no part of the header.
import "./styles/flh.css";
import "./styles/overlay.css";
// Task #542 (R9): the shared premium layer, the last global stylesheet (after overlay.css), so its table, type and badge rules win over the sheets above.
import "./styles/finlit-premium.css";
import { purgeLegacy } from "./lib/persist";

dropFreshMark();   // task #673: before anything reads the address
installDemo();
installResilience();
installSvgTextFit();
// Layout/behaviour flags written by releases before lib/persist.ts (raw, unversioned): drop them so stale values cannot reshape this release.
purgeLegacy(["finlit-side", "finlit-side-groups", "finlit-dash-open", "finlit-etf-cols-v2", "finlit-mf-cols-v4"], ["finlit.side."]);

const client = new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false, retryDelay: politeDelay } } });

// The IPO pages' data starts downloading with the main script instead of after the IPO page's own script has arrived (that waited about 1.7 s on a
// desktop and 3.4 s on a phone, 27 Nov 2026). Same keys and requests as lib/ipo.ts (useIpos) and lib/ipoHistory.ts (useIpoHistory), so the page
// picks these up; if one fails, the page asks again as before.
{
  const path = window.location.pathname.slice(import.meta.env.BASE_URL.replace(/\/$/, "").length) || "/";
  if (/^\/ipo(\/all)?\/?$/.test(path)) {
    void client.prefetchQuery({ queryKey: ["ipo-history"], queryFn: () => apiGet("/api/ipos/history"), staleTime: 600_000 });
    void client.prefetchQuery({ queryKey: ["ipos", false], queryFn: () => apiGet<{ ipos: unknown[] }>("/api/ipos").then((d) => d.ipos), staleTime: 120_000 });
  }
  // S6 (task #666): a fund, a Learn doc, an IPO and an investor's page wait for one answer before they can draw; it is asked for here too
  const early = earlyAnswer(path, window.location.search);
  if (early) startEarly(early, apiGet(early));
  // Bulk & block deals (/markets/block-bulk-deals since task #751; /news?desk=deals, /ipo?view=deals and /deals lead there): the list and the summary for the filters in the
  // address, under the keys lib/deals.ts uses
  const sp0 = new URLSearchParams(window.location.search);
  if (/^\/(ipo\/?|deals\/?|news\/?|markets\/block-bulk-deals\/?)$/.test(path) && (path.startsWith("/deals") || path.startsWith("/markets/") || (path.startsWith("/news") ? sp0.get("desk") === "deals" : sp0.get("view") === "deals"))) {
    const f = filtersFromParams(new URLSearchParams(window.location.search));
    void client.prefetchQuery({ queryKey: ["deals", listPath(f)], queryFn: () => apiGet(listPath(f)), staleTime: 300_000 });
    if (!f.client) void client.prefetchQuery({ queryKey: ["deals-summary", summaryPath(f)], queryFn: () => apiGet(summaryPath(f)), staleTime: 300_000 });
  }
}

aliasInter();   // task #631 DS3: plain "Inter" is the same variable build as "Inter Variable"
keepServerPage();   // task #758: the server's text for this page, shown if the app cannot load its own data (lib/serverPage)
const home = takeHome();   // task #666: before the server's page is kept or replaced
if (home || textFirst(window.location.pathname)) handOverSplash();   // task #666: this page's text is on screen already, so the logo never comes over it
startVitals();  // task #672: real-visitor page speed, one page load in five, first-party only (lib/vitals.ts)
const draw = () => createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <ErrorBoundary>
      <BrowserRouter basename={import.meta.env.BASE_URL.replace(/\/$/, "")}>
        <AuthProvider>
          <UIProvider>
            <StateSync />
            <VisitCounter />
            <SplashDone />
            <App />
          </UIProvider>
        </AuthProvider>
      </BrowserRouter>
      </ErrorBoundary>
    </QueryClientProvider>
  </StrictMode>,
);
// S6 (task #666): the landing page is drawn once, whole, as soon as its own file is here (landing/r926/early.ts); every other page at once
// Where the server's own home page is on screen already (task #666) there is no hurry: it stays until that file is here, never a loading screen in its place.
if (onLanding()) void (home ? landingReady(undefined, 60_000) : landingReady()).then(draw); else draw();

// Installable app + offline shell (not in demo or development, where a cached build would confuse changes).
if ("serviceWorker" in navigator && import.meta.env.PROD && import.meta.env.VITE_DEMO !== "1") {
  window.addEventListener("load", () => { navigator.serviceWorker.register(`${import.meta.env.BASE_URL}sw.js`).catch(() => undefined); });
}
