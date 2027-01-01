// Task #929: which page answers /my-investments, /holdings, /mf-portfolio and /etf-portfolio. The four new pages are switched together: setting NEW_PAGES
// to false brings the four earlier pages back, with nothing else to change (both read and save the same lists). A visitor, a member whose plan does not
// include a page, and the demo keep the earlier page, which shows what the plan would add.
import { lazyPage as lazy } from "../lib/resilience";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { useUI } from "../lib/ui";
import { PageLoading } from "../components/LogoLoader";
import { PLAN_FOR_ALL_INVESTMENTS, PLAN_FOR_FUND_PORTFOLIO, PLAN_FOR_PORTFOLIO } from "../lib/planGates";
import type { PageKey } from "./types";

export const NEW_PAGES = true;

const Pages = lazy(() => import("./PortfolioPages").then((m) => ({ default: m.PortfolioPages })));
const EARLIER = {
  all: lazy(() => import("../pages/MyInvestments").then((m) => ({ default: m.MyInvestmentsPage }))),
  equity: lazy(() => import("../pages/Holdings").then((m) => ({ default: m.HoldingsPage }))),
  mf: lazy(() => import("../pages/MfPortfolio").then((m) => ({ default: m.MfPortfolioPage }))),
  etf: lazy(() => import("../pages/EtfPortfolio").then((m) => ({ default: m.EtfPortfolioPage }))),
};
const GATE = { all: PLAN_FOR_ALL_INVESTMENTS, equity: PLAN_FOR_PORTFOLIO, mf: PLAN_FOR_FUND_PORTFOLIO, etf: PLAN_FOR_FUND_PORTFOLIO } as const;

export function PortfolioRoute({ page }: { page: PageKey }) {
  const { ready, user } = useAuth(), { has } = useUI(), Earlier = EARLIER[page];
  if (NEW_PAGES && !DEMO && !ready) return <PageLoading />;
  return NEW_PAGES && !DEMO && user && has(GATE[page]) ? <Pages key={page} page={page} /> : <Earlier />;
}
