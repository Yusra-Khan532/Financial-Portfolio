// Task #499 (developer file 43, Part J): the avatar shows the member's plan through its finish (six looks; the plan name is never written in the header,
// only in its aria-label and the account menu), and the account menu: the name, plan and chip; Upgrade your plan (Free) or Compare plans (paid plans below
// Platinum); the menu position; for administrators only, "View as a member" (one setting with the header's View switch); then the links and Sign out.
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { useAuth, type PlanKey } from "../../lib/auth";
import { DEMO } from "../../lib/demo";
import { hasLab } from "../../lib/lab";
import { planName } from "../../lib/planNames";
import { getAdminView, setAdminView, type AdminView } from "../../lib/adminView";
import { panel } from "../../lib/pageFeedback";
import { UI_ICON } from "../../lib/navMenu";
import { PositionCards, Svg } from "./parts";

/** The badge icon of each plan (reference/plan-avatar.html); solid icons are filled. */
const BADGE: Record<Exclude<PlanKey, "free">, { d: string; solid: boolean }> = {
  mfetf: { d: "M11 4a8 8 0 1 0 9 9h-9z M14 2.5a7.5 7.5 0 0 1 7.5 7.5H14z", solid: true },
  equity: { d: "M3.5 17.5l5.5-6 4 3.5 7.5-9", solid: false },
  combined: { d: "M12 5v14 M5 12h14", solid: false },
  gold: { d: "M12 2.5l2.9 6.2 6.6.7-5 4.5 1.4 6.6L12 17.2l-5.9 3.3 1.4-6.6-5-4.5 6.6-.7z", solid: true },
  platinum: { d: "M6 3h12l4 6-10 12L2 9z", solid: true },
};
/** The plan chip's short word (pack Part J). */
export const CHIP: Record<PlanKey, string> = { free: "FREE", mfetf: "MF + ETF", equity: "EQUITY", combined: "COMBINED", gold: "GOLD", platinum: "PLATINUM" };
const VIEW_LABEL: Record<PlanKey, string> = { free: "Free", mfetf: "MF + ETF", equity: "Equity", combined: "Combined", gold: "Gold", platinum: "Platinum" };
const VIEW_KEYS: PlanKey[] = ["free", "mfetf", "equity", "combined", "gold", "platinum"];

export const avatarLabel = (plan: PlanKey) => `Your account: ${planName(plan)} plan`;
const initial = (name: string | null | undefined, email: string) => ((name || "").trim() || email || "?")[0].toUpperCase();

/** The avatar (40px by default): ring, face and letter, and the plan's badge. */
export function PlanAvatar({ plan, letter, size = 40 }: { plan: PlanKey; letter: string; size?: number }) {
  const b = plan === "free" ? null : BADGE[plan];
  return <span className="nv-av" data-plan={plan} style={size !== 40 ? { "--av": size + "px" } as React.CSSProperties : undefined} aria-hidden="true">
    <span className="nv-av-ring"><span className="nv-av-face">{letter}</span></span>
    {b && <span className="nv-av-badge"><svg viewBox="0 0 24 24" className={b.solid ? "is-solid" : "is-line"}><path d={b.d} /></svg></span>}
  </span>;
}
export const PlanChip = ({ plan }: { plan: PlanKey }) => <span className="nv-chip" data-plan={plan}>{CHIP[plan]}</span>;

/** The header's Upgrade button, for Free members only (decided by Pranjal on 1 Dec): an outline button that opens Plans & pricing; an icon with a tooltip
 *  where the search needs the room. */
export function UpgradeButton({ label }: { label: boolean }) {
  return <Link to="/plans" className={"nv-up" + (label ? "" : " is-icon")} aria-label={label ? undefined : "Upgrade your plan"} title={label ? undefined : "Upgrade your plan"}>
    <Svg d={UI_ICON.crown} size={16} sw={1.7} />{label && <span>Upgrade</span>}
  </Link>;
}

