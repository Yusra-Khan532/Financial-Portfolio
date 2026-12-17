// The old Latest results address. Task #330 made Latest results the Companies view of the one Results page, and task #710 rebuilt that view
// (components/results/v710/Companies.tsx). This file only sends the old address on, with its view and every other query parameter (filters, industry,
// quarter, dates): /results/quarter → /results?view=companies, /results/quarter?view=industries → /results?view=industries.
import { Navigate, useSearchParams } from "react-router";

export function QuarterResultsPage() {
  const [sp] = useSearchParams();
  const n = new URLSearchParams(sp);
  n.set("view", sp.get("view") === "industries" ? "industries" : "companies");
  return <Navigate to={`/results?${n.toString()}`} replace />;
}
