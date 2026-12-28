// Task #553 (HEADER-SPEC "Phone", 07-design-source/PhoneMenu.dc.html, screenshot 05): the full-screen phone menu, opened from the bottom bar's Menu. Every
// header menu as an expandable section (one open at a time), Plans with its own list (Standard plans, Plans for one need, Choose a plan), the search,
// Ask FinLit AI and Word of the Day, Sign in / Start free or the account, and the theme switch. Kept from the phone menu it replaces, because nothing else
// reaches them on a phone: Help (Raise a Query, Share feedback), the Tools button switch, Desktop site, Sign out, and the admins' two controls.
// The computer's menu button (1120 px and narrower) opens the side menu's own list instead: nav/SideNav.tsx, MenuDrawer.
import { useEffect, useRef, useState } from "react";
import { personName } from "../../lib/personName";
import { Link, useLocation, useNavigate } from "react-router";
import { useAuth } from "../../lib/auth";
import { useUI } from "../../lib/ui";
import { DEMO } from "../../lib/demo";
import { planName } from "../../lib/planNames";
import { HEADER_MENUS, headerHere, type HeaderGroup, type NavItem } from "../../lib/nav";
import { Tags, usePins } from "../nav/Row";
import { PageIcon, PlanIcon, SectionPic } from "../nav/pageIcons";
import { DASHBOARD } from "../../lib/nav";
import { PAGES } from "../../lib/navMenu";
import { useNotices } from "../../lib/alerts";
import { desktopSiteOn, setDesktopSite } from "../../lib/mobileNav";
import { OPEN_AI } from "../assistantEvents";
import { OPEN_WOD } from "../WordOfDay";
import { HelpActions } from "../PageFeedback";
import { SystemControl } from "../SystemControl";
import { Avatar, ViewAs, initialOf } from "../nav/Account";
import { HIcon, ModelMark } from "./icons";
import { chooseRows, usePlans } from "./Menus";
import { useMenuReader, useSearchAction } from "./shared";
import { capFirst } from "../../lib/dots";
import { useBackClose } from "../../lib/backClose";
import { LOCKUP_DARK, LOCKUP_LIGHT, lockupWidth } from "../brandLogo";

export const OPEN_PHONE_MENU = "finlit:open-phone-menu";
const TOOLS_KEY = "finlit.tools.button";
const readFab = () => { try { const v = localStorage.getItem(TOOLS_KEY); return v == null ? true : JSON.parse(v) !== false; } catch { return true; } };

// task #660 (GS-3): in the phone menu a link takes the menu's own history entry (`replace`), so Back from the new page goes to the page before
const AlertTags = ({ it }: { it: NavItem }) => <Tags it={it} count={useNotices().unread} />;   // the Alerts row alone asks for the count, a member's only
function Row({ it, here, onPick, replace }: { it: NavItem; here: string | null; onPick: () => void; replace?: boolean }) {
  const { member } = useMenuReader();
  const cur = here === it.to && it.label !== "Mutual Fund Score";
  return <Link to={it.to} replace={replace} className={"flh-pmi" + (cur ? " is-cur" : "")} aria-current={cur ? "page" : undefined} onClick={onPick}>
    <PageIcon to={it.to} label={it.label} /><span>{it.label}</span>{it.model && <ModelMark />}<span className="nv-tags">{member && it.to === "/alerts" ? <AlertTags it={it} /> : <Tags it={it} />}</span>
  </Link>;
}

function Groups({ groups, titles, here, onPick, replace }: { groups: HeaderGroup[]; titles: boolean; here: string | null; onPick: () => void; replace?: boolean }) {
  const { shown } = useMenuReader();
  return <div className="flh-pms-b">{groups.map((g, gi) => {
    const items = g.items.filter((it) => shown(it) && !it.action);   // Raise a Query sits in the list at the foot; the side menu is a computer's
    if (!items.length) return null;
    return <div key={gi} className={"flh-pmg" + (g.highlight ? " is-hl" : "")}>
      {titles && g.title && <p className="flh-gt">{g.title}{g.badge && <span className="flh-move">{g.badge}</span>}</p>}
      {items.map((it) => <Row key={it.label} it={it} here={here} onPick={onPick} replace={replace} />)}
    </div>;
  })}</div>;
}

