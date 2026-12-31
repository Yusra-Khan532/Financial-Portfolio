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
import { useBackClose } from "../../lib/backClose";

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
  // task #660 (20-ph1): a phone shows 4 of the 10 Markets chips; the row stays one sideways-scrolling row (as the site's other chip strips) and fades
  // out at the edge where more chips are, so the reader sees the row goes on (the site's --ui-more-*-mask fades, ui-tokens.css)
  const [more, setMore] = useState({ l: false, r: false });
  useEffect(() => {
    const r = row.current;
    if (!r) return;
    const f = () => setMore((m) => { const l = r.scrollLeft > 2, rt = r.scrollLeft + r.clientWidth < r.scrollWidth - 2; return m.l === l && m.r === rt ? m : { l, r: rt }; });
    f();
    r.addEventListener("scroll", f, { passive: true }); addEventListener("resize", f);
    return () => { r.removeEventListener("scroll", f); removeEventListener("resize", f); };
  }, [pathname, at?.tab]);
  if (!at) return null;
  const label = { markets: "Markets", discover: "Discover", folio: "Portfolio" }[at.tab];
  return (
    <nav className="ma-hub" aria-label={`${label} sections`}>
      <div className={"ma-hub-row" + (more.l ? " more-l" : "") + (more.r ? " more-r" : "")} ref={row}>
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

/** Task #660 (GS-1, SW-18, 22-g1, 25-g2): what sits under the button's circle. True when a link, button, field, table cell, picture, chart or a line of
 *  text is there, so the button would cover something a person reads or taps. Only the page's own content counts: the button, its list and its scrim
 *  are skipped. `at` is document.elementsFromPoint (passed in so a test can stand in for the browser's layout). */
const TAP = "a[href],button,input,select,textarea,summary,label,[role=button],[role=link],[role=tab],[role=switch],[role=checkbox],[role=menuitem],[tabindex]:not([tabindex='-1'])";
const MEDIA = "img,video,iframe,canvas,svg,picture,td,th,[role=cell],[role=gridcell]";
const OURS = ".ma-fab,.ma-fabp,.ma-scrim";
function textAt(el: Element, x: number, y: number): boolean {
  for (const n of el.childNodes) {
    if (n.nodeType !== 3 || !n.textContent?.trim()) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b of r.getClientRects()) if (x >= b.left - 2 && x <= b.right + 2 && y >= b.top - 2 && y <= b.bottom + 2) return true;
  }
  return false;
}
export function fabCovers(box: { x: number; y: number; w: number; h: number }, at: (x: number, y: number) => Element[]): boolean {
  const cx = box.x + box.w / 2, cy = box.y + box.h / 2, R = Math.min(box.w, box.h) / 2;
  const pts: [number, number][] = [[cx, cy]];
  // task #660 (F9): the edge of the circle and a ring inside it, close enough together that neither a control's corner nor a line of text slips between
  for (const [r, n] of [[R + 1, 16], [R * 0.55, 8]]) for (let i = 0; i < n; i++) pts.push([cx + r * Math.cos((i * 2 * Math.PI) / n), cy + r * Math.sin((i * 2 * Math.PI) / n)]);
  for (const [x, y] of pts) {
    const el = at(x, y).find((e) => !e.closest(OURS) && e !== document.documentElement && e !== document.body);
    if (!el) continue;
    if (el.closest(TAP) || el.closest(MEDIA) || textAt(el, x, y)) return true;
  }
  return false;
}

