// The one page row of every menu: the top menu's panel, the side menu and its flyouts. One line: icon, name, marks, (i). A real link: middle-click and
// "open in a new tab" work. The pin shows with the row in hand (hover, focus) and always on a touch screen.
import { Link } from "react-router";
import { isNew, type NavItem } from "../../lib/nav";
import { panel } from "../../lib/pageFeedback";
import { prefs, usePrefs } from "../../lib/prefs";
import { useAuthMaybe } from "../../lib/auth";
import { Icon } from "../../lib/icons";
import { ModelMark, OWN_MODEL_LABEL } from "../header/icons";
import { useMenuReader } from "../header/shared";
import { InfoButton, moveMenu, showToast } from "./parts";
import { PageIcon } from "./pageIcons";

/** Pinned pages: a member's own short list, kept with the account (lib/prefs navPins). */
export const PIN_MAX = 8;
export function usePins() {
  const { navPins } = usePrefs();
  const member = !!useAuthMaybe()?.user;
  return { member, pins: member ? navPins : [], has: (to: string) => navPins.includes(to),
    toggle: (it: NavItem) => {
      const now = prefs.get().navPins, on = now.includes(it.to);
      if (!on && now.length >= PIN_MAX) { showToast(`You can pin ${PIN_MAX} pages. Unpin one first.`); return; }
      prefs.set({ navPins: on ? now.filter((x) => x !== it.to) : [...now, it.to] });
      showToast(on ? `${it.label} is no longer pinned` : `${it.label} is pinned`, () => prefs.set({ navPins: now }));
    } };
}
export function PinButton({ it }: { it: NavItem }) {
  const { member, has, toggle } = usePins();
  if (!member || it.action) return null;
  const on = has(it.to), label = on ? `Unpin ${it.label}` : `Pin ${it.label}`;
  return <button type="button" className={"nv-pin" + (on ? " is-on" : "")} aria-pressed={on} aria-label={label} title={on ? "Unpin" : "Pin"} onClick={(e) => { e.preventDefault(); e.stopPropagation(); toggle(it); }}><Icon name="pin" size={16} /></button>;
}

/** A gold crown for a page the reader's plan does not open, "New" for 14 days, and new alerts: small marks at the row's right, never a box that breaks a name. */
export function Tags({ it, count = 0 }: { it: NavItem; count?: number }) {
  const { lockPill } = useMenuReader();
  return <>
    {isNew(it) && <em className="nv-t is-new">New</em>}
    {count > 0 && <em className="nv-t is-count" aria-label={`${count} new`}>{count > 99 ? "99+" : count}</em>}
    {it.gold && lockPill && <Crown />}
  </>;
}
export const Crown = () => <svg className="nv-crown" role="img" aria-label="Gold plan" viewBox="0 0 24 24" width="16" height="16"><title>Opens on the Gold plan</title><path d="M4.4 18.2 3 8.1a.7.7 0 0 1 1.12-.64L8 10.4l3.4-5.5a.7.7 0 0 1 1.2 0l3.4 5.5 3.88-2.94A.7.7 0 0 1 21 8.1l-1.4 10.1a.9.9 0 0 1-.9.8H5.3a.9.9 0 0 1-.9-.8z" /></svg>;

type RowProps = { it: NavItem; current: boolean; count?: number; onPick?: () => void; role?: "menuitem"; big?: boolean; pin?: boolean; /** what the (i) says, when it is not the page's own description */ text?: string; icon?: React.ReactNode; tail?: React.ReactNode };
/** One line: the page's icon (`big`: the panels and flyouts), its name, its marks and its (i). What a page is for stays behind the (i), never under the name. */
export function Row({ it, current, count, onPick, role, big, pin = true, text, icon, tail }: RowProps) {
  const body = <>
    {big && <span className="nv-ic">{icon ?? <PageIcon to={it.to} label={it.label} />}</span>}
    <span className="nv-row-t">{it.label}</span>{it.model && <ModelMark />}<span className="nv-tags">{tail}<Tags it={it} count={count} /></span>
  </>;
  const { lockPill } = useMenuReader(), gold = !!it.gold && lockPill;
  const note = (it.model || gold) ? <>{it.model && <span><ModelMark label={false} />{OWN_MODEL_LABEL}</span>}{gold && <span><Crown />Opens on the Gold plan</span>}</> : undefined;
  const act = () => { onPick?.(); if (it.action === "side") moveMenu("side"); else if (it.action) panel.set(it.action); };
  return (
    <div className={"nv-item" + (current ? " is-current" : "") + (big ? " is-big" : "")} role={role ? "none" : undefined}>
      {it.action ? <button type="button" role={role} className="nv-row" aria-haspopup={it.action === "side" ? undefined : "dialog"} onClick={act}>{body}</button>
        : <Link to={it.to} role={role} className="nv-row" aria-current={current ? "page" : undefined} onClick={(e) => { if (!(e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1)) onPick?.(); }}>{body}</Link>}
      {pin && <PinButton it={it} />}
      <InfoButton k={`${big ? "big" : "side"}:${it.to}:${it.label}`} label={it.label} text={text ?? it.sub} note={note} side="right" />
    </div>);
}
