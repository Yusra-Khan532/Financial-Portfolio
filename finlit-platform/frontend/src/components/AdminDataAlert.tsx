import { Link } from "react-router";
import { useAuthMaybe } from "../lib/auth";
import { bannerLines, useJobsStatus } from "../lib/jobsStatus";

/** Task #928 (the owner, 24 Dec 2026: "make it alert on admin and everywhere because data is not updated"): for administrators only, a red strip on
 *  every page while the background jobs or the data need attention, with the most serious line and a link to Console > Data health. Members never
 *  see it and never ask for the status (the query is off unless the signed-in account is an administrator). Nothing is shown while all is well. */
export function AdminDataAlert({ onOpen }: { onOpen?: () => void }) {
  const auth = useAuthMaybe();
  return auth?.isAdmin ? <AdminStrip onOpen={onOpen} /> : null;   // members (and pages rendered outside the sign-in provider) never ask for the status
}

function AdminStrip({ onOpen }: { onOpen?: () => void }) {
  const q = useJobsStatus(true);
  if (!q.data) return null;
  const bad = bannerLines(q.data).filter((l) => l.level === "bad");
  if (!bad.length) return null;
  const more = bad.length - 1;
  return (
    <div role="alert" data-testid="admin-data-alert"
      style={{ margin: "8px 12px 0", padding: "8px 12px", borderRadius: "var(--r-ctl, 8px)", border: "1px solid var(--loss)", background: "color-mix(in srgb, var(--loss) 9%, transparent)", fontSize: "var(--fs-13, 13px)", lineHeight: 1.45 }}>
      <b>Data needs attention ({bad.length} problem{bad.length === 1 ? "" : "s"}, admins only):</b> {bad[0].text}{more > 0 ? ` And ${more} more.` : ""}{" "}
      {onOpen
        ? <button type="button" className="linkish" onClick={onOpen} style={{ fontWeight: 600 }}>Open Data health</button>
        : <Link to="/console?tab=data" style={{ fontWeight: 600 }}>Open Data health</Link>}
    </div>
  );
}
