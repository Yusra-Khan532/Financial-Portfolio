import { AdminViewStrip } from "./AdminViewSwitch";
import { LOCKUP_DARK, lockupWidth } from "./brandLogo";
import { ExtensionBanner } from "./ExtensionBanner";
import { Suspense, lazy, useEffect, useState, type ReactNode } from "react";
import { useMedia } from "./header/shared";   // task #624 (MF-04): Suspense, so a page that is still loading waits inside the header and menus
import { initDepth } from "../lib/depth";
import { ErrorBoundary } from "./ErrorBoundary";
import { Link, Outlet, useLocation } from "react-router";
import { COMPANY, REGISTERED } from "../content/site";
import { SocialFollow } from "./SocialFollow";
import { Tape } from "./Tape";
import { SearchPalette } from "./SearchPalette";
import { useWarmMyCompanies } from "../lib/mycompanies";
import { AccountNotice, AlertToasts } from "./Notifications";
import { startTapTitles } from "../lib/tapTitle";   // task #660 (F5)
import { AssistantLauncher } from "./AssistantLauncher";
// S6 (task #666): "Questions about this page" sits at the foot of every page, so its code and the site's question sets (about 24 KB compressed) load
// after the first view instead of in it; the box draws the moment they arrive, below the page.
const PageFaqs = lazy(() => import("./PageFaqs").then((m) => ({ default: m.PageFaqs })));
import { PageLoading } from "./LogoLoader";
import { PageDisclaimer } from "./PageDisclaimer";   // tasks #593 / #627: the Disclaimer drop-down under every feature page
import { LogoCredit } from "./CoLogo";
import { EnquiryProvider, useEnquiry } from "./Enquiry";
import { InfoProvider } from "./Info";
import { DEMO } from "../lib/demo";
import { useAuth } from "../lib/auth";
import { HEADER_MENUS, offeredTo, showsTape } from "../lib/nav";
import { useIsGold } from "../lib/planGate";
import { versionLine } from "../lib/version";
import { FeedbackTab, PageFeedbackHost } from "./PageFeedback";
import "../styles/ai-top.css";
import "../styles/footer725.css";   // task #725 (changes 40 and 54): the full footer's six columns and premium look   // the footer's help button and the dashboard's questions (task #553: its header rules are gone)
import { HubChips, LandingFootLinks, PhoneFootLinks, ToolsButton } from "./mobile/MobileApp";
import { desktopSiteOn, setDesktopSite } from "../lib/mobileNav";
import { useDisabledWhy } from "./DisabledWhy";
import { NavToast, OPEN_SEARCH, TipLayer, openSearch, type SearchTab } from "./nav/parts";
import { useRouteTop } from "../lib/keepPlace";
import { SiteHeader } from "./header/SiteHeader";
import { PhoneMenu } from "./header/PhoneMenu";
import { BottomBar } from "./header/BottomBar";
import { StuckBars } from "./StuckBars";
import { OnScreen } from "./OnScreen";
import { PinnedTables } from "./PinnedTables";
import { CookieBanner, CookieSettingsLink } from "./CookieBanner";
import { AnalyticsPageViews } from "../lib/analytics";

/* Task #553 (developer files of 6 Dec 2026, 02-header): the old header (its Menu dropdowns, the members' tool bar with the top-bar row and the fitted
   search, the phone's burger sheet) is replaced by the one header of every page, components/header/SiteHeader; the phone's bottom tabs and Menu sheet by
   the header's BottomBar and PhoneMenu. The footer's columns are read from the same menus (lib/nav HEADER_MENUS). */
const pick = (id: string) => HEADER_MENUS.find((m) => m.id === id)!.cols.flat().flatMap((g) => g.items);
/** Each link once, in order (a page in two menu sections is listed in the first column only once). */
const once = (items: { to: string; label: string }[]) => items.filter((it, i) => items.findIndex((x) => x.to === it.to) === i);
// task #725 (company report pack of 14 Dec 2026, changes 40 and 54): Research is split into Research and "Tools and calculators" (the calculators, Reverse
// valuation, Chart builder, Correlation charts and Compare companies), so the six columns are about the same length.
const TOOL = /calculator|Reverse valuation|Chart builder|Correlation charts|Compare companies/i;
const FOOT: { title: string; items: { to: string; label: string }[] }[] = [
  { title: "Research", items: once(pick("research")).filter((it) => !TOOL.test(it.label)) },
  { title: "Tools and calculators", items: once(pick("research")).filter((it) => TOOL.test(it.label)) },
  { title: "Markets and news", items: once([...pick("markets"), ...pick("news")]) },
  { title: "Mutual funds and Workspace", items: once([...pick("funds"), { to: "/fund-score-screener", label: "Mutual Fund Score screener" }, { to: "/funds/compare", label: "Compare mutual funds" }, ...pick("mine")]) },
];

