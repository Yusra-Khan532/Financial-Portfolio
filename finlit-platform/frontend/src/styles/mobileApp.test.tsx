// @vitest-environment jsdom
// The phone app (docs/MOBILE-APP.md, owner 25 Nov 2026), locked in:
// - under 860px the site draws an app: a small top bar with a search box, five bottom tabs (Home, Markets, Discover, Portfolio, Menu), section chips
//   on each tab's pages, a Menu sheet with every page, a floating Tools button (the team's suggestion) and a one-line footer; above 860px none of it,
//   so "Desktop site" in a phone browser (about 980px wide) shows the desktop site;
// - task #553 (developer files of 6 Dec 2026, HEADER-SPEC "Phone"): the top bar, the five tabs and the Menu sheet are the one header's (components/header):
//   the 56px phone header, the bottom bar Home · Research · Markets · Portfolio · Menu (760px and narrower) and the full-screen phone menu;
// - the questions of a page fold into one row on a phone;
// - "/" on a phone opens Markets today for a visitor; /markets and /tools exist.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

let signedIn = false;
vi.mock("../lib/auth", () => {
  const authState = () => ({ user: signedIn ? { email: "a@b.c", name: "Asha" } : null, isAdmin: false, ready: true, signOut: vi.fn() });
  return { useAuth: authState, useAuthMaybe: authState };
});   // task #660 (37-g4): the bottom bar reads useAuthMaybe
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ theme: "light", toggleTheme: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/planGate", () => ({ useIsGold: () => false }));
vi.mock("../components/PageFeedback", () => ({ HelpActions: () => <button type="button">Report a problem</button> }));
vi.mock("../components/SystemControl", () => ({ SystemControl: () => null }));

import { HUBS, MOST_USED, TOOL_GROUPS, chipFor, tabFor, tabHome, toolsList } from "../lib/mobileNav";
import { HubChips, ToolsButton } from "../components/mobile/MobileApp";
import { BottomBar } from "../components/header/BottomBar";
import { OPEN_PHONE_MENU, PhoneMenu } from "../components/header/PhoneMenu";
import { OPEN_SEARCH } from "../components/nav/parts";
import { MENU } from "../lib/nav";

