// Task #957: who sees /my-investments/report. A member the report is open to (lib/myReport.ts) with a portfolio plan sees the report; on the free plan, what
// the report covers on each plan. A visitor signs in first and comes back here. Everyone else goes to All my investments.
import { Navigate } from "react-router";
import { PageLoading } from "../components/LogoLoader";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { MY_REPORT_PATH, useMyReport } from "../lib/myReport";
import { PLAN_FOR_FUND_PORTFOLIO, PLAN_FOR_PORTFOLIO } from "../lib/planGates";
import { lazyPage as lazy } from "../lib/resilience";
import { useUI } from "../lib/ui";

const Report = lazy(() => import("./MyReport").then((m) => ({ default: m.MyReport })));

export function ReportRoute() {
  const { ready, user } = useAuth(), open = useMyReport(), { has } = useUI();
  if (!DEMO && !ready) return <PageLoading />;
  if (!DEMO && !user) return <Navigate to={`/login?next=${encodeURIComponent(MY_REPORT_PATH)}`} replace />;
  if (DEMO || !open) return <Navigate to="/my-investments" replace />;
  return <Report locked={!has(PLAN_FOR_PORTFOLIO) && !has(PLAN_FOR_FUND_PORTFOLIO)} />;
}
