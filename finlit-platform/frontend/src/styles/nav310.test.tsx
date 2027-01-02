// @vitest-environment jsdom
// Task #310 part D (the 22 Nov pack, 04-navigation.md): one layer per job. These lock the navigation rules in:
// - (task #553: replaced) every page has the one header with its seven menus, signed in or not;
// - the left menu is the same on every tool page, the company report included, in two states with one remembered setting, a rail under 1100px and a
//   sheet under 860px, with Help and feedback at its foot; the current page is aria-current="page" on the --s2 fill;
// - sibling pages are the shared page tabs; section bars use the ui-tab selected colour and show only with four or more sections;
// - the ticker strip only on the dashboard and the Markets pages; the floating dock is gone.
import { prefs } from "../lib/prefs";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/auth", () => { const auth = () => ({ user: { email: "a@b.c" }, isAdmin: false, plan: "gold" }); return { useAuth: auth, useAuthMaybe: auth }; });
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ plan: "gold" }) }));
vi.mock("../lib/screens", () => ({ useSavedScreens: () => [] }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [] }) }));
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
vi.mock("../lib/alerts", () => ({ useAlerts: () => ({ alerts: [] }), useNotices: () => ({ unread: 0 }) }));
vi.mock("../components/Info", () => ({ Info: () => <button type="button" className="info">i</button> }));

import { AppShell } from "../components/AppShell";
import { PageTabs } from "../components/PageTabs";
import { StepsBar } from "../components/StepsBar";
import { SectionNav } from "../components/SectionNav";
import { useInShell } from "../lib/shellPresence";
import { SECTION_BAR_MIN, showsTape } from "../lib/nav";
import { HELP } from "../lib/navMenu";

const SRC = join(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const strip = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, "");
const files = (dir: string, ext: RegExp): string[] => readdirSync(dir).flatMap((f) => { const p = join(dir, f); return statSync(p).isDirectory() ? files(p, ext) : ext.test(f) && !/\.test\./.test(f) ? [p] : []; });

afterEach(() => { cleanup(); localStorage.clear(); });