function PlansList({ here, onPick, replace }: { here: string | null; onPick: () => void; replace?: boolean }) {
  const info = usePlans(true);
  const { myPlan } = useMenuReader();
  const plan = (key: string, name: string) => <Link key={key} to="/plans" replace={replace} className={"flh-pmi" + (myPlan === key ? " is-mine" : "")} onClick={onPick}>
    <PlanIcon plan={key} /><span>{name}</span>{myPlan === key && <span className="nv-tags"><em className="nv-t is-new">Your plan</em></span>}</Link>;
  return <div className="flh-pms-b">
    <div className="flh-pmg"><p className="flh-gt">Full plans</p>{info ? info.standard.map((r) => plan(r.key, r.name)) : <span className="flh-wait">Loading the plans…</span>}</div>
    <div className="flh-pmg"><p className="flh-gt">Plans for one need</p>{info ? info.oneNeed.map((r) => plan(r.key, r.name)) : null}</div>
    <div className="flh-pmg"><p className="flh-gt">Choose a plan</p>{chooseRows(info).map((c) => <Row key={c.label} it={c} here={here === "/plans" && c.label !== "Compare all plans" ? null : here} onPick={onPick} replace={replace} />)}</div>
  </div>;
}

/** The sections: one open at a time; the one that holds the page you are on is open when the menu opens, so you see where you are. */
const PIC: Record<string, string> = { mine: "mine", research: "find", markets: "markets", news: "news", funds: "funds", plans: "plans", more: "more" };
export function MenuSections({ onPick, replace }: { onPick: () => void; replace?: boolean }) {
  const { pathname } = useLocation();
  const at = headerHere(pathname), here = at?.to ?? null;
  const [exp, setExp] = useState<string | null>(at?.menu ?? null);
  return <>{HEADER_MENUS.map((m) => {
    const open = exp === m.id, groups = m.cols.flat(), id = "flh-pms-" + m.id;
    return <div key={m.id} className="flh-pms">
      <button type="button" className={"flh-b flh-pms-h" + (at?.menu === m.id ? " is-here" : "")} aria-expanded={open} aria-controls={id} onClick={() => setExp(open ? null : m.id)}>
        <SectionPic id={PIC[m.id]} />{m.label}<HIcon name="chevron" size={16} className="flh-chev" />
      </button>
      {open && <div id={id}>{m.plans ? <PlansList here={here} onPick={onPick} replace={replace} /> : <Groups groups={groups} titles={groups.length > 1} here={here} onPick={onPick} replace={replace} />}
</div>}
    </div>;
  })}</>;
}

