// Task #553 (developer files of 6 Dec 2026: 02-header/HEADER-SPEC.md, header-menus.json, 07-design-source/Header.dc.html, screenshots 00 to 13): the ONE
// header of every page, the landing page, every page inside the site and the sign-in pages alike, for visitors and members. It replaces the old bar with
// its visitor menus, the member's "tool" bar and its top-bar row (.nv-topbar), and the phone's logo + search + AI bar.
// Computer (above 760 px): 64 px + a 1 px border, sticky at the top: the logo (lockup, 38 px high, .flh-logo), the seven menus (folded into a menu button
// at 1265 px and narrower), the search, Ask FinLit AI ("AI" at 1430 px and narrower), Word of the Day, a divider, the theme, then Sign in and Start free
// or Notifications and the account. Phone (760 px and narrower): 56 px: the lockup (32 px), Word of the Day, AI, search, Start free or Notifications;
// the bottom bar and the full-screen phone menu do the rest (BottomBar.tsx, PhoneMenu.tsx).
// The element keeps the class "top" as well, because the pages measure the header with `header.top` (sticky bars sit under it); every style it has is
// scoped to .flh (styles/flh.css), with the colour tokens of the spec on the header itself, not on the page.
import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import { useAuth } from "../../lib/auth";
import { useUI } from "../../lib/ui";
import { DEMO } from "../../lib/demo";
import { HEADER_MENUS, headerHere, type HeaderMenu } from "../../lib/nav";
import { useNotices } from "../../lib/alerts";
import { NotificationBell } from "../Notifications";
import { OPEN_AI } from "../assistantEvents";
import { WordOfDayButton } from "../WordOfDay";
import { AccountMenu } from "../nav/Account";
import { useCloseOnSearch } from "../nav/parts";
import { useMenuIntent } from "../nav/useMenuIntent";
import { HIcon } from "./icons";
import { MenuPanel, OPEN_RESEARCH, panelKeys } from "./Menus";
import { loadPlans } from "./plansMenu";
import { MenuSections } from "./PhoneMenu";
import { PHONE_Q, isMac, useMedia, useMenuReader, useSearchAction } from "./shared";
import { LOCKUP_DARK, LOCKUP_LIGHT, lockupWidth } from "../brandLogo";

const PREVIEW_NAME = { basic: "Free", silver: "Paid", gold: "Gold" } as const;   // task #410: the demo preview's tiers, in the new plan words

/** The lockup for the theme: /brand/finlit-lockup-<theme>.svg (task #900: made from the team's PNGs, its frame holding every letter, so the "s" of
 *  "Ventures" is never cut), 38 px high on a computer, 32 px on a phone; its width follows the file's own width : height (brandLogo.ts).
 *  Task #660 (13 Dec add-on, point 4: "the header logo stays /brand/finlit-lockup-light.svg (dark wordmark on the dark header)"): both lockups are in
 *  the page and flh.css shows the one for :root[data-theme], the same switch the header's colours follow, so the two can never disagree. */
function Logo({ phone }: { phone: boolean }) {
  const h = phone ? 32 : 38, w = lockupWidth(h);
  return <Link to="/" className="flh-logo" aria-label="FinLit Ventures home">
    <img data-lockup="light" src={LOCKUP_LIGHT} alt="" width={w} height={h} decoding="async" />
    <img data-lockup="dark" src={LOCKUP_DARK} alt="" width={w} height={h} decoding="async" />
  </Link>;
}

function ThemeTile() {
  const { theme, toggleTheme } = useUI();
  const to = theme === "dark" ? "light" : "dark";
  const label = `Switch to ${to} theme`;   // the label names the theme it switches TO (HEADER-SPEC "Labels")
  return <button type="button" className="flh-b flh-tile" onClick={toggleTheme} aria-label={label} title={label}><HIcon name={theme === "dark" ? "sun" : "moon"} size={20} /></button>;
}

function AskAI({ phone, member }: { phone: boolean; member: boolean }) {
  return <button type="button" className={"flh-b flh-ai" + (member ? " is-member" : "") + (phone ? " is-phone" : "")} onClick={() => dispatchEvent(new Event(OPEN_AI))} aria-label="Ask FinLit AI" aria-haspopup="dialog">
    <HIcon name="spark4" size={phone ? 20 : 16} />{phone ? <span>AI</span> : <><span className="flh-ai-t">Ask FinLit AI</span><span className="flh-ai-s" aria-hidden="true">AI</span></>}
  </button>;
}