/** Task #553: the footer's logo is the lockup (finlit-lockup-dark.svg; task #900: made from the team's PNGs): the footer is dark in both themes, so the
 *  version with the light words is the one with the contrast. 48 px high (40 on the home page), its width from the file's width : height. */
function FootLogo({ small = false }: { small?: boolean }) {
  return <img className={"flh-flogo" + (small ? " is-small" : "")} src={LOCKUP_DARK} alt="FinLit Ventures" width={lockupWidth(small ? 40 : 48)} height={small ? 40 : 48} loading="lazy" decoding="async" />;
}

/** The home page's footer: the logo, one line, the disclosure and the main links. Every other page keeps the full footer. Task #553: "Pricing" reads "Plans".
 *  Task #926 (the redesign): Plans, For business and Compare FinLit open the landing page's own views, and the disclaimer is one small dropdown (one per
 *  view), which every "Disclaimer" tag on a product picture opens (landing/r926/behaviour.js). */
function SlimFooter() {
  return (
    <footer className="band foot-slim">
      <div className="wrap">
        <div className="fslim">
          <div><FootLogo small /><h2>Follow the numbers, not the noise</h2></div>
          <SocialFollow />
        </div>
        <div className="fslim-nav">
          <nav aria-label="Footer"><Link to="/about">About</Link><LandingFootLinks /><Link to="/blog">Blog</Link><Link to="/faq">FAQs</Link><Link to="/browser-extension">Browser extension</Link><Link to="/contact">Contact</Link><Link to="/legal/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><CookieSettingsLink /><Link to="/legal/cookies">Cookie policy</Link><Link to="/legal/refunds">Refunds</Link><Link to="/legal/disclaimer">Disclaimer</Link><Link to="/legal/disclosures">Disclosures</Link><Link to="/status">Status</Link></nav>
        </div>
        <PhoneFootLinks landing />
        <SocialFollow phone />
        {desktopSiteOn() && <p className="ma-back"><button type="button" className="btn" onClick={() => setDesktopSite(false)}>Back to the mobile site</button></p>}
        <div className="ffine"><details className="fx-dd" data-nosnippet=""><summary><span className="fx-dd-k">Disclaimer</span><span className="fx-dd-s">Information only · Not investment advice · An educational research platform</span><svg className="fx-dd-c" aria-hidden="true" viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 8l5 5 5-5"/></svg></summary>
          <div className="fx-dd-b">
            <p>FinLit is an educational research platform. Everything on this site is for information and education only and is not investment advice, a recommendation, or an offer to buy or sell any security.</p>
            <p>FinLit Ventures is a technology company and is not registered with SEBI or AMFI. FinLit scores are research indicators, not promises of returns or buy or sell calls.</p>
            <p>Screens on this page are samples for illustration. Company figures and scores are dated examples from FinLit’s research database; portfolio, alert and chart figures are example data.</p>
            <p>Market data may be delayed. Past performance does not indicate future results. Investments in securities markets are subject to market risks; read all related documents carefully, and do your own research or consult a qualified adviser before investing.</p>
          </div></details><span data-nosnippet="">© {new Date().getFullYear()} {REGISTERED.name} · CIN {REGISTERED.cin}</span></div>
      </div>
    </footer>
  );
}

