// Task #553 (HEADER-SPEC "Bottom bar", Main.dc.html's phone shell, screenshots 03 and 04): on a phone (760 px and narrower) a bar fixed at the bottom of
// every page: Home · Research · Markets · Portfolio · Menu (it was Home · Markets · Discover · Portfolio · Menu). The tab of the current page's section is
// lit (gold, weight 600, aria-current); Menu opens the full-screen phone menu. It has env(safe-area-inset-bottom) padding, and the page gets the same room
// at its foot (styles/flh.css), so nothing is hidden behind it.
import { Link, useLocation } from "react-router";
import { headerHere } from "../../lib/nav";
import { HIcon } from "./icons";
import { OPEN_PHONE_MENU } from "./PhoneMenu";
import { useAuthMaybe } from "../../lib/auth";

export const TABS: { id: string; label: string; to: string; icon: string }[] = [
  { id: "home", label: "Home", to: "/", icon: "home" },
  { id: "research", label: "Research", to: "/research", icon: "search" },
  { id: "markets", label: "Markets", to: "/markets", icon: "activity" },
  { id: "mine", label: "Portfolio", to: "/dashboard", icon: "wallet" },
];

/** The lit tab: Home on the landing page; otherwise the tab of the header menu that holds the page (Dashboard is My portfolio's, so Portfolio). */
export const tabOf = (path: string): string | null => (path === "/" ? "home" : TABS.find((t) => t.id === headerHere(path)?.menu)?.id ?? null);

/** Task #660 (37-g4): signed out, Portfolio opens the sign-in with a short preview of what Portfolio shows, straight away (it went to /dashboard, waited on
 *  a 3-6 s loader, then landed on the plain sign-in). */
export const PORTFOLIO_SIGNIN = "/login?next=%2Fdashboard&for=portfolio";

export function BottomBar() {
  const { pathname } = useLocation();
  const on = tabOf(pathname);
  const auth = useAuthMaybe();
  const out = !!auth?.ready && !auth.user;
  return (
    <nav className="flh-bb" aria-label="Quick links">
      {TABS.map((t) => <Link key={t.id} to={t.id === "mine" && out ? PORTFOLIO_SIGNIN : t.to} className="flh-bbt" aria-current={on === t.id ? "page" : undefined}><HIcon name={t.icon} size={20} />{t.label}</Link>)}
      <button type="button" className="flh-b flh-bbt" onClick={() => dispatchEvent(new Event(OPEN_PHONE_MENU))} aria-haspopup="dialog"><HIcon name="burger" size={20} />Menu</button>
    </nav>
  );
}
