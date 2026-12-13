// A page whose address moved for good (task #665 part 5: /dcf is now /dcf-calculator). In the app the old address opens the new one with its query
// string and hash kept, so an old link such as /dcf?sym=TCS&load=1 still loads the company. The server answers the old address with a 301
// (backend seo.KEEP_QUERY), so a crawler or a fresh load never sees this.
import { Navigate, useLocation } from "react-router";

export function MovedTo({ to }: { to: string }) {
  const { search, hash } = useLocation();
  return <Navigate to={`${to}${search}${hash}`} replace />;
}
