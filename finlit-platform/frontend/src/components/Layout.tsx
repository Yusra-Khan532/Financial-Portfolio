import { AdminViewStrip, AdminViewSwitch } from "./AdminViewSwitch";
import { ExtensionBanner } from "./ExtensionBanner";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { initDepth } from "../lib/depth";
import { ErrorBoundary } from "./ErrorBoundary";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import { COMPANY } from "../content/site";
import { useUI } from "../lib/ui";
import { Icon } from "../lib/icons";
import { SocialFollow } from "./SocialFollow";
import { Tape } from "./Tape";
import { SearchPalette } from "./SearchPalette";
import { useWarmMyCompanies } from "../lib/mycompanies";
import { AccountNotice, AlertToasts, NotificationBell } from "./Notifications";
import { SystemControl } from "./SystemControl";
import { AssistantLauncher } from "./AssistantLauncher";
import { OPEN_AI } from "./assistantEvents";
import { PageFaqs } from "./PageFaqs";
import { LogoCredit } from "./CoLogo";
import { EnquiryProvider, useEnquiry } from "./Enquiry";
import { InfoProvider } from "./Info";
import { DEMO } from "../lib/demo";
import { useAuth } from "../lib/auth";
import { MORE, PRICING, SECTIONS, isHere, isNew, offeredTo, sectionHere, showsTape, type NavSection } from "../lib/nav";
import { useInShell } from "../lib/shellPresence";
import { useIsGold } from "../lib/planGate";
import { usePlanLocked } from "./Gate";
import { versionLine } from "../lib/version";
import { HelpActions, PageFeedbackHost } from "./PageFeedback";
import "../styles/ai-top.css";
import { buttonClass } from "./ui";
import { WordOfDayButton, WordOfDayMenuItem, useWodInMenu } from "./WordOfDay";
import { SheetTools } from "./SheetTools";
import { HubChips, MobileMenu, MobileTabs, PhoneFootLinks, ToolsButton } from "./mobile/MobileApp";
import { desktopSiteOn, setDesktopSite } from "../lib/mobileNav";
import { useNotices } from "../lib/alerts";
import { TopNav } from "./nav/TopNav";
import { AccountMenu, UpgradeButton } from "./nav/Account";
import { NavToast, OPEN_SEARCH, TipLayer, openSearch, useNavPosition, type SearchTab } from "./nav/parts";
import { searchWords, showsChip, useHeaderFit } from "./nav/headerFit";
import { useRouteTop } from "../lib/keepPlace";
import { InfoButton } from "./InfoButton";
import { blogLinkShown, useBlogLive } from "../lib/blogLive";
const PREVIEW_NAME = { basic: "Free", silver: "Paid", gold: "Gold" } as const;   // task #410: the demo preview's tiers, in the new plan words

/** One header dropdown, built from lib/nav.ts. Task #471 (the team, 28 Nov 2026: "remove these arrows from the header in home page"): the button is the
 *  menu's name only, with no down arrow; it still opens its menu on a click, a tap, Enter or Space, and says so with aria-haspopup and aria-expanded. */
export function Menu({ m, open, setOpen, path, extra }: { m: NavSection; open: boolean; setOpen: (v: string | null) => void; path: string; extra?: React.ReactNode }) {
  const here = sectionHere(path, m);
  const goldLocked = usePlanLocked("gold");   // task #542 item 16: a menu's Gold tag only for a reader whose plan does not include the page
  return (
    <div className="dd" onMouseLeave={() => open && setOpen(null)}>
      <button className={"ddb" + (here ? " hl" : "")} aria-haspopup="true" aria-expanded={open} onClick={() => setOpen(open ? null : m.id)} onKeyDown={(e) => e.key === "Escape" && setOpen(null)}
        onBlur={(e) => { if (!e.currentTarget.parentElement?.contains(e.relatedTarget as Node)) setOpen(null); }}>{m.label}</button>
      <div className={"ddm" + (open ? " open" : "") + (m.wide ? " wide" : "") + (m.id === "more" ? " right" : "") + (m.groups.length === 1 && !m.groups[0].title ? " solo" : "")} role="menu">
        {m.groups.map((g, gi) => (
          <div className="ddg" key={gi}>{g.title && <span className="ddt">{g.title}</span>}{gi === 0 && extra}
            {g.items.map((it, ii) => {
              // task #299 (the team, 21 Nov: "too much content written about each and every feature … provide an i button where a person can hover"):
              // the name only; its line sits behind an i beside the link (a button cannot be inside a link) and shows on hover, keyboard focus or a tap
              const tip = `ddtip-${m.id}-${gi}-${ii}`;
              return <div className="ddr" key={it.to}>
                <Link to={it.to} role="menuitem" className={isHere(path, it) ? "here" : undefined} aria-current={isHere(path, it) ? "page" : undefined} aria-describedby={it.sub ? tip : undefined} onClick={() => setOpen(null)}>
                  <span className="ddi"><Icon name={it.icon} /></span><span><b>{it.label}{it.gold && goldLocked && <em className="gtag"><Icon name="lock" />Gold</em>}{isNew(it) && <em className="nav-new">New</em>}</b></span></Link>
                {it.sub && <span className="ddq"><InfoButton className="ddq-b" label={`What is ${it.label}?`} aria-describedby={tip} tabIndex={-1} />
                  <span role="tooltip" id={tip} className="ddq-t">{it.sub}</span></span>}
              </div>;
            })}</div>
        ))}
      </div>
    </div>
  );
}