/** The floating Tools button (the team's suggestion, 23 Nov 2026): bottom right, above the tabs; tap for the tools, this page's first.
 *  It hides while you scroll down (so it never sits over a row's numbers) and comes back on a scroll up; it can be switched off in Menu.
 *  Task #660 (GS-1, SW-18, 22-g1, 25-g2): it also stays hidden wherever it would sit over a link, a button, a field, a figure in a table, a picture or
 *  text (the page end's "Start free" and footer links, a table's cells after a scroll up), and shows again once the page has settled with free space
 *  under it. Its tools are always in Menu as well. */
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
  useBackClose(open, () => setOpen(false));   // task #660 (GS-3): Back closes the Tools list; its links take the list's history entry (replace)
  // Round 3: while a text box has the focus the phone keyboard is open, and the button would sit on the field: it steps aside until typing ends.
  const [typing, setTyping] = useState(false);
  useEffect(() => {
    const isText = (t: EventTarget | null) => t instanceof HTMLElement && (t.isContentEditable || /^(TEXTAREA|SELECT)$/.test(t.tagName) || (t.tagName === "INPUT" && !/^(checkbox|radio|button|submit|range|color|file|reset|image)$/i.test((t as HTMLInputElement).type)));
    const fin = (e: FocusEvent) => setTyping(isText(e.target)), fout = () => setTyping(false);
    document.addEventListener("focusin", fin); document.addEventListener("focusout", fout);
    return () => { document.removeEventListener("focusin", fin); document.removeEventListener("focusout", fout); };
  }, []);
  useEffect(() => {
    let last = scrollY, still = 0;
    const s = () => {
      const y = scrollY, d = y - last, end = innerHeight + y >= document.documentElement.scrollHeight - 4;
      // task #660 (F9): never on the page while it moves; back a moment after a scroll up stops, or at the top or the end
      if (Math.abs(d) > 2) setHid(true);
      const back = y < 40 || end || d < -4;
      if (Math.abs(d) > 2 || back) { clearTimeout(still); if (back) still = window.setTimeout(() => setHid(false), 250); }
      if (Math.abs(d) > 2) setOpen(false);
      last = y;
    };
    addEventListener("scroll", s, { passive: true });
    return () => { removeEventListener("scroll", s); clearTimeout(still); };
  }, []);
  // task #660 (GS-1, SW-18, 22-g1, 25-g2): hidden at once when something to read or tap comes under it; shown again only after the page has been still
  // for 250 ms with free space under it (so it never flickers in and out over a list). The layout box (offsetLeft/Top) is used, not the drawn one,
  // because the hidden button is moved down out of sight. Checked on scroll, on resize, and every second for content that arrives later.
  const [covers, setCovers] = useState(false);
  useEffect(() => {
    if (typeof document.elementsFromPoint !== "function") return;
    let frame = 0, settle = 0;
    const look = () => { const b = btn.current; return !!b && b.offsetWidth > 0 && fabCovers({ x: b.offsetLeft, y: b.offsetTop, w: b.offsetWidth, h: b.offsetHeight }, (x, y) => document.elementsFromPoint(x, y)); };
    const check = () => {
      frame = 0;
      if (look()) { clearTimeout(settle); settle = 0; setCovers(true); }
      else if (!settle) settle = window.setTimeout(() => { settle = 0; setCovers(look()); }, 250);
    };
    const soon = () => { if (!frame) frame = requestAnimationFrame(check); };
    addEventListener("scroll", soon, { passive: true }); addEventListener("resize", soon);
    const tick = window.setInterval(() => { if (!document.hidden) soon(); }, 1000);
    soon();
    return () => { removeEventListener("scroll", soon); removeEventListener("resize", soon); clearInterval(tick); clearTimeout(settle); cancelAnimationFrame(frame); };
  }, [pathname, on]);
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
      {rows.map((t, i) => <Link key={t.to} to={t.to} replace role="menuitem" className={"ma-fr" + (t.here ? " here" : "")} style={{ "--i": rows.length - i + (help ? HELP.length : 0) } as React.CSSProperties} onClick={() => setOpen(false)}>
        <span><Icon name={t.icon} /></span><b>{t.label}</b></Link>)}
      {/* task #608: Raise a Query and Share feedback within reach from any part of a page on a phone too, in this list (no second floating button) */}
      {help && HELP.map(([k, icon, label], i) => <button key={k} type="button" role="menuitem" className="ma-fr help" style={{ "--i": HELP.length - i } as React.CSSProperties} aria-haspopup="dialog"
        onClick={() => { setOpen(false); panel.set(k); }}><span><Icon name={icon} /></span><b>{label}</b></button>)}
      <Link to="/tools" replace role="menuitem" className="ma-fr all" style={{ "--i": 0 } as React.CSSProperties} onClick={() => setOpen(false)}><span><Icon name="grid" /></span><b>All tools</b></Link>
    </div>
    <button ref={btn} type="button" className={"ma-fab" + (open ? " open" : "") + ((hid || typing || covers) && !open ? " hid" : "")} aria-expanded={open} aria-controls="ma-tools" aria-label={open ? "Close tools" : "Tools"}
      onClick={(e) => { kb.current = e.detail === 0; setOpen((v) => !v); }}>
      {/* task #542 (item 50): a 48 px round icon wherever it shows (phones and the 820 px tablet layout); its name is the aria-label */}
      <Icon name="plus" size={24} />
    </button>
  </>;
}

/** On a phone, the top bar's Ask FinLit AI opens the assistant (shared event); kept here so the header stays one component. */
export const openAI = () => dispatchEvent(new Event(OPEN_AI));

/** The foot of every page on a phone: one line of links, and "Mobile site" when the visitor chose Desktop site. Task #553: "Pricing" reads "Plans", as in the header. */
/** Task #926: the landing page's own footer links, on computers and phones (its styles: landing/r926/landing.css). */
export const LandingFootLinks = () => <><Link to="/#pricing">Plans</Link><Link to="/#business">For business</Link><Link className="fx-cmpbtn" to="/#compare-hub">Compare FinLit <span aria-hidden="true">→</span></Link></>;

/** `landing` (task #926): on the landing page, its Compare page and its plans view, the plans open there, with a link for firms and one to the Compare page. */
export function PhoneFootLinks({ landing = false }: { landing?: boolean } = {}) {
  const desk = useSyncExternalStore(() => () => {}, desktopSiteOn, () => false);
  return <nav className="ma-foot" aria-label="Footer">
    <Link to="/about">About</Link>{landing ? <LandingFootLinks /> : <Link to="/plans">Plans</Link>}<Link to="/contact">Contact</Link><Link to="/faq">Help</Link><Link to="/legal/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><CookieSettingsLink className="" /><Link to="/legal/cookies">Cookie policy</Link><Link to="/legal/refunds">Refunds</Link><Link to="/legal/disclaimer">Disclaimer</Link><Link to="/legal/disclosures">Disclosures</Link><Link to="/editorial-policy">Editorial policy</Link><Link to="/corrections">Corrections</Link><Link to="/data-sources">Data sources</Link><Link to="/status">Status</Link>
    {desk && <button type="button" onClick={() => setDesktopSite(false)}>Mobile site</button>}
  </nav>;
}
