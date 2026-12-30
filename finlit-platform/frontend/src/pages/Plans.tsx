// Task #410 (owner, 27 Nov 2026): /plans shows the plans on sale exactly as the landing page does, from the same data (landing/goliveData.js: PLANS,
// COMBINED) through the same table code (landing/golive.js): every plan, price, tool, part and limit, the combined plan, the add-ons and "About these
// plans", with one plan at a time on a phone. Nothing on this page is a copied number. Payments are not live yet, so the buttons say what happens today:
// a visitor creates a free account; a member asks for a plan from the account page and the team switches it on.
import { useEffect } from "react";
import { Link, useNavigate } from "react-router";
import { useAuth } from "../lib/auth";
import { notifyPlan } from "../lib/account";
import { planName } from "../lib/planNames";
import { planOffers, rupees } from "../lib/planOffer";
import { useDocTitle } from "../lib/title";
import { useBilling } from "../lib/billing";
import { SHOW_PRICES } from "../lib/config";
import { GoLiveCompare } from "../landing/GoLiveMarkup";
import { COMBINED, PLANS } from "../landing/goliveData.js";
import { initGoLive } from "../landing/golive";
import "../landing/golive.css";
import "../landing/landing-overrides.css";   // task #553: the pack's plan table and price styles, after the landing CSS
import "../styles/plans410.css";

/** The page's description for search engines and link previews, from the plan data. Exported for tests.
 *  Task #553: it names a price only while the site's one price switch is on (lib/config SHOW_PRICES); `show` is for tests of both states. */
export function plansDescription(show: boolean = SHOW_PRICES): string {
  const paid = planOffers().filter((o) => o.yearly);
  if (!show) return `FinLit plans: Free to start. ${paid.map((o) => o.name).join(", ")} are launching soon; their prices are announced when paid plans launch. Information only, not investment advice.`;
  return `FinLit plans: Free to start. ${paid.map((o) => `${o.name} ${rupees(o.yearly)} a year`).join(", ")}. Prices before GST. Payments are not live yet. Information only, not investment advice.`;
}

/** Task #631 PL2 (UI/UX audit, 9 Dec 2026: "Copy says 'Gold and Platinum open everything' (Gold = 41 of 45 tools) and 'Mutual Fund + ETF and Equity
 *  Portfolio open one area each' (both have tools in all 6 areas). Fix: rewrite the summary from the table data."): the line under the title is
 *  written from the same plan data as the table below it (goliveData PLANS: each plan's name and tool count), so it cannot disagree with it.
 *  Exported for tests. */
export function plansLede(): string {
  const [free, mf, eq, gold, plat] = PLANS.P.map((p, i) => ({ name: p[0], n: PLANS.cnt[i] }));
  const all = PLANS.n;
  return `Free to start, with ${free.n} of ${all} tools. ${mf.name} (${mf.n} tools) and ${eq.name} (${eq.n}) are each built for one kind of investor, `
    + `and the ${COMBINED.head[0]} plan brings the two together. ${gold.name} has ${gold.n} of the ${all} tools; ${plat.name} has ${plat.n === all ? `all ${all}` : `${plat.n}`}.`;
}

export function PlansPage() {
  useDocTitle(SHOW_PRICES ? "Plans and prices" : "Plans", plansDescription());
  const navigate = useNavigate();
  const { user, planKey } = useAuth();
  const { open } = useBilling();
  // the landing page's plan table, filled from the same data; the company check and the recordings are not on this page, so their parts do nothing
  useEffect(() => initGoLive({
    navigate: (to: string) => { void navigate(to); },
    searchIndex: () => Promise.resolve({ rows: [] }),
    quote: () => Promise.resolve(null),
    // task #411: the landing page moved the combined plan into its table; /plans keeps its own layout (five columns, the combined plan's card)
    combinedCard: true,
    // task #553: prices follow the site's one switch (lib/config SHOW_PRICES) here as on the landing page; task #436's pricesLive is gone
    signedIn: !!user,   // task #542 item 15: a member's Free button reads "Go to dashboard"
    notify: notifyPlan,   // task #631 H11: a member's Notify me registers in place
  }), [navigate, user]);
  return (
    <div className="pl410">
      <GoLiveCompare heading={<><h1 className="ui-title ui-title--marketing" id="plans-title">{SHOW_PRICES ? "Plans and prices. " : "Plans. "}<em>Start free.</em></h1>
        <p className="pl410-lede">{plansLede()}</p></>} />
      <section className="sec pl410-now" aria-label="Your plan">
        <div className="wrap">
          {open ? <p><b>Your plan: {planName(planKey)}.</b> <Link to="/account/plan">Choose a plan and pay from your account</Link>. One payment gives you a year, and it does not renew by itself.</p>
            : user
            ? <p><b>Your plan: {planName(planKey)}.</b> Payments are not live yet: <Link to="/account/plan">ask for a plan from your account</Link> and the FinLit team switches it on and confirms by email.</p>
            : <p><b>Start on Free, no card needed.</b> Payments are not live yet: <Link to="/login?mode=signup">create a free account</Link>, then ask for a plan from your account; the FinLit team switches it on and confirms by email.</p>}
          <p className="pl410-fine">{SHOW_PRICES ? "Prices are yearly and before GST; the monthly figure is the yearly price spread over 12 months." : "Plans will be yearly; their prices are announced when paid plans launch."} Features and limits can change. Information only, not investment advice.</p>
        </div>
      </section>
    </div>
  );
}
