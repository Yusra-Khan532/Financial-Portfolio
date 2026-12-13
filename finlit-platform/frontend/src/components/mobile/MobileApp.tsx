// The phone app (docs/MOBILE-APP.md, owner 25 Nov 2026): the section chips of each tab and the floating Tools button. Everything here is drawn under
// 860px only (styles/mobile-app.css hides it above), so the desktop site is unchanged and "Desktop site" in a phone browser (which lays the page out about
// 980px wide) shows the desktop site by itself. Class prefix: ma-.
// Task #553 (HEADER-SPEC "Phone"): the bottom tabs (Home · Markets · Discover · Portfolio · Menu) and the Menu sheet are replaced by the header's bottom
// bar (Home · Research · Markets · Portfolio · Menu, components/header/BottomBar) and the full-screen phone menu (components/header/PhoneMenu); the
// sheet's Help, Tools button switch, Desktop site, Sign out and admin controls moved into that menu.
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { Link, useLocation } from "react-router";
import { Icon } from "../../lib/icons";
import { HUBS, chipFor, desktopSiteOn, setDesktopSite, toolsList } from "../../lib/mobileNav";
import { OPEN_AI } from "../assistantEvents";
import { panel } from "../../lib/pageFeedback";
import { CookieSettingsLink } from "../CookieBanner";

export { useIsPhone as usePhone } from "../PhoneFold";

const store = {
  get<T>(k: string, d: T): T { try { const v = localStorage.getItem(k); return v == null ? d : (JSON.parse(v) as T); } catch { return d; } },
  set(k: string, v: unknown) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private window: works for this visit */ } },
};

/** The section chips at the top of a tab's pages (Markets: Today, Sectors, Rotation, IPOs…). The lit chip scrolls into view. */
export function HubChips() {
  const { pathname } = useLocation();
  const at = chipFor(pathname);
  const row = useRef<HTMLDivElement>(null);
  useEffect(() => {   // the lit chip in the middle of its row (the row only; the page itself never moves)
    const r = row.current, el = r?.querySelector<HTMLElement>(".ma-chip.on");
    if (r && el) r.scrollLeft = Math.max(0, el.offsetLeft - (r.clientWidth - el.offsetWidth) / 2);
  }, [pathname]);
  if (!at) return null;
  const label = { markets: "Markets", discover: "Discover", folio: "Portfolio" }[at.tab];
  return (
    <nav className="ma-hub" aria-label={`${label} sections`}>
      <div className="ma-hub-row" ref={row}>
        {HUBS[at.tab].map((c) => {
          const on = c === at.chip;
          return <Link key={c.to} to={c.to} className={"ma-chip" + (on ? " on" : "")} aria-current={on ? "page" : undefined}>{c.label}</Link>;
        })}
      </div>
    </nav>
  );
}

/** Pages with their own bar of actions along the bottom: the Tools button stays off there, so two floating layers never stack. */
const HELP = [["query", "bubble", "Raise a Query"], ["feedback", "pencil", "Share feedback"]] as const;
const OWN_BAR = /^\/(login|forgot-password|reset-password|verify-email)(\/|$)/;
/** Task #659 (F30): no floating + button over the Advanced stock screener's list, its company cards or its page buttons; its tools stay in Menu. */
export const NO_TOOLS_BUTTON = /^\/advanced-score-screener(\/|$)/;

/** The floating Tools button (the team's suggestion, 23 Nov 2026): bottom right, above the tabs; tap for the tools, this page's first.
 *  It hides while you scroll down (so it never sits over a row's numbers) and comes back on any scroll up; it can be switched off in Menu. */
