// Discover (task #241: its own page under Find stocks; task #260: one real path per view; task #715: the Discover page pack of 13 Dec 2026).
// Task #715 replaces the presentation: the page shell, Themes, What changed and Sectors live in components/discover/v715/ (styles/discover715.css);
// All companies and Earnings calls in components/discover/v715b/. The data stays in discovery/model.ts (useDiscover) and discovery/ctx.tsx; the theme,
// filing-group, sector, industry and call-topic pages (/discover/themes/<slug> …) keep their layout (discovery/Views.tsx, Sources.tsx).
// Describes what companies say and file; never a pick. Information only, not investment advice.
import { Navigate, useLocation } from "react-router";
import { useDocTitle } from "../lib/title";
import { DiscoverProvider } from "../discovery/ctx";
import { RotDate } from "../discovery/Info";
import { BASE, fmtDate, legacyPath, useDiscover } from "../discovery/model";
import { DiscoverShell } from "../components/discover/v715/Shell";
import "../styles/sectors-pack.css";
import "../styles/screeners243.css";
import "../discovery/discover.css";

/** /discovery (task #241's address) and its hash routes open the same page on /discover. */
export function DiscoveryRedirect() {
  const { hash, search } = useLocation();
  return <Navigate to={legacyPath(hash) + search} replace />;
}

export function DiscoveryPage() {
  useDocTitle("Discover", "Companies grouped by what they are building: the themes their own investor presentations talk about (AI, defence, solar, batteries, data centres, EVs and more), with the stage, recent filings, NSE sectors and industries, Sector Rotation, Sector Pulse and FinLit's readings. Information only, not advice.");
  const d = useDiscover();
  return <DiscoverProvider d={d}><RotDate.Provider value={d.rotLabel ?? (fmtDate(d.rotDate) || "the latest week")}><DiscoverShell /></RotDate.Provider></DiscoverProvider>;
}
export { BASE };
