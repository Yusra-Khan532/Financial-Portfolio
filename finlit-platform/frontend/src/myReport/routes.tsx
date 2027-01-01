// Task #957: who sees /my-investments/report. A member the report is open to (lib/myReport.ts) with a portfolio plan sees the report; on the free plan, what
// the report covers on each plan. Everyone else goes to All my investments, which says what that page adds or asks for a sign-in.
import { Navigate } from "react-router";
import { PageLoading } from "../components/LogoLoader";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { useMyReport } from "../lib/myReport";
import { PLAN_FOR_FUND_PORTFOLIO, PLAN_FOR_PORTFOLIO } from "../lib/planGates";
import { lazyPage as lazy } from "../lib/resilience";
import { useUI } from "../lib/ui";

const Report = lazy(() => import("./MyReport").then((m) => ({ default: m.MyReport })));

export function ReportRoute() {
  const { ready } = useAuth(), open = useMyReport(), { has } = useUI();
  if (!DEMO && !ready) return <PageLoading />;
  if (DEMO || !open) return <Navigate to="/my-investments" replace />;
  return <Report locked={!has(PLAN_FOR_PORTFOLIO) && !has(PLAN_FOR_FUND_PORTFOLIO)} />;
}