function SearchField({ onSearch }: { onSearch: () => void }) {
  const key = isMac() ? "⌘K" : "Ctrl K";
  // No aria-label (task #671, WCAG 2.5.3 label in name): the name is the words on screen, which change with the width ("Search companies, funds,
  // indices" or "Search", then the key); a fixed label cannot contain both. The hidden variant is display:none, so it is left out of the name.
  return <button type="button" className="flh-b flh-search" onClick={onSearch} aria-keyshortcuts={isMac() ? "Meta+K" : "Control+K"}>
    <HIcon name="lens" size={16} /><span className="flh-long">Search companies, funds, indices</span><span className="flh-short">Search</span>{" "}<kbd>{key}</kbd>
  </button>;
}

/** One of the seven menus: its button and, while open, its panel. */
function NavMenu({ m, open, here, intent, btnRef, counts, myPlan }: { m: HeaderMenu; open: boolean; here: { menu: string; to: string } | null; intent: ReturnType<typeof useMenuIntent>;
  btnRef: (el: HTMLButtonElement | null) => void; counts: Record<string, number>; myPlan: ReturnType<typeof useMenuReader>["myPlan"] }) {
  const key = "top:" + m.id;
  const btn = useRef<HTMLButtonElement | null>(null);
  const kb = useRef(false);
  const cur = here?.menu === m.id;
  useEffect(() => {   // opened from the keyboard: focus moves to the first row (HEADER-SPEC "Accessibility")
    if (open && kb.current) { kb.current = false; requestAnimationFrame(() => btn.current?.parentElement?.querySelector<HTMLElement>("[role=menuitem]")?.focus()); }
  }, [open]);
  const warm = () => { if (m.plans) void loadPlans().catch(() => undefined); };
  return <div className="flh-m" onPointerEnter={(e) => { if (e.pointerType === "mouse") { warm(); intent.hoverIn(key); } }} onPointerLeave={(e) => { if (e.pointerType === "mouse") intent.hoverOut(); }}
    onBlur={(e) => { if (open && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node)) intent.closeIf(key); }}>
    <button ref={(el) => { btn.current = el; btnRef(el); }} type="button" className={"flh-b flh-mb" + (open ? " is-open" : "") + (cur ? " is-here" : "")} data-menu={m.id}
      aria-haspopup="true" aria-expanded={open} aria-current={cur ? "true" : undefined}
      onClick={(e) => { warm(); kb.current = e.detail === 0; intent.click(key); }}
      onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); warm(); kb.current = true; if (!open) intent.click(key); else btn.current?.parentElement?.querySelector<HTMLElement>("[role=menuitem]")?.focus(); } }}>
      {m.label}{m.arrow && <HIcon name="chevron" size={16} className="flh-chev" />}
    </button>
    {open && <MenuPanel m={m} btn={btn.current} here={here?.to ?? null} counts={counts} myPlan={myPlan} onPick={intent.closeAll} onKeys={(e) => panelKeys(e, e.currentTarget)} />}
  </div>;
}

/** The folded menus (1265 px and narrower): the menu button and a panel with every menu as an expandable section. */
function Burger({ open, setOpen }: { open: boolean; setOpen: (v: boolean) => void }) {
  const wrap = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => { if (!wrap.current?.contains(e.target as Node)) setOpen(false); };
    addEventListener("pointerdown", away); return () => removeEventListener("pointerdown", away);
  }, [open, setOpen]);
  return <div className="flh-m flh-bw" ref={wrap}>
    <button type="button" className="flh-b flh-tile flh-burger" aria-label="Menu" aria-haspopup="true" aria-expanded={open} onClick={() => setOpen(!open)}><HIcon name="burger" size={20} /></button>
    {open && <div className="flh-pnl flh-fold"><MenuSections onPick={() => setOpen(false)} /></div>}
  </div>;
}

