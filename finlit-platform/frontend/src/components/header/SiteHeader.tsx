// Task #553 (developer files of 6 Dec 2026: 02-header/HEADER-SPEC.md, header-menus.json, 07-design-source/Header.dc.html, screenshots 00 to 13): the ONE
// header of every page, the landing page, every page inside the site and the sign-in pages alike, for visitors and members. It replaces the old bar with
// its visitor menus, the member's "tool" bar and its top-bar row (.nv-topbar), and the phone's logo + search + AI bar.
// Computer (above 760 px): 64 px + a 1 px border, sticky at the top: the logo (lockup, 38 px high, .flh-logo), the seven menus (folded into a menu button
// at 1120 px and narrower; for a visitor 1190 px, on the landing page 1275 px), the search, Ask FinLit AI ("AI" at 1330 px and narrower), Word of the Day, a divider, the theme, then Sign in and Start free
// or Notifications and the account. Phone (760 px and narrower): 56 px: the lockup (32 px), Word of the Day, AI, search, Start free or Notifications;
// the bottom bar and the full-screen phone menu do the rest (BottomBar.tsx, PhoneMenu.tsx).
// The element keeps the class "top" as well, because the pages measure the header with `header.top` (sticky bars sit under it); every style it has is
// scoped to .flh (styles/flh.css), with the colour tokens of the spec on the header itself, not on the page.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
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
import { useCloseOnSearch, useNavPosition } from "../nav/parts";
import { useMenuIntent } from "../nav/useMenuIntent";
import { useBarDown } from "../nav/useBarDown";
import { HIcon } from "./icons";
import { MenuBody, panelKeys, panelPlace } from "./Menus";
import { loadPlans } from "./plansMenu";
import { MenuDrawer } from "../nav/SideNav";
import { usePins } from "../nav/Row";
import { PageIcon } from "../nav/pageIcons";
import { useInShell } from "../../lib/shellPresence";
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
  return <button type="button" className="flh-b flh-tile" onClick={toggleTheme} aria-label={label} title={label}><PageIcon to={theme === "dark" ? "#sun" : "#moon"} /></button>;
}

function AskAI({ phone, member }: { phone: boolean; member: boolean }) {
  return <button type="button" className={"flh-b flh-ai" + (member ? " is-member" : "") + (phone ? " is-phone" : "")} onClick={() => dispatchEvent(new Event(OPEN_AI))} aria-label="Ask FinLit AI" aria-haspopup="dialog">
    {phone ? <PageIcon to="#spark" /> : <HIcon name="spark4" size={16} />}{phone ? <span>AI</span> : <><span className="flh-ai-t">Ask FinLit AI</span><span className="flh-ai-s" aria-hidden="true">AI</span></>}
  </button>;
}

function SearchField({ onSearch }: { onSearch: () => void }) {
  const key = isMac() ? "⌘K" : "Ctrl K";
  // No aria-label (task #671, WCAG 2.5.3 label in name): the name is the words on screen, which change with the width ("Search companies, funds,
  // indices" or "Search", then the key); a fixed label cannot contain both. The hidden variant is display:none, so it is left out of the name.
  return <button type="button" className="flh-b flh-search" onClick={onSearch} aria-keyshortcuts={isMac() ? "Meta+K" : "Control+K"}>
    <HIcon name="lens" size={16} /><span className="flh-long">Search stocks, funds, indices</span><span className="flh-short">Search</span>{" "}<kbd>{key}</kbd>
  </button>;
}

type Reader = ReturnType<typeof useMenuReader>;
/** The seven menus as one piece: the words, the line that stands under the one you are in and slides to the one you open, and one panel that glides and
 *  grows from menu to menu (it does not close and open again). The first opening only fades in; under reduced motion nothing moves. */
