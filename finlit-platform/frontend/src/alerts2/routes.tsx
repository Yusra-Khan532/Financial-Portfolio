// Task #958: what /alerts and /alerts/sent show. While the switch alerts_v2 is off (the default) /alerts is today's page and /alerts/sent is a page
// that is not there, as today. A visitor who opens the address of a WhatsApp message signs in first.
import { Navigate } from "react-router";
import { PageLoading } from "../components/LogoLoader";
import { useAuth } from "../lib/auth";
import { DEMO } from "../lib/demo";
import { lazyPage as lazy } from "../lib/resilience";
import { NotFound } from "../pages/Legal";
import { useAlertsV2 } from "./open";

const Today = lazy(() => import("../pages/Alerts").then((m) => ({ default: m.AlertsPage })));
const New = lazy(() => import("./AlertsPage").then((m) => ({ default: m.AlertsPageV2 })));
const Sent = lazy(() => import("./SentPage").then((m) => ({ default: m.SentPage })));

export const AlertsRoute = () => (useAlertsV2() ? <New /> : <Today />);

export function SentAlertsRoute() {
  const { ready, user } = useAuth(), open = useAlertsV2();
  if (!DEMO && !ready) return <PageLoading />;
  return open ? <Sent /> : !DEMO && !user ? <Navigate to={`/login?next=${encodeURIComponent("/alerts/sent" + window.location.search)}`} replace /> : <NotFound />;
}