export function SiteHeader({ onSearch }: { onSearch?: () => void }) {
  const { user, ready } = useAuth();
  const { plan, setPlan } = useUI();
  const { pathname } = useLocation();
  const phone = useMedia(PHONE_Q);
  const here = headerHere(pathname);
  const { myPlan } = useMenuReader();
  const { unread } = useNotices();
  const searchAction = useSearchAction();
  const search = onSearch && pathname !== "/" ? onSearch : searchAction;
  const intent = useMenuIntent();
  const [fold, setFold] = useState(false);
  const btns = useRef<Record<string, HTMLButtonElement | null>>({});
  const member = !!user;
  useEffect(() => { intent.closeAll(); setFold(false); }, [pathname, phone]);   // eslint-disable-line react-hooks/exhaustive-deps
  useCloseOnSearch(() => { intent.closeAll(); setFold(false); });
  // one menu at a time: opening a menu closes the account menu, and the other way round
  useEffect(() => { if (intent.open) dispatchEvent(new Event("finlit:hdr-menu-open")); }, [intent.open]);
  useEffect(() => { const c = () => intent.closeAll(); addEventListener("finlit:hdr-acct-open", c); return () => removeEventListener("finlit:hdr-acct-open", c); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const o = () => intent.pinOpen("top:research"); addEventListener(OPEN_RESEARCH, o); return () => removeEventListener(OPEN_RESEARCH, o); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  // a click or tap outside an open menu closes it (touch opens on tap and has no pointer-leave)
  useEffect(() => {
    if (!intent.open) return;
    const away = (e: PointerEvent) => { if (!(e.target as Element | null)?.closest?.(".flh-m")) intent.closeAll(); };
    addEventListener("pointerdown", away); return () => removeEventListener("pointerdown", away);
  }, [intent.open]);   // eslint-disable-line react-hooks/exhaustive-deps
  // task #660 (SW-9, the 13 Dec v2 pack: "close on scroll"): an open menu closes once the page scrolls 24 px, so a panel never stays over the table
  // the reader scrolled to (it stayed open while the pointer rested on the bar)
  useEffect(() => {
    if (!intent.open) return;
    const y0 = scrollY;
    const s = () => { if (Math.abs(scrollY - y0) > 24) intent.closeAll(); };
    addEventListener("scroll", s, { passive: true }); return () => removeEventListener("scroll", s);
  }, [intent.open]);   // eslint-disable-line react-hooks/exhaustive-deps
  const onKey = (e: React.KeyboardEvent) => {   // Esc closes and returns focus to the menu's button
    if (e.key !== "Escape") return;
    if (intent.open) { const id = intent.open.slice(4); intent.closeAll(); btns.current[id]?.focus(); }
    if (fold) { setFold(false); (document.querySelector(".flh-burger") as HTMLElement | null)?.focus(); }
  };
  const counts = { "/alerts": unread };
  const signIn = ready || DEMO;
  const visitor = <>
    {pathname === "/" && <Link to="/#pricing" className="flh-btn flh-in fx-prbtn" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Pricing</Link>}{/* task #926: on the landing page only */}
    <Link to="/login" className="flh-btn flh-in" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Sign in</Link>
    <Link to={DEMO ? "/login" : "/login?mode=signup"} className="flh-btn flh-free" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Start free</Link>
  </>;
  return (
    <header className={"top flh" + (phone ? " is-phone" : "") + (signIn ? "" : " is-wait")} onKeyDown={onKey}>
      {phone ? <div className="flh-bar">
        <Logo phone />
        <WordOfDayButton phone />
        <AskAI phone member={member} />
        <button type="button" className="flh-b flh-tile flh-find" onClick={searchAction} aria-label="Search"><HIcon name="lens" size={20} /></button>
        {member ? <NotificationBell /> : <Link to={DEMO ? "/login" : "/login?mode=signup"} className="flh-btn flh-free" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Start free</Link>}
      </div> : <div className="flh-bar">
        <Logo phone={false} />
        <nav className="flh-nav" aria-label="Site">
          <div className="flh-menus">
            {HEADER_MENUS.map((m) => <NavMenu key={m.id} m={m} open={intent.open === "top:" + m.id} here={here} intent={intent} counts={counts} myPlan={myPlan}
              btnRef={(el) => { btns.current[m.id] = el; }} />)}
          </div>
          <Burger open={fold} setOpen={setFold} />
        </nav>
        <SearchField onSearch={search} />
        <div className="flh-right">
          {DEMO && pathname.startsWith("/stocks/") && (
            <div className="seg planseg" role="group" aria-label="Preview plan">
              <span className="lbl">Preview</span>
              {(["basic", "silver", "gold"] as const).map((p) => (
                <button key={p} aria-pressed={plan === p} style={{ "--tc": `var(--t-${p})` } as React.CSSProperties} onClick={() => setPlan(p)}><i />{PREVIEW_NAME[p]}</button>
              ))}
            </div>
          )}
          <AskAI phone={false} member={member} />
          <WordOfDayButton />
          <span className="flh-div" aria-hidden="true" />
          <ThemeTile />
          {member ? <><NotificationBell /><AccountMenu /></> : visitor}
        </div>
      </div>}
    </header>
  );
}