function TopMenus({ here, intent, btns, counts, myPlan }: { here: { menu: string; to: string } | null; intent: ReturnType<typeof useMenuIntent>; btns: React.RefObject<Record<string, HTMLButtonElement | null>>;
  counts: Record<string, number>; myPlan: Reader["myPlan"] }) {
  const home = useRef<HTMLDivElement>(null), body = useRef<HTMLDivElement>(null), kb = useRef(false);
  const id = intent.open?.startsWith("top:") ? intent.open.slice(4) : null, m = HEADER_MENUS.find((x) => x.id === id);
  const [box, setBox] = useState<{ left: number; width: number; height: number; moving: boolean } | null>(null);
  const [line, setLine] = useState<{ left: number; width: number } | null>(null), lineAt = id ?? here?.menu ?? null;
  const { pins } = usePins();
  const place = (moving: boolean) => {
    const b = id ? btns.current[id] : null;
    if (!m || !b || !home.current || !body.current) return;
    const p = panelPlace(m.id === "mine" && pins.length ? { width: 620, left: m.left } : m, b, home.current);   // the pinned pages stand in a column of their own
    body.current.style.width = p.width + "px";
    setBox({ ...p, height: Math.min(body.current.offsetHeight, innerHeight - 78), moving });
  };
  useLayoutEffect(() => { if (id) place(box !== null); else setBox(null); }, [id]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {   // the plans arrive after the panel; a pin adds a row: the panel follows its content
    if (!id || !body.current || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => place(true)); ro.observe(body.current);
    return () => ro.disconnect();
  }, [id, pins.length > 0]);   // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => {
    const f = () => { const b = lineAt ? btns.current[lineAt] : null; if (b?.offsetWidth) setLine({ left: b.offsetLeft + 10, width: b.offsetWidth - 20 }); };
    f(); addEventListener("resize", f); void document.fonts?.ready.then(f); return () => removeEventListener("resize", f);
  }, [lineAt]);   // eslint-disable-line react-hooks/exhaustive-deps
  const first = () => home.current?.querySelector<HTMLElement>("[role=menuitem]")?.focus();
  useEffect(() => { if (id && kb.current) { kb.current = false; requestAnimationFrame(first); } }, [id]);
  const warm = (x: HeaderMenu) => { if (x.plans) void loadPlans().catch(() => undefined); };
  return <div className="flh-menus flh-m" ref={home} onBlur={(e) => { if (id && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node)) intent.closeIf("top:" + id); }}>
    {HEADER_MENUS.map((x) => { const key = "top:" + x.id, open = id === x.id, cur = here?.menu === x.id; return (
      <button key={x.id} ref={(el) => { btns.current[x.id] = el; }} type="button" className={"flh-b flh-mb" + (open ? " is-open" : "") + (cur ? " is-here" : "")} data-menu={x.id} aria-haspopup="true" aria-expanded={open} aria-current={cur ? "true" : undefined}
        onPointerEnter={(e) => { if (e.pointerType === "mouse") { warm(x); intent.hoverIn(key); } }} onPointerLeave={(e) => { if (e.pointerType === "mouse") intent.hoverOut(); }}
        onClick={(e) => { warm(x); kb.current = e.detail === 0; intent.click(key); }}
        onKeyDown={(e) => { if (e.key === "ArrowDown") { e.preventDefault(); warm(x); if (open) first(); else { kb.current = true; intent.click(key); } } }}>
        <span data-t={x.label}>{x.label}</span>{x.arrow && <HIcon name="chevron" size={16} className="flh-chev" />}
      </button>); })}
    <i className={"flh-line" + (lineAt ? "" : " is-off") + (id && id !== here?.menu ? " is-open" : "")} aria-hidden="true" style={line ? { transform: `translateX(${line.left}px)`, width: line.width } : { width: 0 }} />
    <i className={"flh-dim" + (m ? " is-on" : "")} aria-hidden="true" />
    {m && <div className={"flh-host" + (box?.moving ? " is-moving" : "")} style={box ? { left: box.left, width: box.width, height: box.height } : { visibility: "hidden" }}
      onPointerEnter={(e) => { if (e.pointerType === "mouse") intent.hoverIn("top:" + m.id); }} onPointerLeave={(e) => { if (e.pointerType === "mouse") intent.hoverOut(); }}>
      <div className="flh-host-in" ref={body}><MenuBody key={m.id} m={m} here={here?.to ?? null} counts={counts} myPlan={myPlan} onPick={intent.closeAll} onKeys={(e) => panelKeys(e, e.currentTarget)} /></div>
    </div>}
  </div>;
}