describe("top bar", () => {
  const layout = read("components/Layout.tsx");
  // Task #553 (developer files of 6 Dec 2026, HEADER-SPEC): one header on every page, members and visitors alike: the seven menus are always there (folded
  // into the menu button at 1265 px and narrower), the side menu stays the in-page menu; the old tool header (top--tool, nv-hd, TopNav) is gone.
  it("every page has the one header with its seven menus, signed in or not; with the side menu on screen it leaves them out", () => {
    expect(layout).toMatch(/<SiteHeader onSearch=\{\(\) => openSearch\("all"\)\} \/>/);
    expect(layout).not.toMatch(/top--tool|nv-hd|<TopNav|className="topnav"/);
    const header = read("components/header/SiteHeader.tsx");
    expect(header).toMatch(/\{HEADER_MENUS\.map\(\(x\) => /);
    expect(header.match(/<header /g)).toHaveLength(1);   // no second header for tool pages
    expect(header).toMatch(/const side = pos === "side" && inShell && desk;/);   // 26 Dec 2026: one menu at a time: while the side menu is on screen the header leaves its seven out
    expect(header).toMatch(/\{!side && <nav className="flh-nav"/);
  });
  it("the account menu does not repeat the left menu's pages (components/nav/Account.tsx, the header's account menu)", () => {
    const acct = read("components/nav/Account.tsx");
    expect(read("components/header/SiteHeader.tsx")).toContain("{member ? <AccountMenu /> : signInLinks}");
    expect(acct).not.toMatch(/to="\/dashboard"|to="\/watchlist"/);
  });
  it("the AppShell says it is on screen, so the header knows (and stops knowing once it is gone)", () => {
    const Probe = () => <i data-testid="p">{String(useInShell())}</i>;
    const r = render(<MemoryRouter initialEntries={["/screener"]}><Probe /><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    expect(screen.getByTestId("p").textContent).toBe("true");
    r.unmount();
    const r2 = render(<Probe />);
    expect(r2.getByTestId("p").textContent).toBe("false");
  });
});

describe("left menu", () => {
  beforeEach(() => { prefs.set({ navPosition: "side" }, true); });   // task #660 (SW-8): the top bar is the default now; the side menu is chosen here
  const shell = read("components/AppShell.tsx");
  it("the company report sits inside AppShell like every other tool page", () => {
    const app = read("App.tsx"), open = app.indexOf("<Route element={<AppShell />}>"), stock = app.indexOf('<Route path="stocks/:symbol" element={<StockPage />} />');
    const close = app.indexOf("</Route>", open);
    expect(open).toBeGreaterThan(0);
    expect(stock).toBeGreaterThan(open);
    expect(stock).toBeLessThan(close);
  });
  it("one remembered choice for every page (the menu position, task #499); the menu from 861px; phones keep their own Menu sheet", () => {
    expect(shell).toContain('DESKTOP_Q = "(min-width: 861px)"');
    expect(shell).toContain("const side = desktop && pos === \"side\";");
    expect(shell).not.toMatch(/side-collapsed|NARROW_Q/);
    const css = strip(read("styles/sidebar.css"));
    expect(css).toMatch(/@media \(min-width: 861px\)/);
    expect(css).not.toMatch(/96[01]px/);
    for (const f of ["styles/account.css", "styles/overlay.css", "styles/pagefaqs.css"]) {
      for (const m of strip(read(f)).matchAll(/@media \(max-width: 960px\) \{([^{}]*\{[^{}]*\})/g)) expect(m[1], f).not.toMatch(/\.shell|\.side\b/);
    }
  });
  it("the current page is aria-current=page (one mark in every menu: green, bold, a line at the left), and the current section is marked in the menu", () => {
    const css = strip(read("styles/nav43.css"));
    expect(css).toMatch(/\.nv-item\.is-current \.nv-row-t \{ color: var\(--pri\); font-weight: 600; \}/);   // 26 Dec 2026: green, with a line at its left, in every menu
    expect(css).toMatch(/\.nv-ri\.is-here \{ color: var\(--pri\); font-weight: 600; \}/);
    render(<MemoryRouter initialEntries={["/sectors"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    const cur = document.querySelectorAll('.nv-rail [aria-current="page"], .nv-rail [aria-current="true"]');
    expect(cur.length).toBe(1);
    expect(cur[0].getAttribute("data-group")).toBe("sectors");   // task #553: the sector pages have their own group
    cleanup();
    render(<MemoryRouter initialEntries={["/stocks/RELIANCE"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    expect(document.querySelector('.nv-rail [aria-current="true"]')?.getAttribute("data-group")).toBe("company");   // the report is "Company report"
    fireEvent.click(screen.getByRole("button", { name: "Analyse a company" }));
    const on = [...document.querySelectorAll('.nv-fly [aria-current="page"]')];
    expect(on.map((a) => a.textContent)).toEqual(["Company report"]);
  });
  it("Plans & help, the side menu's last item, has Raise a Query (its form) and Share feedback (its page)", () => {
    render(<MemoryRouter initialEntries={["/dashboard"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    const b = screen.getByRole("button", { name: "Plans & help" });
    expect(b.getAttribute("aria-expanded")).toBe("false");
    act(() => { fireEvent.click(b); });
    expect(b.getAttribute("aria-expanded")).toBe("true");
    const fly = screen.getByRole("group", { name: "Plans & help" });
    expect([...fly.querySelectorAll("button.nv-row")].map((x) => x.textContent)).toEqual(["Raise a Query"]);
    expect(fly.querySelector('a[href="/feedback"]')).toBeTruthy();
  });
});

describe("page tabs and section bars", () => {
  it("sibling pages are ui-tabs with the current one aria-current=page, left-aligned under the title", () => {
    render(<MemoryRouter initialEntries={["/mf-portfolio"]}><PageTabs set="portfolios" /></MemoryRouter>);
    const nav = screen.getByRole("navigation", { name: "Portfolios" });
    expect(nav.classList.contains("ui-tabs")).toBe(true);
    const links = [...nav.querySelectorAll("a")];
    expect(links.map((a) => a.textContent)).toEqual(["Equity portfolio", "MF portfolio", "ETF portfolio"]);
    expect(links.every((a) => a.classList.contains("ui-tab"))).toBe(true);
    expect(links.map((a) => a.getAttribute("aria-current"))).toEqual([null, "page", null]);
    for (const f of ["components/sectors/pack/PulseHead.tsx", "portfolio/pack/EqTop.tsx", "pages/MfPortfolio.tsx", "pages/EtfPortfolio.tsx"]) expect(read(f), f).toMatch(/<PageTabs set="(sectors|portfolios)"/);
    expect(strip(read("styles/ui.css"))).toMatch(/\.page-tabs \{ justify-content: flex-start;/);
  });
  it("a section bar shows only with four or more sections", () => {
    expect(SECTION_BAR_MIN).toBe(4);
    const steps = (n: number) => Array.from({ length: n }, (_, i) => ({ id: "s" + i, n: i + 1, title: "Step " + i, sections: [{ id: "x" + i, label: "X" }] }));
    const { container, rerender } = render(<StepsBar steps={steps(3)} />);
    expect(container.querySelector(".stb")).toBeNull();
    rerender(<StepsBar steps={steps(4)} />);
    expect(container.querySelector(".stb")).toBeTruthy();
    const items = (n: number) => Array.from({ length: n }, (_, i) => ({ id: "j" + i, label: "J" + i, about: "about" }));
    rerender(<SectionNav items={items(3)} scope="body" />);
    expect(container.querySelector(".jumpbar")).toBeNull();
    rerender(<SectionNav items={items(4)} scope="body" />);
    expect(container.querySelector(".jumpbar")).toBeTruthy();
    expect(read("components/sectors/pack/Guide.tsx")).toContain("if (items.length < SECTION_BAR_MIN) return null;");
  });
  it("every section bar marks the section in view with the ui-tab selected colour, not an underline or emerald", () => {
    const ui = strip(read("styles/ui.css"));
    expect(ui).toMatch(/:root :is\(\.stb-chip\[aria-current="step"\], \.sp-secbar-c\[aria-current="location"\], \.eqt-chip\[aria-current="true"\]\) \{\s*background: var\(--ui-on-bg\); color: var\(--ui-on-fg\);/);
    expect(strip(read("styles/section-nav.css"))).toMatch(/\.jumpbar-i\.on \{ background: var\(--ui-on-bg\);[^}]*\}\s*\.jumpbar-i\.on \.jumpbar-b, \.jumpbar-i\.on \.info \{ color: var\(--ui-on-fg\); \}/);
    expect(strip(read("styles/steps-bar.css"))).not.toMatch(/aria-current="step"\][^{]*\{[^}]*inset 0 -2px/);
    expect(strip(read("styles/sectors-pack.css"))).not.toMatch(/\.sp-secbar-c\.on/);
    expect(strip(read("portfolio/pack/pagetop.css"))).not.toMatch(/\.eqt-chip\[aria-current="true"\]/);
    expect(strip(read("styles/section-nav.css"))).not.toMatch(/--gain-soft|inset 0 0 0 1px var\(--gain\)/);
  });
});

describe("ticker strip and floating dock", () => {
  it("the ticker strip shows on the dashboard and the Markets pages only", () => {
    for (const p of ["/dashboard", "/markets", "/sectors", "/sectors/rotation", "/sectors/banks", "/fii-dii", "/macro", "/premium/markets"]) expect(showsTape(p), p).toBe(true);   // task #542 (item 20): Markets today too
    for (const p of ["/", "/screener", "/stocks/RELIANCE", "/funds", "/holdings", "/plans", "/about"]) expect(showsTape(p), p).toBe(false);
    expect(read("components/Layout.tsx")).toContain("{showsTape(loc.pathname) && <Tape />}");
  });
  it("nothing floats over content: no .pf-dock anywhere; Raise a Query and Share feedback are in the left menu, the phone menu and the right-edge tab (task #608: not the footer)", () => {
    for (const p of files(SRC, /\.(css|tsx?)$/)) expect(readFileSync(p, "utf8"), p).not.toMatch(/pf-dock|PageFeedbackDock/);
    const layout = read("components/Layout.tsx");
    expect(layout.match(/<HelpActions\b/g)).toBeNull();                         // task #608: not in the footer any more
    expect(layout).toContain("{!bare && <FeedbackTab />}");                    // the slim tab on the right edge (computers)
    // task #553: the phone menu (it replaced the Menu sheet); the header's account menu is the spec's (Account and plan, Settings, Page menu, Sign out)
    expect(read("components/header/PhoneMenu.tsx")).toMatch(/<HelpActions className="flh-b flh-pm-row"/);
    expect(HELP.pages.map((p) => p.label)).toEqual(expect.arrayContaining(["Raise a Query", "Share feedback"]));              // the side menu's and All pages' Help
  });
});