export function ToolsButton() {
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);
  const [hid, setHid] = useState(false);
  const [on, setOn] = useState(() => store.get("finlit.tools.button", true));
  const btn = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const kb = useRef(false);
  useEffect(() => { const o = () => setOn(store.get("finlit.tools.button", true)); addEventListener("finlit:tools-button", o); return () => removeEventListener("finlit:tools-button", o); }, []);
  useEffect(() => { setOpen(false); setHid(false); }, [pathname]);
  // Round 3: while a text box has the focus the phone keyboard is open, and the button would sit on the field: it steps aside until typing ends.
  const [typing, setTyping] = useState(false);
  useEffect(() => {
    const isText = (t: EventTarget | null) => t instanceof HTMLElement && (t.isContentEditable || /^(TEXTAREA|SELECT)$/.test(t.tagName) || (t.tagName === "INPUT" && !/^(checkbox|radio|button|submit|range|color|file|reset|image)$/i.test((t as HTMLInputElement).type)));
    const fin = (e: FocusEvent) => setTyping(isText(e.target)), fout = () => setTyping(false);
    document.addEventListener("focusin", fin); document.addEventListener("focusout", fout);
    return () => { document.removeEventListener("focusin", fin); document.removeEventListener("focusout", fout); };
  }, []);
  useEffect(() => {
    let last = scrollY;
    const s = () => {
      const y = scrollY, d = y - last, end = innerHeight + y >= document.documentElement.scrollHeight - 4;
      if (y < 40 || end) setHid(false); else if (d > 8) setHid(true); else if (d < -4) setHid(false);
      if (Math.abs(d) > 2) setOpen(false);
      last = y;
    };
    addEventListener("scroll", s, { passive: true });
    return () => removeEventListener("scroll", s);
  }, []);
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") { setOpen(false); btn.current?.focus(); return; }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        const r = [...(list.current?.querySelectorAll<HTMLElement>(".ma-fr") ?? [])], i = r.indexOf(document.activeElement as HTMLElement);
        e.preventDefault(); r[(i + (e.key === "ArrowDown" ? 1 : -1) + r.length) % r.length]?.focus();
      }
    };
    addEventListener("keydown", k);
    if (kb.current) setTimeout(() => list.current?.querySelector<HTMLElement>(".ma-fr")?.focus(), 30);
    return () => removeEventListener("keydown", k);
  }, [open]);
  if (!on || OWN_BAR.test(pathname) || NO_TOOLS_BUTTON.test(pathname)) return null;
  const rows = toolsList(pathname), help = !/^\/admin(\/|$)/.test(pathname);
  return <>
    <div className={"ma-scrim" + (open ? " show" : "")} onClick={() => setOpen(false)} aria-hidden="true" />
    <div className={"ma-fabp" + (open ? " show" : "")} ref={list} id="ma-tools" role="menu" aria-label="Tools" hidden={!open}>
      {rows.map((t, i) => <Link key={t.to} to={t.to} role="menuitem" className={"ma-fr" + (t.here ? " here" : "")} style={{ "--i": rows.length - i + (help ? HELP.length : 0) } as React.CSSProperties} onClick={() => setOpen(false)}>
        <span><Icon name={t.icon} /></span><b>{t.label}</b></Link>)}
      {/* task #608: Raise a Query and Share feedback within reach from any part of a page on a phone too, in this list (no second floating button) */}
      {help && HELP.map(([k, icon, label], i) => <button key={k} type="button" role="menuitem" className="ma-fr help" style={{ "--i": HELP.length - i } as React.CSSProperties} aria-haspopup="dialog"
        onClick={() => { setOpen(false); panel.set(k); }}><span><Icon name={icon} /></span><b>{label}</b></button>)}
      <Link to="/tools" role="menuitem" className="ma-fr all" style={{ "--i": 0 } as React.CSSProperties} onClick={() => setOpen(false)}><span><Icon name="grid" /></span><b>All tools</b></Link>
    </div>
    <button ref={btn} type="button" className={"ma-fab" + (open ? " open" : "") + ((hid || typing) && !open ? " hid" : "")} aria-expanded={open} aria-controls="ma-tools" aria-label={open ? "Close tools" : "Tools"}
      onClick={(e) => { kb.current = e.detail === 0; setOpen((v) => !v); }}>
      {/* task #542 (item 50): a 48 px round icon wherever it shows (phones and the 820 px tablet layout); its name is the aria-label */}
      <Icon name="plus" size={24} />
    </button>
  </>;
}

/** On a phone, the top bar's Ask FinLit AI opens the assistant (shared event); kept here so the header stays one component. */
export const openAI = () => dispatchEvent(new Event(OPEN_AI));

/** The foot of every page on a phone: one line of links, and "Mobile site" when the visitor chose Desktop site. Task #553: "Pricing" reads "Plans", as in the header. */
export function PhoneFootLinks() {
  const desk = useSyncExternalStore(() => () => {}, desktopSiteOn, () => false);
  return <nav className="ma-foot" aria-label="Footer">
    <Link to="/about">About</Link><Link to="/plans">Plans</Link><Link to="/contact">Contact</Link><Link to="/faq">Help</Link><Link to="/legal/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><CookieSettingsLink className="" /><Link to="/legal/disclosures">Disclosures</Link><Link to="/status">Status</Link>
    {desk && <button type="button" onClick={() => setDesktopSite(false)}>Mobile site</button>}
  </nav>;
}