/** Narrower than the menus' words (1120 px): the menu button, opening the side menu's own list over the page. */
function Burger({ open, setOpen, unread }: { open: boolean; setOpen: (v: boolean) => void; unread: number }) {
  return <>
    <button type="button" className="flh-b flh-tile flh-burger" aria-label="Menu" aria-haspopup="true" aria-expanded={open} onClick={() => setOpen(!open)}><HIcon name="burger" size={20} /></button>
    {open && <MenuDrawer unread={unread} onClose={() => { setOpen(false); (document.querySelector(".flh-burger") as HTMLElement | null)?.focus(); }} />}
  </>;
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
  const bar = useRef<HTMLElement>(null);
  useBarDown([bar], [pathname]);   // an open panel ends inside the window under the market strip too
  const member = !!user;
  // one menu at a time: while the side menu is on screen (components/AppShell: 861 px and wider, on the product pages), the header leaves its own out
  const { pos } = useNavPosition(), inShell = useInShell(), desk = useMedia("(min-width: 861px)");
  const side = pos === "side" && inShell && desk;
  useEffect(() => { intent.closeAll(); setFold(false); }, [pathname, phone]);   // eslint-disable-line react-hooks/exhaustive-deps
  useCloseOnSearch(() => { intent.closeAll(); setFold(false); });
  useEffect(() => {
    if (!fold) return;
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setFold(false); (document.querySelector(".flh-burger") as HTMLElement | null)?.focus(); } };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, [fold]);
  // one menu at a time: opening a menu closes the account menu, and the other way round
  useEffect(() => { if (intent.open) dispatchEvent(new Event("finlit:hdr-menu-open")); }, [intent.open]);
  useEffect(() => { const c = () => intent.closeAll(); addEventListener("finlit:hdr-acct-open", c); return () => removeEventListener("finlit:hdr-acct-open", c); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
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
  };
  const counts = { "/alerts": unread };
  const signIn = ready || DEMO;
  const signInLinks = <>
    {pathname === "/" && <Link to="/#pricing" className="flh-btn flh-in fx-prbtn" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Pricing</Link>}{/* task #926: on the landing page only */}
    <Link to="/login" className="flh-btn flh-in" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Sign in</Link>
  </>;
  const startFree = <Link to={DEMO ? "/login" : "/login?mode=signup"} className="flh-btn flh-free" aria-hidden={signIn ? undefined : true} tabIndex={signIn ? undefined : -1}>Start free</Link>;
  return (
    <header ref={bar} className={"top flh" + (phone ? " is-phone" : "") + (side ? " is-side" : "") + (member ? "" : " is-out") + (pathname === "/" ? " is-land" : "") + (signIn ? "" : " is-wait")} onKeyDown={onKey}>
      {phone ? <div className="flh-bar">
        <Logo phone />
        <div className="flh-tray">
          <WordOfDayButton phone />
          <AskAI phone member={member} />
          <button type="button" className="flh-b flh-tile flh-find" onClick={searchAction} aria-label="Search"><PageIcon to="#search" /></button>
          {member && <NotificationBell />}
        </div>
        {!member && startFree}
      </div> : <div className="flh-bar">
        <Logo phone={false} />
        {!side && <nav className="flh-nav" aria-label="Site">
          <TopMenus here={here} intent={intent} btns={btns} counts={counts} myPlan={myPlan} />
          <Burger open={fold} setOpen={setFold} unread={unread} />
        </nav>}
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
          {/* the reader's own small buttons share one tray, the search field's twin, so nothing in the bar floats by itself */}
          <div className="flh-tray">
            <WordOfDayButton />
            <ThemeTile />
            {member && <NotificationBell />}
            <span className="flh-div" aria-hidden="true" />
            {member ? <AccountMenu /> : signInLinks}
          </div>
          {!member && startFree}
        </div>
      </div>}
    </header>
  );
}
