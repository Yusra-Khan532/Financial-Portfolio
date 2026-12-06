// Task #553: the small pieces the header, its menus, the phone menu and the bottom bar share.
import { useEffect, useState } from "react";
import { useLocation } from "react-router";
import { useAuth } from "../../lib/auth";
import { blogLinkShown, useBlogLive } from "../../lib/blogLive";
import { useIsGold } from "../../lib/planGate";
import { offeredTo, type NavItem } from "../../lib/nav";
import { usePlanLocked } from "../Gate";
import { openSearch } from "../nav/parts";

/** The phone header, bottom bar and full-screen menu: 760 px and narrower (HEADER-SPEC "Phone"). */
export const PHONE_Q = "(max-width: 760px)";
/** At 1265 px and narrower the seven menus fold into the menu button (HEADER-SPEC "Computer"). */
export const FOLD_Q = "(max-width: 1265px)";

export function useMedia(q: string): boolean {
  const [v, setV] = useState(() => typeof matchMedia === "function" && matchMedia(q).matches);
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const m = matchMedia(q), f = () => setV(m.matches);
    f(); m.addEventListener?.("change", f);
    return () => m.removeEventListener?.("change", f);
  }, [q]);
  return v;
}

/** What the menus show for this reader: the Gold lock pill only for visitors and Free members whose plan does not open the page (HEADER-SPEC "Badges",
 *  standing rule S4), the member's own plan (YOUR PLAN), and which rows are listed (Insights & blog once a post is live, task #542 item 4). */
export function useMenuReader() {
  const { user, planKey } = useAuth();
  const locked = usePlanLocked("gold");
  const gold = useIsGold();
  const blog = useBlogLive();
  const lockPill = locked && (!user || planKey === "free");
  const shown = (it: NavItem) => offeredTo(gold)(it) && blogLinkShown(blog)(it);
  return { lockPill, myPlan: user ? planKey : null, shown, member: !!user };
}

/** The header's search (HEADER-SPEC "Behaviour of the buttons"): on the landing page it focuses the hero's company search; elsewhere it opens the search. */
export function useSearchAction(): () => void {
  const { pathname } = useLocation();
  return () => {
    const hero = pathname === "/" ? document.getElementById("lp-co-in") as HTMLInputElement | null : null;
    if (hero && hero.getClientRects().length) {
      const still = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
      hero.scrollIntoView({ block: "center", behavior: still ? "auto" : "smooth" });
      hero.focus({ preventScroll: true });
      return;
    }
    openSearch("all");
  };
}

/** Is this a Mac (the search's key hint reads ⌘K there, Ctrl K elsewhere)? */
export const isMac = () => typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
