import { Suspense, useEffect, useState } from "react";
import { PageLoading } from "./LogoLoader";   // task #624 (MF-04): the page loads inside the side menu, not over the whole screen
import { Outlet, useLocation } from "react-router";
import { AdminDataAlert } from "./AdminDataAlert";
import { useNotices } from "../lib/alerts";
import { isCompanyReport } from "../lib/nav";
import { useMarkShell } from "../lib/shellPresence";
import { SideNav } from "./nav/SideNav";
import { useNavPosition } from "./nav/parts";

/** The menu is on screen from 861px; below it the header's menu button (and on a phone the phone menu, components/header) lists every page. */
export const DESKTOP_Q = "(min-width: 861px)";

/** Every product page sits in this shell. Task #499 (developer file 43, 1 Dec 2026): on a computer the side menu (the default; components/nav/SideNav: the
 *  92px menu with hover flyouts, and All pages) or, for a member who chose "Top bar only", nothing here: the page takes the full width. Task #553: the
 *  one header (components/header) lists every page in its menus, so "Top bar only" no longer adds a row of top-bar links (.nv-topbar); it only hides the side menu.
 *  Before task #499 the shell drew the 280px expandable menu and folded it to an icon rail; All pages replaces the expanded menu, and its phone drawer had no
 *  way to open since the phone app's Menu sheet (25 Nov 2026), which keeps every page by group. */
export function AppShell() {
  useMarkShell();   // task #310 part D: the header knows a page with the menu is on screen
  const { pathname } = useLocation();
  const { pos } = useNavPosition();
  const { unread } = useNotices();
  const [desktop, setDesktop] = useState(() => (typeof matchMedia === "undefined" ? true : matchMedia(DESKTOP_Q).matches));
  useEffect(() => {
    if (typeof matchMedia === "undefined") return;
    const m = matchMedia(DESKTOP_Q), f = () => setDesktop(m.matches);
    m.addEventListener?.("change", f); return () => m.removeEventListener?.("change", f);
  }, []);
  const side = desktop && pos === "side";
  return (
    <div className={"shell nv-shell" + (side ? " is-side" : " is-top")}>
      {side && <SideNav unread={unread} />}
      {/* task #502 (dev pack 44): "co-report" scopes the company report's surface, edge and contrast rules (styles/task502a.css) to
          /stocks/{symbol}; it goes when the member moves to another page, so the still-loaded rules change nothing elsewhere */}
      <div className={"shell-main" + (isCompanyReport(pathname) ? " co-report" : "")}>{!pathname.startsWith("/console") && <AdminDataAlert />}<Suspense fallback={<PageLoading label="Loading the page" route />}><Outlet /></Suspense></div>
    </div>
  );
}