function Footer() {
  const enquire = useEnquiry();
  const { user } = useAuth();
  const gold = useIsGold();
  const phone = useMedia("(max-width: 860px)");
  if (useLocation().pathname === "/") return <SlimFooter />;
  // task #660 (P20): each link once. On a phone the six groups are closed headings (they were all open, over a second list of the same links)
  const cols: [string, ReactNode][] = [
    ...FOOT.map((col): [string, ReactNode] => [col.title, col.items.filter(offeredTo(gold)).map((it) => <Link key={it.to} to={it.to}>{it.label}</Link>)]),
    ["Company", <><Link to="/about">About</Link><Link to="/why-we-exist">Why we exist</Link><Link to="/browser-extension">Browser extension</Link><Link to="/services">Services</Link><Link to="/plans">Plans</Link><Link to="/blog">Blog</Link><Link to="/forum">Discussion forums</Link><Link to="/companies">All companies</Link><Link to="/contact">Contact</Link>{!user && <Link to="/login">Sign in</Link>}</>],
    ["Help and legal", <><Link to="/calculators">Calculators</Link><Link to="/glossary">Glossary</Link><Link to="/methodology">Methodology</Link><Link to="/editorial-policy">Editorial policy</Link><Link to="/corrections">Corrections</Link><Link to="/data-sources">Data sources</Link><Link to="/faq">FAQs</Link>
            <Link to="/legal/terms">Terms</Link><Link to="/legal/privacy">Privacy</Link><CookieSettingsLink /><Link to="/legal/cookies">Cookie policy</Link><Link to="/legal/refunds">Refunds</Link><Link to="/legal/disclaimer">Disclaimer</Link><Link to="/legal/disclosures">Research disclosures</Link><Link to="/status">Status</Link></>],
  ];
  return (
    // task #725 (changes 40 and 54): a soft gold glow, gold headings with a fine line, gold hover and a boxed legal note (styles/footer725.css); the brand
    // line, the e-mail and the LinkedIn / Instagram buttons sit in the top card next to "Talk to the team", and six link groups sit side by side in one row
    <footer className="band fx-foot fx-foot2">
      <div className="wrap">
        <div className="fcta">
          <div><FootLogo /><h2>Follow the numbers, not the noise</h2>{!user && <p>Open a free account to follow stocks, set alerts and read the research reports we have built so far.</p>}
            <p className="fx-ftag">Research and tools for Indian stocks and funds.</p></div>
          <div className="cta-row fx-frow"><div className="fx-fbtns">{!user && <Link className="btn primary" to="/login?mode=signup">Create free account</Link>}<button className="btn" onClick={() => enquire()}>Talk to the team</button></div>
            <div className="fx-fcontact"><a href={`mailto:${COMPANY.email}`}>{COMPANY.email}</a><SocialFollow /></div></div>
        </div>
        <div className="fcols fx-fcols fx-f6">
          {cols.map(([title, links]) => (phone ? <details key={title} className="fx-fold"><summary>{title}</summary><div>{links}</div></details> : <div key={title}><b>{title}</b>{links}</div>))}
        </div>
        <SocialFollow phone />
        {desktopSiteOn() && <p className="ma-back"><button type="button" className="btn" onClick={() => setDesktopSite(false)}>Back to the mobile site</button></p>}
        <div className="ffine">
          <span data-nosnippet="">{COMPANY.disclaimer} Market data may be delayed. Past performance does not indicate future results.</span>
          <span><span data-nosnippet="">© {new Date().getFullYear()} {REGISTERED.name}<br />CIN {REGISTERED.cin}</span><br /><span className="ver" title="Quote this when you contact support">{versionLine()}</span><LogoCredit /></span>
        </div>
      </div>
    </footer>
  );
}

/** Task #659 (fault 15): the pages that warm no company reports while they load (their own list comes first). */
export const SCREENER_PAGES = /^\/(advanced-score-screener|screener)(\/|$)/;

export function Layout() {
  const here = useLocation().pathname;
  useWarmMyCompanies(!SCREENER_PAGES.test(here));   // task #659 (fault 15): the screener loads no unrelated company reports
  const [search, setSearch] = useState(false);
  const [searchTab, setSearchTab] = useState<{ tab: SearchTab; n: number }>({ tab: "all", n: 0 });   // task #499: which tab it opens on (Ctrl / and "Find a page": Pages)
  const loc = useLocation();
  const onAuth = /^\/(login|forgot-password|reset-password|verify-email)(\/|$)/.test(loc.pathname);
  useDisabledWhy();   // task #660 (GS-7): on a touch screen a tap on a switched-off button shows its reason
  useRouteTop();   // a new address opens at the top, unless the page asked to keep its place for it (task #505: Discover's view tabs, lib/keepPlace.ts)
  useEffect(() => startTapTitles(), []);   // task #660 (F5): a tap opens the notes that only a mouse could open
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
        {DEMO && <div className="demo-bar" role="note"><b>Demo preview</b> · Saved sample data, no servers. Forms are not sent. The live site loads every stock.</div>}
        {showsTape(loc.pathname) && <Tape />}
        <SiteHeader onSearch={() => openSearch("all")} />
        {!bare && <ExtensionBanner />}
        <AdminViewStrip />
        <main id="main">{!bare && <HubChips />}{!onAuth && <AccountNotice />}<ErrorBoundary key={loc.pathname}><Suspense fallback={<PageLoading label="Loading the page" route />}><Outlet /></Suspense></ErrorBoundary><PageDisclaimer /><Suspense fallback={null}><PageFaqs /></Suspense></main>
        {!bare && <Footer />}
        <SearchPalette open={search} onClose={() => setSearch(false)} tab={searchTab.tab} req={searchTab.n} />
        <AlertToasts />
        <NavToast />
        <StuckBars />{/* task #660 (SW-33): on a phone the stuck bars slide away on scroll down and come back on scroll up */}
        <OnScreen />{/* task #660 (SW-30): menus, tips and popovers open fully on screen */}
        <TipLayer />
        <CookieBanner />{/* task #685: the cookie choice; Google Analytics only after Accept (lib/analytics.ts) */}
        <AnalyticsPageViews />
        <PinnedTables />{/* task #660 (SW-29): long tables keep their header row in view */}
        {/* task #553: the sign-in pages have the same visitor bar, Ask FinLit AI included, so the assistant is there too (it draws nothing until asked) */}
        <AssistantLauncher />
        {!bare && <PageFeedbackHost />}
        {!bare && <FeedbackTab />}
        {!bare && <ToolsButton />}
        {/* task #553: on a phone the bottom bar is on every page, the sign-in pages too, and its Menu opens the full-screen phone menu */}
        <BottomBar />
        <PhoneMenu />
      </EnquiryProvider>
    </InfoProvider>
  );
}