function Row({ icon, label, to, onClick }: { icon: string; label: string; to?: string; onClick?: () => void }) {
  const body = <><Svg d={icon} size={16} /><span>{label}</span></>;
  return to ? <Link to={to} className="nv-acct-l" onClick={onClick}>{body}</Link> : <button type="button" className="nv-acct-l" onClick={onClick} aria-haspopup="dialog">{body}</button>;
}

/** The avatar button and its menu (296px, 20px from the right, under the avatar). */
export function AccountMenu() {
  const { user, planKey, isAdmin, features, signOut } = useAuth();
  const nav = useNavigate();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null), btn = useRef<HTMLButtonElement>(null);
  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); btn.current?.focus(); } };
    const away = (e: MouseEvent) => { if (!wrap.current?.contains(e.target as Node)) setOpen(false); };
    addEventListener("keydown", k); addEventListener("mousedown", away);
    return () => { removeEventListener("keydown", k); removeEventListener("mousedown", away); };
  }, [open]);
  if (!user) return null;
  const letter = initial(user.name, user.email), close = () => setOpen(false);
  const view = getAdminView();
  const viewAs = (k: AdminView) => { setAdminView(k); window.location.reload(); };   // one setting with the header's View switch (AdminViewSwitch)
  return (
    <div className="dd acct-dd nv-acct-dd" ref={wrap}>
      <button ref={btn} type="button" className="av-btn nv-av-btn" aria-haspopup="true" aria-expanded={open} aria-label={avatarLabel(planKey)} title={avatarLabel(planKey)} onClick={() => setOpen((v) => !v)}>
        <PlanAvatar plan={planKey} letter={letter} />
      </button>
      {open && <div className="nv-acct nv-in" role="group" aria-label="Your account">
        <div className="nv-acct-head">
          <PlanAvatar plan={planKey} letter={letter} />
          <span className="nv-acct-who"><b>{user.name || "Your account"}</b><span>{planName(planKey)} plan</span><small>{user.email}</small></span>
          <PlanChip plan={planKey} />
        </div>
        {planKey === "free" ? <Link to="/plans" className="nv-acct-up" onClick={close}>Upgrade your plan</Link>
          : planKey !== "platinum" ? <Link to="/plans" className="nv-acct-cmp" onClick={close}>Compare plans</Link> : null}
        <div className="nv-acct-sec"><PositionCards onPick={close} /></div>
        {isAdmin && <div className="nv-acct-sec nv-acct-admin" role="group" aria-labelledby="nv-va-t">
          <div className="nv-acct-k-row"><span className="nv-acct-k" id="nv-va-t">View as a member</span><em className="nv-admin-tag">Admin only</em></div>
          <div className="nv-va">{VIEW_KEYS.map((k) => <button key={k} type="button" aria-pressed={view === k} onClick={() => viewAs(view === k ? "all" : k)} title={view === k ? "Back to everything" : `See exactly what a ${planName(k)} member sees`}>
            <i className="nv-sw" data-plan={k} aria-hidden="true" />{VIEW_LABEL[k]}</button>)}</div>
        </div>}
        <div className="nv-acct-sec nv-acct-links">
          <Row icon={UI_ICON.user} label="Profile & security" to="/account" onClick={close} />
          <Row icon={UI_ICON.palette} label="Appearance" to="/account/appearance" onClick={close} />
          {hasLab(features) && <Row icon={UI_ICON.flask} label="Trading Lab" to="/lab" onClick={close} />}
          {isAdmin && <Row icon={UI_ICON.lock} label="Admin console" to="/console" onClick={close} />}
          <Row icon={UI_ICON.layers} label="Plans & pricing" to="/plans" onClick={close} />
          <Row icon={UI_ICON.query} label="Raise a Query" onClick={() => { close(); panel.set("query"); }} />
          <Row icon={UI_ICON.feedback} label="Share feedback" onClick={() => { close(); panel.set("feedback"); }} />
        </div>
        {!DEMO && <div className="nv-acct-sec"><Row icon={UI_ICON.signOut} label="Sign out" onClick={async () => { close(); await signOut(); nav("/"); }} /></div>}
      </div>}
    </div>
  );
}