const SRC = join(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const css = read("styles/mobile-app.css").replace(/\/\*[\s\S]*?\*\//g, "");
const at = (path: string, ui: React.ReactNode) => render(<MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>);

beforeEach(() => { signedIn = false; localStorage.clear(); });
afterEach(() => { cleanup(); });

describe("which tab and chip a page lights", () => {
  it("Home for / and the dashboard; Markets, Discover and Portfolio for their pages; the longest address wins", () => {
    expect(tabFor("/")).toBe("home");
    expect(tabFor("/dashboard")).toBe("home");
    expect(chipFor("/sectors/rotation")?.chip.label).toBe("Rotation");
    expect(chipFor("/sectors/banks")?.chip.label).toBe("Sectors");
    expect(chipFor("/ipo/123")?.chip.label).toBe("IPO");
    expect(chipFor("/funds/120503")?.chip.label).toBe("Mutual funds");
    expect(chipFor("/etfs/NIFTYBEES")?.chip.label).toBe("ETFs");
    expect(chipFor("/stocks/RELIANCE")?.chip.label).toBe("All tools");
    expect(tabFor("/stocks/RELIANCE")).toBe("discover");
    expect(tabFor("/holdings")).toBe("folio");
    expect(tabFor("/about")).toBeNull();
    expect(tabFor("/plans")).toBeNull();
  });
  it("each tab opens its first chip; Home is the landing page for everyone (owner, 25 Nov 2026: the landing first)", () => {
    expect(tabHome("home")).toBe("/");
    expect(tabHome("markets")).toBe("/markets");
    expect(tabHome("discover")).toBe("/screener");
    expect(tabHome("folio")).toBe("/watchlist");
  });
  it("every chip and every Most used page is a real page of the site (in the menu, or one of the two new phone pages)", () => {
    const known = new Set([...MENU.flatMap((g) => g.items.map((i) => i.to)), "/markets", "/tools", "/premium/markets"]);
    for (const tab of Object.values(HUBS)) for (const c of tab) expect(known.has(c.to), c.to).toBe(true);
    for (const m of MOST_USED) expect(known.has(m.to), m.to).toBe(true);
    const app = read("App.tsx");
    expect(app).toMatch(/<Route path="markets" element=\{<MarketsToday \/>\} \/>/);
    expect(app).toMatch(/<Route path="tools" element=\{<AllToolsPage \/>\} \/>/);
    expect(app).toMatch(/<Route index element=\{<Home \/>\} \/>/);   // the landing page first, at every width
    expect(app).not.toContain("<MarketsToday home />");
    const home = read("pages/Home.tsx");
    expect(home).toContain("<Landing926 tour={tour}");   // task #926: the doors are in the page's own markup, a member's first one added by Landing926
    const doors = read("landing/r926/page.html").split('class="ma-doors"')[1].split("</nav>")[0];
    for (const m of doors.matchAll(/href="([^"#]+)/g)) expect(known.has(m[1]) || m[1].startsWith("/login"), m[1]).toBe(true);
    expect(read("landing/r926/Landing926.tsx")).toContain('d.className = "ma-door ma-door--me";');
  });
  it("All tools lists every group of tools from the menus", () => {
    expect(TOOL_GROUPS.map((g) => g.title)).toEqual(["Find stocks", "Analyse a company", "Compare & chart", "Valuation & SIP calculators", "Markets & economy", "Mutual funds & ETFs"]);
  });
});

describe("the Tools button's list", () => {
  it("on a company page: that company's tools first, then the fixed tools, at most 7 rows, nothing twice", () => {
    const l = toolsList("/stocks/RELIANCE");
    expect(l.slice(0, 5).map((t) => t.label)).toEqual(["Compare RELIANCE", "Prism report: RELIANCE", "DCF value of RELIANCE", "Stress Lab: RELIANCE", "Set an alert on RELIANCE"]);
    expect(l.slice(0, 5).every((t) => t.here)).toBe(true);
    expect(l).toHaveLength(7);
    expect(l.map((t) => t.label)).not.toContain("FinLit Prism");   // the company's Prism report is already there
    expect(l.map((t) => t.label)).not.toContain("Compare companies");
    expect(l[0].to).toBe("/compare?c=RELIANCE");
    expect(l[2].to).toBe("/dcf-calculator?sym=RELIANCE");
  });
  it("elsewhere: the fixed tools in a fixed order, without the page you are on", () => {
    expect(toolsList("/").map((t) => t.label)).toEqual(["Stock screener", "Compare companies", "FinLit Prism", "Sector Pulse", "IPO", "SIP calculator", "Alerts"]);
    expect(toolsList("/ipo").map((t) => t.label)).not.toContain("IPO");
    expect(toolsList("/sectors")[0].label).toBe("How to read Sector Pulse");
  });
});

describe("the bottom bar (task #553: Home · Research · Markets · Portfolio · Menu)", () => {
  it("Home, Research, Markets, Portfolio and Menu; the tab of the page's section is lit (aria-current); Menu opens the phone menu", () => {
    at("/sectors", <><BottomBar /><PhoneMenu /></>);
    const nav = screen.getByRole("navigation", { name: "Quick links" });
    expect([...nav.querySelectorAll(".flh-bbt")].map((e) => e.textContent)).toEqual(["Home", "Research", "Markets", "Portfolio", "Menu"]);
    expect(nav.querySelector('[aria-current="page"]')?.textContent).toBe("Research");   // the sector pages are Research's
    expect(nav.querySelector('a[href="/markets"]')).toBeTruthy();
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    expect(screen.getByRole("dialog", { name: "Menu" })).toBeTruthy();
  });
  it("a member's Home tab opens the landing page too; the dashboard lights Portfolio", () => {
    signedIn = true;
    at("/dashboard", <BottomBar />);
    const nav = screen.getByRole("navigation", { name: "Quick links" });
    expect(nav.querySelector(".flh-bbt")?.getAttribute("href")).toBe("/");
    expect(nav.querySelector('[aria-current="page"]')?.textContent).toBe("Portfolio");
  });
});

describe("the section chips", () => {
  it("on a Markets page: Today, Sectors, Rotation, IPO, Results, FII & DII, News, Concalls, Economy, Events; the page's chip is lit", () => {
    at("/sectors/rotation", <HubChips />);
    const row = screen.getByRole("navigation", { name: "Markets sections" });
    expect([...row.querySelectorAll(".ma-chip")].map((e) => e.textContent)).toEqual(["Today", "Sectors", "Rotation", "IPO", "Results", "FII & DII", "News", "Concalls", "Economy", "Events"]);
    expect(row.querySelector('.ma-chip[aria-current="page"]')?.textContent).toBe("Rotation");
  });
  it("none on a page outside the four tabs", () => {
    at("/about", <HubChips />);
    expect(screen.queryByRole("navigation")).toBeNull();
  });
});

describe("the phone menu (task #553: it replaces the Menu sheet)", () => {
  const open = () => { act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); }); return screen.getByRole("dialog", { name: "Menu" }); };
  it("a visitor: Sign in, Start free, the theme and Tools button switches, every page of the menus by section, Desktop site", () => {
    at("/", <PhoneMenu />);
    const d = open();
    expect(screen.getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/login");
    expect(screen.getByRole("link", { name: "Start free" }).getAttribute("href")).toBe("/login?mode=signup");
    expect(screen.getByRole("switch", { name: /Dark theme/ })).toBeTruthy();
    expect(screen.getByRole("switch", { name: /Tools button/ }).getAttribute("aria-checked")).toBe("true");
    const seen = new Set<string>();
    for (const h of [...d.querySelectorAll<HTMLButtonElement>(".flh-pms-h")]) {   // one section open at a time
      fireEvent.click(h);
      for (const a of d.querySelectorAll(".flh-pms a")) seen.add(a.getAttribute("href")!);
    }
    for (const g of MENU) for (const it of g.items) expect(seen.has(it.to), it.to).toBe(true);
    expect(seen.has("/blog"), "founder, 6 Dec 2026: Insights & blog is listed with no posts too").toBe(true);
    expect(d.textContent).toContain("Desktop site");
    expect(d.textContent).toContain("not investment advice");
  });
  it("the Tools button switch hides the button and is remembered", () => {
    at("/", <><PhoneMenu /><ToolsButton /></>);
    expect(screen.getByRole("button", { name: "Tools" })).toBeTruthy();
    open();
    fireEvent.click(screen.getByRole("switch", { name: /Tools button/ }));
    expect(screen.queryByRole("button", { name: "Tools" })).toBeNull();
    expect(localStorage.getItem("finlit.tools.button")).toBe("false");
  });
  it("Escape closes it", () => {
    at("/", <PhoneMenu />);
    open();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
  });
});

describe("the Tools button", () => {
  it("closed: one button 'Tools' with aria-expanded=false; open: the list with All tools last; Escape closes and returns focus", () => {
    at("/stocks/RELIANCE", <ToolsButton />);
    const b = screen.getByRole("button", { name: "Tools" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(b.textContent).toBe("");   // task #542 (item 50): an icon only; its name is the aria-label
    fireEvent.click(b);
    expect(b.getAttribute("aria-expanded")).toBe("true");
    const menu = screen.getByRole("menu", { name: "Tools" });
    const items = [...menu.querySelectorAll('[role="menuitem"]')].map((e) => e.textContent);
    expect(items[0]).toBe("Compare RELIANCE");
    expect(items[items.length - 1]).toBe("All tools");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(document.activeElement).toBe(b);
  });
  it("not on the sign-in pages", () => {
    at("/login", <ToolsButton />);
    expect(screen.queryByRole("button", { name: "Tools" })).toBeNull();
  });
});

describe("the styles: phone only, compact, 44px taps", () => {
  it("nothing of the phone app is drawn above 860px", () => {
    expect(css).toMatch(/^\.ma-hub, \.ma-fab, \.ma-fabp, \.ma-scrim, \.ma-foot, \.ma-doors \{ display: none; \}/m);   // task #553: the tabs and the Menu sheet are the header's
    expect(css).toMatch(/@media \(min-width: 761px\) \{ :root \{ --ui-bar-h: 0px; \} \}/);   // 761 to 860px: no bottom bar, so nothing makes room for it
    expect(css).toMatch(/@media \(max-width: 860px\) \{/);
    const main = read("main.tsx");
    expect(main.indexOf('import "./styles/mobile-app.css"')).toBeGreaterThan(main.indexOf('import "./styles/phone310.css"'));
    expect(main.indexOf('import "./styles/mobile-app.css"')).toBeLessThan(main.indexOf('import "./styles/overlay.css"'));
  });
  it("the bottom bar's tabs are 48px taps, the Tools button a 48px round icon (task #542, item 50) 16px from the edge and the bar, chips have a 44px tap area", () => {
    expect(read("styles/flh.css")).toMatch(/\.flh-bb \.flh-bbt \{[^}]*min-height: 48px;/);
    expect(css).toMatch(/\.ma-fab \{[^}]*right: 16px; bottom: calc\(var\(--ui-bar-h\) \+ 16px/);
    expect(css).toMatch(/\.ma-fab \{[^}]*width: 48px; height: 48px; padding: 0; border: 0; border-radius: 50%;/);
    expect(css).not.toMatch(/\.ma-fab \{[^}]*height: 52px;/);   // it was a 52px-high pill with "Tools" written in it, at 820 px too
    expect(css).toMatch(/\.ma-fabp \{[^}]*bottom: calc\(var\(--ui-bar-h\) \+ 16px \+ 48px \+ 10px/);
    expect(css).toMatch(/\.ma-chip::after \{ content: ""; position: absolute; inset: -5px -2px; \}/);
    expect(css).toMatch(/\.ma-fab\.hid \{ transform: translateY\(90px\); opacity: 0; pointer-events: none; \}/);
    expect(css).toMatch(/:root:root footer\.band :is\(\.fcta, \.fcols, \.fslim, \.fslim-nav\) \{ display: none; \}/);
  });
  it("the questions fold into one row on a phone", () => {
    expect(read("components/PageFaqs.tsx")).toMatch(/const phone = typeof matchMedia === "function" && matchMedia\("\(max-width: 860px\)"\)\.matches;\s*if \(pathname === "\/dashboard" \|\| phone\) return \(/);
  });
  it("Desktop site: chosen in the Menu, applied before the first paint, with a way back at the foot of every page", () => {
    expect(read("../public/theme-init.js")).toMatch(/localStorage\.getItem\("finlit-desktop-site"\) === "1"[\s\S]*vp\.setAttribute\("content", "width=1180"\)/);
    expect(read("components/Layout.tsx")).toContain("Back to the mobile site");
  });
});

describe("upgrade round 1: locked parts, the company report's actions, tap areas", () => {
  it("a locked part is one compact card on a phone (no blurred example, no list of points), only when locked", () => {
    expect(css).toMatch(/:root:root \.gate\.is-locked > :not\(\.lock\) \{ display: none; \}/);
    expect(css).toMatch(/:root:root \.gate\.is-locked > \.lock \{ position: static; display: block; padding: 0; \}/);
    expect(css).toMatch(/:root:root \.gate\.is-locked \.lock-card ul \{ display: none; \}/);
    expect(css).not.toMatch(/\.gate:not\(\.is-locked\)/);   // an unlocked part is never touched
  });
  it("the company report's four actions sit two to a row, all in view (the sideways row hid Value (DCF) and Share)", () => {
    expect(css).toMatch(/:root:root main \.hx-acts \.actions \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/);
    expect(css).not.toMatch(/\.hx-acts \.actions \{ flex-wrap: nowrap; overflow-x: auto;/);
  });
  it("small links and buttons get a transparent tap area that moves nothing", () => {
    expect(css).toMatch(/\.dbx-ddb\)::after \{ content: ""; position: absolute; inset: -13px -4px; \}/);
    expect(css).toMatch(/\.feed-sym, \.p4-open, \.p4-ab, \.ccm-name/);
  });
});

describe("upgrade rounds 2 to 5", () => {
  it("round 2: Sector Pulse's backdrop box and controls take less height on a phone", () => {
    expect(css).toMatch(/:root:root main \.sp-side \{ padding: 12px 14px; \}/);
    expect(css).toMatch(/:root:root main \.sp-head-bar \{ margin-top: 12px; padding-top: 12px; gap: 8px 12px; \}/);
  });
  it("round 2: the index cards on Markets today show figures only (their detail page is a Gold page)", () => {
    const page = read("pages/MarketsToday.tsx");
    expect(page).toContain('<div role="listitem" key={x.code} className="mkt-ix">');
    expect(page).not.toContain('to="/premium/markets" className="mkt-ix"');
  });
  it("round 3: the Tools button steps aside while a text box has the focus (the keyboard is open)", () => {
    at("/", <><input aria-label="Name" /><ToolsButton /></>);
    const b = screen.getByRole("button", { name: "Tools" });
    expect(b.className).not.toContain("hid");
    act(() => { screen.getByLabelText("Name").focus(); });
    expect(b.className).toContain("hid");
    act(() => { (document.activeElement as HTMLElement).blur(); });
    expect(b.className).not.toContain("hid");
  });
  it("round 4: Markets today lists the latest filings", () => {
    expect(read("pages/MarketsToday.tsx")).toMatch(/<Sec title="Latest filings" to="\/news" link="All news"><LatestFilings \/><\/Sec>/);
  });
  it("round 5 (task #553): the phone menu's search opens the site's search, whose Pages tab finds every page by name, line, group and alias", async () => {
    const opened = vi.fn();
    addEventListener(OPEN_SEARCH, opened);
    at("/dashboard", <PhoneMenu />);
    act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); });
    fireEvent.click(screen.getByRole("button", { name: "Search companies, funds, indices" }));
    await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
    expect(opened).toHaveBeenCalledTimes(1);
    removeEventListener(OPEN_SEARCH, opened);
  });
});

describe("the installed app's launch screen (owner, 25 Nov 2026: not a white screen at the start; the page's outline since task #961, fix 15)", () => {
  it("Android's launch screen has the outline's own background, so the icon hands over to the page with no white flash", () => {
    const manifest = JSON.parse(read("../public/manifest.webmanifest"));
    const lightBg = /--bg: (#[0-9A-Fa-f]{6});/.exec(read("styles/luxe.css"))![1];
    expect(manifest.background_color.toLowerCase()).toBe(lightBg.toLowerCase());
    expect(manifest.theme_color.toLowerCase()).toBe(lightBg.toLowerCase());
    expect(read("../index.html").toLowerCase()).toContain(`background: var(--bg, ${lightBg.toLowerCase()})`);   // the outline is drawn on that page colour
    expect(read("../index.html")).toContain('<div id="ll-boot"');                                      // and starts with the page's first paint
  });
});


describe("phone audit of 24 Nov 2026: layout faults and the free-account promise", () => {
  it("the Results calendar fits a phone: seven narrow days, counts only, no 780px grid", () => {
    expect(css).toMatch(/:root:root main \.rs-cal \{ min-width: 0; grid-template-columns: repeat\(7, minmax\(0, 1fr\)\);/);
    expect(css).toMatch(/:root:root main \.rs-cal-c :is\(\.rs-cal-x, em, \.rs-cal-w\) \{ display: none; \}/);
    expect(read("components/results/pack/ResultsPack.tsx")).toContain('<span className="rs-cal-w"> {past ? "declared" : "due"}</span>');
  });
  it("Sector Pulse's section bar does not stick over the top bar; Concalls has the page gutter; Markets rows bleed by the 14px gutter", () => {
    expect(css).toMatch(/:root:root main \.sx-nav \{ position: static; \}/);
    expect(css).toMatch(/:root:root main \.page\.ccm \{ padding-left: max\(14px/);
    expect(read("styles/markets-today.css")).toMatch(/@media \(max-width: 860px\) \{ \.mkt-hs \{ margin-inline: -14px; padding-inline: 14px;/);
    expect(read("styles/luxe.css")).toMatch(/\.wrap \{ padding-left: max\(14px/);   // the gutter the bleed matches
  });
  it("no page promises a free watchlist or portfolio while the plan gates put them on a paid plan", async () => {
    const g = await import("../lib/planGates"), nav = await import("../lib/mobileNav");
    const free = nav.freeAccountLine();
    if (g.PLAN_FOR_WATCHLIST !== "basic") expect(free).not.toMatch(/watchlist/i);
    if (g.PLAN_FOR_PORTFOLIO !== "basic") expect(free).not.toMatch(/portfolio/i);
    expect(free).toMatch(/^3 alerts, /);
    if (g.PLAN_FOR_WATCHLIST !== "basic") expect(nav.planAddsLine()).toMatch(/watchlists/);
    for (const f of ["pages/MarketsToday.tsx", "components/mobile/MobileApp.tsx", "pages/Login.tsx", "pages/Home.tsx"]) {
      const src = read(f);
      expect(src).not.toMatch(/free account keeps your watchlist/i);
      expect(src).not.toMatch(/Free account: watchlists/);
      expect(src).not.toMatch(/Watchlists that follow you/);
    }
  });
});