export function PhoneMenu() {
  const [open, setOpen] = useState(false);
  const { user, ready, isAdmin, planKey, signOut } = useAuth();
  const { theme, toggleTheme } = useUI();
  const nav = useNavigate();
  const { pathname } = useLocation();
  const search = useSearchAction();
  const box = useRef<HTMLDivElement>(null), back = useRef<HTMLElement | null>(null);
  const [fab, setFab] = useState(readFab);
  const { pins } = usePins();
  const pinned = pins.map((to) => (to === DASHBOARD.to ? DASHBOARD : PAGES.find((p) => p.to === to))).filter((x): x is NavItem => !!x);
  useEffect(() => {
    const o = () => setOpen((v) => { if (!v) back.current = document.activeElement as HTMLElement | null; return !v; });
    addEventListener(OPEN_PHONE_MENU, o); return () => removeEventListener(OPEN_PHONE_MENU, o);
  }, []);
  useEffect(() => { setOpen(false); }, [pathname]);
  useBackClose(open, () => setOpen(false));   // task #660 (GS-3): the phone's Back closes the menu instead of leaving the page
  useEffect(() => {
    if (!open) return;
    const root = document.documentElement, was = root.style.overflow;
    root.style.overflow = "hidden";
    box.current?.querySelector<HTMLElement>(".flh-pm-x")?.focus();
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    addEventListener("keydown", k);
    return () => { root.style.overflow = was; removeEventListener("keydown", k); back.current?.focus?.(); };
  }, [open]);
  if (!open) return null;
  const close = () => setOpen(false);
  const then = (f: () => void) => () => { close(); setTimeout(f, 0); };
  const dark = theme === "dark";
  const flipFab = () => { const v = !fab; setFab(v); try { localStorage.setItem(TOOLS_KEY, JSON.stringify(v)); } catch { /* private window */ } dispatchEvent(new Event("finlit:tools-button")); };
  return (
    <div ref={box} className="flh-pm" role="dialog" aria-modal="true" aria-label="Menu">
      <div className="flh-pm-h">
        <Link to="/" replace className="flh-pm-logo" aria-label="FinLit Ventures home" onClick={close}><img data-lockup="light" src={LOCKUP_LIGHT} alt="" width={lockupWidth(32)} height={32} /><img data-lockup="dark" src={LOCKUP_DARK} alt="" width={lockupWidth(32)} height={32} /></Link>
        <button type="button" className="flh-b flh-tile flh-pm-x" onClick={close} aria-label="Close the menu"><HIcon name="close" size={20} /></button>
      </div>
      <div className="flh-pm-s">
        <button type="button" className="flh-b flh-pm-search" onClick={then(search)}><HIcon name="lens" size={16} />Search stocks, funds, indices</button>
      </div>
      <nav aria-label="Site" className="flh-pm-nav">
        {pinned.length > 0 && <div className="flh-pms-b is-pins"><div className="flh-pmg"><p className="flh-gt">Pinned</p>{pinned.map((it) => <Row key={it.to} it={it} here={null} onPick={close} replace />)}</div></div>}
        <MenuSections onPick={close} replace /></nav>
      <div className="flh-pm-foot">
        {user && <Link to="/account/plan" replace className="flh-pm-acct" onClick={close}><Avatar letter={initialOf(user.name, user.email)} />
          <span><b>{personName(user.name) || "Your account"}</b><small>{capFirst(planName(planKey))} plan · Account and settings</small></span></Link>}
        <div className="flh-pm-list" role="group" aria-label="Help and settings">
          <button type="button" className="flh-b flh-pm-row" onClick={then(() => dispatchEvent(new Event(OPEN_AI)))} aria-haspopup="dialog"><PageIcon to="#spark" />Ask FinLit AI</button>
          <button type="button" className="flh-b flh-pm-row" onClick={then(() => dispatchEvent(new Event(OPEN_WOD)))} aria-haspopup="dialog"><PageIcon to="#word" />Word of the Day</button>
          <HelpActions className="flh-b flh-pm-row" onPick={close} icons={[<PageIcon key="q" to="#raise-a-query" />, <PageIcon key="f" to="/feedback" />]} />
          <button type="button" className="flh-b flh-pm-row" role="switch" aria-checked={dark} onClick={toggleTheme}><PageIcon to={dark ? "#sun" : "#moon"} />Dark theme<span className="flh-sw" aria-hidden="true" /></button>
          <button type="button" className="flh-b flh-pm-row" role="switch" aria-checked={fab} onClick={flipFab}><PageIcon to="#tools" />Tools button<span className="flh-sw" aria-hidden="true" /></button>
          <button type="button" className="flh-b flh-pm-row" onClick={() => { close(); setDesktopSite(!desktopSiteOn()); }}><PageIcon to="#monitor" />{desktopSiteOn() ? "Mobile site" : "Desktop site"}</button>
          {isAdmin && <><ViewAs rowClass="flh-b flh-pm-row" /><SystemControl inline rowClass="flh-b flh-pm-row" /></>}
          {user && !DEMO && <button type="button" className="flh-b flh-pm-row" onClick={async () => { close(); await signOut(); nav("/"); }}><PageIcon to="#sign-out" />Sign out</button>}
        </div>
        <p className="flh-pm-fine">Information only, not investment advice. FinLit describes companies and markets; it does not recommend.</p>
      </div>
      {!user && (ready || DEMO) && <div className="flh-pm-join">
        <Link to="/login" replace className="flh-pm-in" onClick={close}>Sign in</Link>
        <Link to="/login?mode=signup" replace className="flh-pm-free" onClick={close}>Start free</Link>
      </div>}
    </div>
  );
}