function Header({ onSearch }: { onSearch: () => void }) {
  const { theme, toggleTheme, plan, setPlan } = useUI();
  const gold = useIsGold(), goldLocked = usePlanLocked("gold");
  const blog = useBlogLive();   // task #542 item 4: the Blog link only once a post is live
  const sections = useMemo(() => withBlog(forPlan(SECTIONS, gold), blog), [gold, blog]);   // task #100: pages not offered to Gold (none since task #283)
  const more = useMemo(() => withBlog([MORE], blog)[0], [blog]);
  const { user, ready, isAdmin, planKey } = useAuth();
  const [menu, setMenu] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const loc = useLocation();
  const onStock = loc.pathname.startsWith("/stocks/");
  const onDash = loc.pathname === "/dashboard";
  const onAuth = /^\/(login|forgot-password|reset-password|verify-email)(\/|$)/.test(loc.pathname);   // the sign-in pages carry no assistant
  useEffect(() => { setMenu(false); setOpen(null); }, [loc.pathname]);
  useEffect(() => { const o = () => setMenu((m) => !m); addEventListener(OPEN_MENU, o); return () => removeEventListener(OPEN_MENU, o); }, []);
  // Task #310 part D (04-navigation.md, one layer per job): signed in on a page with the left menu, the left menu moves between pages, so the top bar drops
  // its seven menus and keeps the logo, a wider centred search, Ask FinLit AI, theme, notifications and account. Marketing pages and visitors keep the menus.
  const inShell = useInShell(), tool = !!user && inShell;
  // Task #499 (developer file 43, Parts C, F and J): signed in on a page with the menu, the header is the pack's: the menu as a top bar when the member moved
  // it there; the search sized to the room left (headerFit); for Free members an Upgrade button; the Word of the Day as an icon; theme, notifications,
  // Ask FinLit AI ("Ask AI" in top-bar mode) and the plan avatar with the account menu. Visitors and marketing pages keep their header.
  const { pos } = useNavPosition();
  const topMode = tool && pos === "top", free = !!user && planKey === "free";
  const wrapRef = useRef<HTMLDivElement>(null);
  const fit = useHeaderFit(wrapRef, tool, topMode ? "top" : "side", free);
  const { unread } = useNotices();
  const ai = !onAuth && <button type="button" className={buttonClass("secondary", "md", "ai-top")} onClick={() => dispatchEvent(new Event(OPEN_AI))} aria-label="Ask FinLit AI" aria-haspopup="dialog"><Icon name="spark" /><span>{topMode ? "Ask AI" : "Ask FinLit AI"}</span></button>;
  const wod = !onAuth && <WordOfDayButton resetKey={`${user?.id ?? ""}|${tool}|${isAdmin}|${ready}`} icon={tool} />;
  const wodInMenu = useWodInMenu();   // task #315: in the band where even the tightened book does not fit, it is the first item of "More"   // task #315: just before Ask FinLit AI, on every page but the sign-in pages
  const mode = topMode ? "top" : "side";
  const find = tool
    ? <button className="search nv-search" onClick={onSearch} aria-label="Search stocks, mutual funds, ETFs, news and pages" aria-keyshortcuts="Control+K" aria-haspopup="dialog" style={{ "--nv-sw": `${fit.sw}px` } as React.CSSProperties}>
        <Icon name="search" /><span className="t">{fit.desktop ? searchWords(mode, fit.level, fit.sw) : "Search for a company"}</span>{fit.desktop && showsChip(mode, fit.level, fit.sw) && <kbd className="nv-kbd" aria-hidden="true">Ctrl K</kbd>}</button>
    : <button className="search" onClick={onSearch} aria-label="Search stocks" aria-haspopup="dialog"><Icon name="search" /><span className="t">Search for a company</span></button>;
  return (
    <header className={"top" + (tool ? " top--tool nv-hd" : "")} data-pos={tool ? mode : undefined} data-fit={tool ? fit.level : undefined}>
      <div className="wrap" ref={wrapRef}>
        <Link className="logo" to="/" aria-label="FinLit home"><span className="lg-mark" role="img" aria-label="FinLit Ventures" /></Link>
        {tool ? <>{topMode && <TopNav fold={fit.level >= 1} icons={fit.level >= 5} unread={unread} />}<div className="grow" />{find}{!topMode && <div className="grow" />}{free && <UpgradeButton label={topMode ? fit.level < 2 : fit.level === 0} />}{wod}</> : <>
        <nav className="topnav" aria-label="Site">
          {sections.map((m) => <Menu key={m.id} m={m} open={open === m.id} setOpen={setOpen} path={loc.pathname} />)}
          <NavLink to={PRICING.to} className={({ isActive }) => (isActive ? "hl" : "")}>{PRICING.label}</NavLink>
          <Menu m={more} open={open === MORE.id} setOpen={setOpen} path={loc.pathname} extra={wodInMenu && <WordOfDayMenuItem onPick={() => setOpen(null)} />} />
        </nav>
        <div className="grow" />
        {wod}
        {ai}
        {find}</>}
        {DEMO && onStock && (
          <div className="seg planseg" role="group" aria-label="Preview plan">
            <span className="lbl">Preview</span>
            {(["basic", "silver", "gold"] as const).map((p) => (
              <button key={p} aria-pressed={plan === p} style={{ "--tc": `var(--t-${p})` } as React.CSSProperties} onClick={() => setPlan(p)}><i />{PREVIEW_NAME[p]}</button>
            ))}
          </div>
        )}
        <button className="icon-btn theme-btn" onClick={toggleTheme} aria-label={theme === "light" ? "Switch to dark theme" : "Switch to light theme"}>
          {theme === "light" ? <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z" /></svg>
            : <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>}
        </button>
        {isAdmin && <AdminViewSwitch />}
        {isAdmin && <SystemControl />}
        {user && <NotificationBell />}
        {tool && ai}
        {user ? <AccountMenu /> : ready || DEMO ? (
          <><Link className="btn hide-sm signin-ghost" to="/login">Sign in</Link><Link className="btn primary hide-sm signin" to={DEMO ? "/login" : "/login?mode=signup"}>{DEMO ? "Sign in" : "Start free"}</Link></>
        ) : <span className="signin-ph" aria-hidden="true" />}
        {user ? (onDash ? null : <Link className="btn primary mob-only mob-cta" to="/dashboard">Dashboard</Link>) : (ready || DEMO) ? <Link className="btn primary mob-only mob-cta" to="/login">Sign in</Link> : null}
        <button className="icon-btn burger" aria-label="Menu" aria-expanded={menu} onClick={() => setMenu((m) => !m)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M4 7h16M4 12h16M4 17h16" /></svg></button>
      </div>
      {menu && (
        <nav className="mnav" aria-label="Mobile">
          {user && <div className="mg mg-first"><NavLink to="/dashboard" className="mdash">Dashboard</NavLink></div>}
          {[...sections, more].map((m) => <div key={m.id} className="mg"><span className="mt">{m.label}</span>
            {m.groups.map((g, gi) => <Fragment key={gi}>{g.title && m.id !== "more" && <span className="mt2">{g.title}</span>}{g.title && m.id === "more" && <span className="mt2">{g.title}</span>}
              {g.items.map((it) => <NavLink key={it.to} to={it.to} end={it.end}>{it.label}{it.gold && goldLocked && <em className="gtag"><Icon name="lock" />Gold</em>}{isNew(it) && <em className="nav-new">New</em>}</NavLink>)}</Fragment>)}</div>)}
          <div className="mg mg-help"><span className="mt">Help and feedback</span><HelpActions onPick={() => setMenu(false)} /></div>
          <SheetTools />
          <div className="mg"><NavLink to={PRICING.to}>{PRICING.label}</NavLink>{user ? <><NavLink to="/dashboard">Dashboard</NavLink><NavLink to="/account">Account</NavLink></> : <><Link to="/login">Sign in</Link><Link to="/login?mode=signup" className="gold">Create free account</Link></>}</div>
        </nav>
      )}
    </header>
  );
}

/** The site map without the pages this plan does not get (lib/nav.ts NOT_FOR_GOLD). */
const forPlan = (list: NavSection[], gold: boolean): NavSection[] => gold ? list.map((x) => ({ ...x, groups: x.groups.map((g) => ({ ...g, items: g.items.filter(offeredTo(true)) })) })) : list;
/** The menus without the Blog link while no post is live (task #542 item 4). */
const withBlog = (list: NavSection[], live: boolean): NavSection[] => live ? list : list.map((x) => ({ ...x, groups: x.groups.map((g) => ({ ...g, items: g.items.filter(blogLinkShown(false)) })) }));
const pick = (id: string) => SECTIONS.find((x) => x.id === id)!.groups.flatMap((g) => g.items);
/** Each link once, in order (a page in two menu sections is listed in the first column only once). */
const once = (items: { to: string; label: string }[]) => items.filter((it, i) => items.findIndex((x) => x.to === it.to) === i);
const FOOT: { title: string; items: { to: string; label: string }[] }[] = [
  { title: "Research", items: pick("research") },
  { title: "Markets and news", items: once([...pick("markets"), ...pick("news"), { to: "/premium/markets", label: "Market events & index" }]) },
  { title: "Mutual funds and Workspace", items: once([...pick("funds"), { to: "/fund-score-screener", label: "Mutual Fund Score screener" }, { to: "/funds/compare", label: "Compare mutual funds" }, ...pick("myfinlit")]) },
];

/** The home page's footer: the logo, one line, the disclosure and the main links. Every other page keeps the full footer. */
function SlimFooter() {
  const blog = useBlogLive();
  return (
    <footer className="band foot-slim">
      <div className="wrap">
        <div className="fslim">
          <div><span className="lg-mark" role="img" aria-label="FinLit Ventures" /><h2>Follow the numbers, not the noise.</h2></div>
          <SocialFollow />
        </div>
        <div className="fslim-nav">
          <nav aria-label="Footer"><Link to="/about">About</Link><Link to="/plans">Pricing</Link>{blog && <Link to="/blog">Blog</Link>}<Link to="/faq">FAQs</Link><Link to="/browser-extension">Browser extension</Link><Link to="/contact">Contact</Link><Link to="/legal/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><Link to="/legal/disclosures">Disclosures</Link><Link to="/status">Status</Link></nav>
        </div>
        <PhoneFootLinks />
        <SocialFollow phone />
        {desktopSiteOn() && <p className="ma-back"><button type="button" className="btn" onClick={() => setDesktopSite(false)}>Back to the mobile site</button></p>}
        <div className="ffine"><span>{COMPANY.disclaimer} Market data may be delayed. Past performance does not indicate future results.</span><span>© {new Date().getFullYear()} {COMPANY.name}</span></div>
      </div>
    </footer>
  );
}

function Footer() {
  const enquire = useEnquiry();
  const { user } = useAuth();
  const gold = useIsGold();
  const blog = useBlogLive();
  if (useLocation().pathname === "/") return <SlimFooter />;
  return (
    <footer className="band">
      <div className="wrap">
        <div className="fcta">
          <div><span className="lg-mark" role="img" aria-label="FinLit Ventures" style={{ marginBottom: 18 }} /><h2>Follow the numbers, not the noise.</h2>{!user && <p>Open a free account to follow stocks, set alerts and read the research reports we have built so far.</p>}</div>
          <div className="cta-row">{!user && <Link className="btn primary" to="/login?mode=signup">Create free account</Link>}<button className="btn" onClick={() => enquire()}>Talk to the team</button><HelpActions className="btn foot-help" /></div>
        </div>
        <div className="fcols fcols5">
          <div className="fbrand"><b>{COMPANY.name}</b><p>Research and tools for Indian stocks and funds.</p>
            <a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a><SocialFollow /></div>
          {FOOT.map((col) => <div key={col.title}><b>{col.title}</b>{col.items.filter(offeredTo(gold)).filter(blogLinkShown(blog)).map((it) => <Link key={it.to} to={it.to}>{it.label}</Link>)}</div>)}
          <div><b>Company</b><Link to="/about">About</Link><Link to="/why-we-exist">Why we exist</Link><Link to="/browser-extension">Browser extension</Link><Link to="/services">Services</Link><Link to="/plans">Pricing</Link>{blog && <Link to="/blog">Blog</Link>}<Link to="/forum">Discussion forums</Link><Link to="/companies">All companies</Link><Link to="/glossary">Glossary</Link><Link to="/faq">FAQs</Link><Link to="/mcp">Connect AI</Link><Link to="/contact">Contact</Link>
            <Link to="/legal/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><Link to="/legal/disclosures">Research disclosures</Link><Link to="/status">Status</Link>{!user && <Link to="/login">Sign in</Link>}</div>
        </div>
        <PhoneFootLinks />
        <SocialFollow phone />
        {desktopSiteOn() && <p className="ma-back"><button type="button" className="btn" onClick={() => setDesktopSite(false)}>Back to the mobile site</button></p>}
        <div className="ffine">
          <span>{COMPANY.disclaimer} Market data may be delayed. Past performance does not indicate future results.</span>
          <span>© {new Date().getFullYear()} {COMPANY.name}<br /><span className="ver" title="Quote this when you contact support">{versionLine()}</span><br /><Link to="/legal/terms">Terms</Link> · <Link to="/legal/privacy">Privacy</Link> · <Link to="/legal/disclosures">Disclosures</Link><LogoCredit /></span>
        </div>
      </div>
    </footer>
  );
}

const OPEN_MENU = "finlit:open-menu";

export function Layout() {
  useWarmMyCompanies();
  const [search, setSearch] = useState(false);
  const [searchTab, setSearchTab] = useState<{ tab: SearchTab; n: number }>({ tab: "all", n: 0 });   // task #499: which tab it opens on (Ctrl / and "Find a page": Pages)
  const loc = useLocation();
  const onAuth = /^\/(login|forgot-password|reset-password|verify-email)(\/|$)/.test(loc.pathname);   // the floating assistant would sit on top of the sign-up form
  useRouteTop();   // a new address opens at the top, unless the page asked to keep its place for it (task #505: Discover's view tabs, lib/keepPlace.ts)
  useEffect(() => initDepth(), []);
  useEffect(() => {
    // soft glow that follows the pointer on cards (one delegated listener)
    const mv = (e: PointerEvent) => {
      const el = (e.target as Element | null)?.closest<HTMLElement>(".feat, .bt .spot, .card, .mk-tile"); if (!el) return;
      const r = el.getBoundingClientRect(); el.style.setProperty("--mx", `${e.clientX - r.left}px`); el.style.setProperty("--my", `${e.clientY - r.top}px`);
    };
    document.addEventListener("pointermove", mv, { passive: true });
    return () => document.removeEventListener("pointermove", mv);
  }, []);
  // every way in (the header's box, the dashboard's "Find a stock" box, All pages' "Find a page", the shortcuts) is one event, so open menus close too
  useEffect(() => {
    const o = (e: Event) => { const tab: SearchTab = (e as CustomEvent<{ tab?: SearchTab }>).detail?.tab === "pages" ? "pages" : "all"; setSearchTab((x) => ({ tab, n: x.n + 1 })); setSearch(true); };
    addEventListener(OPEN_SEARCH, o); return () => removeEventListener(OPEN_SEARCH, o);
  }, []);
  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      const typing = /input|textarea|select/i.test((document.activeElement as HTMLElement | null)?.tagName || "");
      // task #499 (developer file 43, Part I): Ctrl K (Cmd K on a Mac) opens search on All, Ctrl / on Pages, wherever the focus is on the page
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openSearch("all"); }
      else if ((e.ctrlKey || e.metaKey) && (e.key === "/" || e.code === "Slash")) { e.preventDefault(); openSearch("pages"); }
      else if (e.key === "/" && !typing) { e.preventDefault(); openSearch("all"); }
    };
    addEventListener("keydown", k); return () => removeEventListener("keydown", k);
  }, []);
  const bare = ["/login", "/forgot-password", "/reset-password", "/verify-email"].includes(loc.pathname);
  return (
    <InfoProvider>
      <EnquiryProvider>
        <a className="skip" href="#main">Skip to content</a>
        {DEMO && <div className="demo-bar" role="note"><b>Demo preview</b> · saved sample data, no servers. Forms are not sent. The live site loads every stock.</div>}
        {showsTape(loc.pathname) && <Tape />}
        <Header onSearch={() => openSearch("all")} />
        {!bare && <ExtensionBanner />}
        <AdminViewStrip />
        <main id="main">{!bare && <HubChips />}{!onAuth && <AccountNotice />}<ErrorBoundary key={loc.pathname}><Outlet /></ErrorBoundary><PageFaqs /></main>
        {!bare && <Footer />}
        <SearchPalette open={search} onClose={() => setSearch(false)} tab={searchTab.tab} req={searchTab.n} />
        <AlertToasts />
        <NavToast />
        <TipLayer />
        {!onAuth && <AssistantLauncher />}
        {!bare && <PageFeedbackHost />}
        {!bare && <><MobileTabs /><MobileMenu /><ToolsButton /></>}
      </EnquiryProvider>
    </InfoProvider>
  );
}
