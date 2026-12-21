// Task #553 (HEADER-SPEC "Phone", 07-design-source/PhoneMenu.dc.html, screenshot 05): the full-screen phone menu, opened from the bottom bar's Menu. Every
// header menu as an expandable section (one open at a time), Plans with its own list (Standard plans, Plans for one need, Choose a plan), the search,
// Ask FinLit AI and Word of the Day, Sign in / Start free or the account, and the theme switch. Kept from the phone menu it replaces, because nothing else
// reaches them on a phone: Help (Raise a Query, Share feedback), the Tools button switch, Desktop site, Sign out, and the admins' two controls.
// The same sections, without the bar's buttons, are the computer's folded menu (the menu button at 1265 px and narrower): `variant="panel"`.
import { useEffect, useRef, useState } from "react";
import { personName } from "../../lib/personName";
import { Link, useLocation, useNavigate } from "react-router";
import { useAuth } from "../../lib/auth";
import { useUI } from "../../lib/ui";
import { DEMO } from "../../lib/demo";
import { planName } from "../../lib/planNames";
import { HEADER_MENUS, headerHere, isNew, type HeaderGroup, type NavItem } from "../../lib/nav";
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
function Row({ it, here, onPick, replace }: { it: NavItem; here: string | null; onPick: () => void; replace?: boolean }) {
  const { lockPill } = useMenuReader();
  const cur = here === it.to && it.label !== "Mutual Fund Score";
  return <Link to={it.to} replace={replace} className={"flh-pmi" + (cur ? " is-cur" : "")} aria-current={cur ? "page" : undefined} onClick={onPick}>
    {it.label}{it.model && <ModelMark />}{it.gold && lockPill && <span className="flh-pill flh-pill-gold">GOLD</span>}{isNew(it) && <span className="flh-pill flh-pill-new">NEW</span>}
  </Link>;
}

function Groups({ groups, titles, here, onPick, replace }: { groups: HeaderGroup[]; titles: boolean; here: string | null; onPick: () => void; replace?: boolean }) {
  const { shown } = useMenuReader();
  return <div className="flh-pms-b">{groups.map((g, gi) => {
    const items = g.items.filter(shown);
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
    <span className="flh-dot" data-plan={key} aria-hidden="true" />{name}{myPlan === key && <span className="flh-pill flh-pill-new">YOUR PLAN</span>}</Link>;
  return <div className="flh-pms-b">
    <div className="flh-pmg"><p className="flh-gt">Standard plans</p>{info ? info.standard.map((r) => plan(r.key, r.name)) : <span className="flh-wait">Loading the plans…</span>}</div>
    <div className="flh-pmg"><p className="flh-gt">Plans for one need</p>{info ? info.oneNeed.map((r) => plan(r.key, r.name)) : null}</div>
    <div className="flh-pmg"><p className="flh-gt">Choose a plan</p>{chooseRows(info).map((c) => <Row key={c.label} it={c} here={here === "/plans" && c.label !== "Compare all plans" ? null : here} onPick={onPick} replace={replace} />)}</div>
  </div>;
}

/** The sections: one open at a time (PhoneMenu.dc.html), all closed when the menu opens. */
export function MenuSections({ onPick, replace }: { onPick: () => void; replace?: boolean }) {
  const { pathname } = useLocation();
  const here = headerHere(pathname)?.to ?? null;
  const [exp, setExp] = useState<string | null>(null);
  return <>{HEADER_MENUS.map((m) => {
    const open = exp === m.id, groups = m.cols.flat(), id = "flh-pms-" + m.id;
    return <div key={m.id} className="flh-pms">
      <button type="button" className="flh-b flh-pms-h" aria-expanded={open} aria-controls={id} onClick={() => setExp(open ? null : m.id)}>
        {m.label}<HIcon name="chevron" size={16} className="flh-chev" />
      </button>
      {open && <div id={id}>{m.plans ? <PlansList here={here} onPick={onPick} replace={replace} /> : <Groups groups={groups} titles={groups.length >= 3} here={here} onPick={onPick} replace={replace} />}</div>}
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
        <button type="button" className="flh-b flh-pm-search" onClick={then(search)} aria-label="Search companies, funds and indices"><HIcon name="lens" size={16} />Search companies, funds, indices</button>
      </div>
      <nav aria-label="Site" className="flh-pm-nav"><MenuSections onPick={close} replace /></nav>
      <div className="flh-pm-foot">
        <div className="flh-pm-two">
          <button type="button" className="flh-b flh-pm-ai" onClick={then(() => dispatchEvent(new Event(OPEN_AI)))} aria-haspopup="dialog"><HIcon name="spark4" size={16} />Ask FinLit AI</button>
          <button type="button" className="flh-b flh-pm-wod" onClick={then(() => dispatchEvent(new Event(OPEN_WOD)))} aria-haspopup="dialog"><HIcon name="book" size={16} />Word of the Day</button>
        </div>
        {user ? <Link to="/account/plan" replace className="flh-pm-acct" onClick={close}><Avatar letter={initialOf(user.name, user.email)} />
          <span><b>{personName(user.name) || "Your account"}</b><small>Your account · {capFirst(planName(planKey))} plan</small></span></Link>
          : (ready || DEMO) && <div className="flh-pm-two">
            <Link to="/login" replace className="flh-pm-in" onClick={close}>Sign in</Link>
            <Link to="/login?mode=signup" replace className="flh-pm-free" onClick={close}>Start free</Link>
          </div>}
        <button type="button" className="flh-b flh-pm-row" role="switch" aria-checked={dark} onClick={toggleTheme}>
          <HIcon name={dark ? "sun" : "moon"} size={16} />Dark theme<span className="flh-sw" aria-hidden="true" /></button>
        <div className="flh-pm-more" role="group" aria-label="Help and settings">
          <HelpActions className="flh-b flh-pm-row" onPick={close} />
          <button type="button" className="flh-b flh-pm-row" role="switch" aria-checked={fab} onClick={flipFab}>Tools button<span className="flh-sw" aria-hidden="true" /></button>
          <button type="button" className="flh-b flh-pm-row" onClick={() => { close(); setDesktopSite(!desktopSiteOn()); }}>{desktopSiteOn() ? "Mobile site" : "Desktop site"}</button>
          {isAdmin && <><ViewAs rowClass="flh-b flh-pm-row" /><SystemControl inline rowClass="flh-b flh-pm-row" /></>}
          {user && !DEMO && <button type="button" className="flh-b flh-pm-row" onClick={async () => { close(); await signOut(); nav("/"); }}>Sign out</button>}
        </div>
        <p className="flh-pm-fine">Information only, not investment advice. FinLit describes companies and markets; it does not recommend.</p>
      </div>
    </div>
  );
}
