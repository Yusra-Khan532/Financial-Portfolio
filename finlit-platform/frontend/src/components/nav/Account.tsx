// Task #553 (HEADER-SPEC "Account menu (members)", Header.dc.html, screenshots 10 and 11b): the member's account pill and its menu, the same on every page.
// The pill: the 30 px avatar initial in a gold ring and a chevron ("Your account: Gold plan"). The menu, 280 px under the pill: "Your account · Gold plan";
// Account and plan, Settings; Page menu (At the side / Top bar only, the choice saved as before); for administrators only an Admins only group (View the
// site as…, System controls: they moved here from the bar, so the bar is the same for admins and members); Sign out.
// Kept beyond the pack, so nothing a member or an admin could reach before is lost: Trading Lab (members with the feature) and Admin console (admins).
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { useAuth, type PlanKey } from "../../lib/auth";
import { DEMO } from "../../lib/demo";
import { hasLab } from "../../lib/lab";
import { planName } from "../../lib/planNames";
import { getAdminView, setAdminView, type AdminView } from "../../lib/adminView";
import { SystemControl } from "../SystemControl";
import { PositionCards } from "./parts";
import { Icon } from "../../lib/icons";
import { PageIcon, PlanIcon } from "./pageIcons";

export const avatarLabel = (plan: PlanKey) => `Your account: ${planName(plan)} plan`;
export const initialOf = (name: string | null | undefined, email: string) => ((name || "").trim() || email || "?")[0].toUpperCase();

const VIEW_KEYS: AdminView[] = ["all", "free", "mfetf", "equity", "combined", "gold", "platinum"];
const viewLabel = (k: AdminView) => (k === "all" ? "Everything" : planName(k));

/** The 30 px avatar: the member's initial in a gold ring. */
export const Avatar = ({ letter }: { letter: string }) => <span className="flh-av" aria-hidden="true"><span>{letter}</span></span>;

/** Admins only: the plan the site is shown as (one setting with the strip under the header, lib/adminView); a change reloads the page. */
export function ViewAs({ rowClass }: { rowClass: string }) {
  const [open, setOpen] = useState(false);
  const view = getAdminView();
  return <div className="flh-va">
    <button type="button" className={rowClass} aria-expanded={open} onClick={() => setOpen((v) => !v)}><PageIcon to="#eye" />View the site as… <span className="flh-va-now">{viewLabel(view)}</span></button>
    {open && <div className="flh-va-l" role="group" aria-label="View the site as">
      {VIEW_KEYS.map((k) => <button key={k} type="button" className="flh-b" aria-pressed={view === k} onClick={() => { setAdminView(k); window.location.reload(); }}>{viewLabel(k)}</button>)}
    </div>}
  </div>;
}

export function AccountMenu() {
  const { user, planKey, isAdmin, features, signOut } = useAuth();
  const nav = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null), menu = useRef<HTMLDivElement>(null);
  const kb = useRef(false);
  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: PointerEvent) => { if (!wrap.current?.contains(e.target as Node)) setOpen(false); };
    addEventListener("keydown", k); addEventListener("pointerdown", away);
    if (kb.current) menu.current?.querySelector<HTMLElement>("a, button")?.focus();
    return () => { removeEventListener("keydown", k); removeEventListener("pointerdown", away); };
  }, [open]);
  useEffect(() => { const c = () => setOpen(false); addEventListener("finlit:hdr-menu-open", c); return () => removeEventListener("finlit:hdr-menu-open", c); }, []);
  if (!user) return null;
  const close = () => setOpen(false);
  const label = avatarLabel(planKey);
  const arrows = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const r = [...(menu.current?.querySelectorAll<HTMLElement>("a, button") ?? [])], i = r.indexOf(document.activeElement as HTMLElement);
    e.preventDefault(); r[(i + (e.key === "ArrowDown" ? 1 : -1) + r.length) % r.length]?.focus();
  };
  return (
    <div className="flh-acct" ref={wrap} onBlur={(e) => { if (open && !wrap.current?.contains(e.relatedTarget as Node) && e.relatedTarget) close(); }}>
      <button ref={btn} type="button" className="flh-b flh-pill-btn" aria-haspopup="true" aria-expanded={open} aria-label={label} title={label}
        onClick={(e) => { kb.current = e.detail === 0; if (!open) dispatchEvent(new Event("finlit:hdr-acct-open")); setOpen((v) => !v); }}>
        <Avatar letter={initialOf(user.name, user.email)} /><Icon name="chevronDown" size={16} className="flh-chev" />
      </button>
      {open && <div ref={menu} className="flh-amenu" role="group" aria-label="Your account" onKeyDown={arrows}>
        <p className="flh-ahead"><b>{(user.name || "").trim() || "Your account"}</b><span><PlanIcon plan={planKey} size={20} />{planName(planKey)}</span></p>
        <Link to="/account/plan" className="flh-ar" onClick={close}><PageIcon to="#account" />Account and plan</Link>
        <Link to="/account/appearance" className="flh-ar" onClick={close}><PageIcon to="#settings" />Settings</Link>
        {hasLab(features) && <Link to="/lab" className="flh-ar" onClick={close}><PageIcon to="/graphs" />Trading Lab</Link>}
        <div className="flh-asec"><PositionCards onPick={close} /></div>
        {isAdmin && <div className="flh-asec flh-admin" role="group" aria-labelledby="flh-admin-t">
          <p className="flh-ak" id="flh-admin-t">Admins only</p>
          <ViewAs rowClass="flh-ar" />
          <SystemControl inline rowClass="flh-ar" />
          <Link to="/console" className="flh-ar" onClick={close}><PageIcon to="/query-builder" />Admin console</Link>
        </div>}
        {!DEMO && <button type="button" className="flh-ar flh-out" onClick={async () => { close(); await signOut(); nav("/"); }}><PageIcon to="#sign-out" />Sign out</button>}
      </div>}
    </div>
  );
}
