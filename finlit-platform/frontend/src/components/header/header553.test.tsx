// @vitest-environment jsdom
// Task #553 (developer files of 6 Dec 2026, 02-header/HEADER-SPEC.md and the build checklist, points 1 and 6 to 37, 61 and 62): the one header of every
// page. These lock in the widths it changes at (1430, 1265, 760), the hover timings (90 ms open, 160 ms close, a click within 450 ms of a hover-open
// ignored), Esc, where you are (aria-current), the Plans menu with prices hidden and shown, the badges by plan, the account menu, the Page menu,
// the phone header, bottom bar and phone menu, the logo, the theme and the search; signed-in states come from a mocked sign-in.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

type Me = { user: null | { id: string; email: string; name: string | null; role: string }; planKey: string; isAdmin: boolean };
const st = vi.hoisted(() => ({
  me: { user: null, planKey: "free", isAdmin: false } as Me,
  theme: "light" as "light" | "dark",
  gold: false,
  unread: 0,
  prices: false,
  toggled: 0,
}));
vi.mock("../../lib/auth", async (orig) => {
  const real = await orig<typeof import("../../lib/auth")>();
  const auth = () => ({ ...st.me, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, showcase: [], prismReportsPerDay: null, features: [], refresh: async () => undefined, signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../../lib/ui", async (orig) => {
  const real = await orig<typeof import("../../lib/ui")>();
  const ui = () => ({ theme: st.theme, toggleTheme: () => { st.toggled++; }, plan: "basic", setPlan: () => undefined, has: (t: string) => (t === "gold" || t === "platinum" ? st.gold : true) });
  return { ...real, useUI: ui, useUIMaybe: ui };
});
vi.mock("../../lib/planGate", async (orig) => ({ ...(await orig<typeof import("../../lib/planGate")>()), useIsGold: () => st.gold }));
vi.mock("../../lib/alerts", async (orig) => ({
  ...(await orig<typeof import("../../lib/alerts")>()),
  useNotices: () => ({ items: [], unread: st.unread, markRead: () => undefined, clear: () => undefined }),
  useBrowserNotify: () => undefined,
}));
vi.mock("../SystemControl", () => ({ SystemControl: ({ rowClass }: { rowClass: string }) => <button type="button" className={rowClass}>System controls</button> }));
vi.mock("../../lib/config", () => ({ get SHOW_PRICES() { return st.prices; } }));

import { TIMING } from "../../lib/navMenu";
import { HEADER_MENUS } from "../../lib/nav";
import { prefs } from "../../lib/prefs";
import { PLANS } from "../../landing/goliveData.js";
import { AppShell } from "../AppShell";
import { OPEN_SEARCH } from "../nav/parts";
import { SiteHeader } from "./SiteHeader";
import { BottomBar } from "./BottomBar";
import { OPEN_PHONE_MENU, PhoneMenu } from "./PhoneMenu";
import { loadPlans } from "./plansMenu";
import { PHONE_Q } from "./shared";

// jsdom has no PointerEvent (React reads pointerType from the native event) and no matchMedia: the window width is set per test
class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
(window as unknown as { PointerEvent: typeof PE }).PointerEvent = PE;
let width = 1440;
const matches = (q: string) => {
  const max = /max-width:\s*(\d+)px/.exec(q), min = /min-width:\s*(\d+)px/.exec(q);
  if (!max && !min) return false;
  return (!max || width <= +max[1]) && (!min || width >= +min[1]);
};
window.matchMedia = ((q: string) => ({ matches: matches(q), media: q, onchange: null, addEventListener: () => undefined, removeEventListener: () => undefined,
  addListener: () => undefined, removeListener: () => undefined, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;

const member = (planKey: string, isAdmin = false) => {
  st.me = { user: { id: "u1", email: "member@example.com", name: "Asha Rao", role: isAdmin ? "admin" : "investor" }, planKey, isAdmin };
  st.gold = planKey === "gold" || planKey === "platinum";
};
const show = (path: string, extra: React.ReactNode = null) => render(<MemoryRouter initialEntries={[path]}>
  <SiteHeader onSearch={() => dispatchEvent(new CustomEvent(OPEN_SEARCH, { detail: { tab: "all" } }))} /><BottomBar /><PhoneMenu />{extra}
</MemoryRouter>);
const btn = (id: string) => document.querySelector<HTMLButtonElement>(`.flh-mb[data-menu="${id}"]`)!;
const panel = (id: string) => document.querySelector<HTMLElement>(`.flh-pnl[data-menu="${id}"]`);
const hoverIn = (id: string) => fireEvent.pointerEnter(btn(id).parentElement!, { pointerType: "mouse" });
const hoverOut = (id: string) => fireEvent.pointerLeave(btn(id).parentElement!, { pointerType: "mouse" });
const css = readFileSync(join(__dirname, "..", "..", "styles", "flh.css"), "utf8");

beforeEach(() => { st.me = { user: null, planKey: "free", isAdmin: false }; st.theme = "light"; st.gold = false; st.unread = 0; st.prices = false; st.toggled = 0; width = 1440; prefs.set({ navPosition: "side" }, true);
  Object.defineProperty(window, "innerWidth", { configurable: true, value: 1440 }); });
afterEach(() => { cleanup(); vi.useRealTimers(); localStorage.clear(); document.documentElement.style.overflow = ""; });

describe("the bar: logo, widths, theme, labels (points 1, 6 to 12)", () => {
  it("one header with the lockup for the theme, 38 px high on a computer, linked home, class flh-logo; the element keeps 'top' for the pages that measure it", () => {
    const { container } = show("/dashboard");
    const h = container.querySelector("header")!;
    expect(h.className).toMatch(/^top flh/);
    expect(container.querySelectorAll(".flh-logo")).toHaveLength(1);
    const logo = container.querySelector<HTMLAnchorElement>(".flh-logo")!;
    expect([logo.getAttribute("href"), logo.getAttribute("aria-label")]).toEqual(["/", "FinLit Ventures home"]);
    // task #660 (13 Dec add-on, point 4): both lockups are in the header and flh.css shows the one for :root[data-theme], whatever set the theme
    const imgs = [...logo.querySelectorAll("img")].map((i) => [i.dataset.lockup, i.getAttribute("src"), i.getAttribute("height")]);
    expect(imgs).toEqual([["light", "/brand/finlit-lockup-light.svg?v=901", "38"], ["dark", "/brand/finlit-lockup-dark.svg?v=901", "38"]]);   // task #900: ?v=901 (Cloudflare had kept the old light file under ?v=900)
    const css = readFileSync(join(__dirname, "../../styles/flh.css"), "utf8").replace(/\s+/g, " ");
    expect(css).toContain('.flh .flh-logo img[data-lockup="dark"], .flh-pm .flh-pm-logo img[data-lockup="dark"] { display: none; }');
    expect(css).toContain(':root[data-theme="dark"] .flh .flh-logo img[data-lockup="light"], :root[data-theme="dark"] .flh-pm .flh-pm-logo img[data-lockup="light"] { display: none; }');
    expect(css).toContain(':root[data-theme="dark"] .flh .flh-logo img[data-lockup="dark"], :root[data-theme="dark"] .flh-pm .flh-pm-logo img[data-lockup="dark"] { display: block; }');
  });
  it("the seven menus in order, then the search, Ask FinLit AI, Word of the Day, the divider, the theme and Sign in / Start free for a visitor", () => {
    show("/");
    expect([...document.querySelectorAll(".flh-mb")].map((b) => b.textContent)).toEqual(["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans", "More"]);
    for (const b of document.querySelectorAll(".flh-mb")) expect(b.textContent).not.toMatch(/^(?:Pricing|Funds)$/);   // no old "Pricing" link or "Funds" menu
    const right = document.querySelector(".flh-right")!;
    const parts = [...right.children].map((c) => (c.getAttribute("aria-label") ?? c.textContent)!.replace(/^Word of the Day.*/, "Word of the Day") || c.className);
    expect(parts).toEqual(["Ask FinLit AI", "Word of the Day", "flh-div", "Switch to dark theme", "Pricing", "Sign in", "Start free"]);
    expect(screen.getByRole("link", { name: "Pricing" }).getAttribute("href")).toBe("/#pricing");   // task #926: the redesigned landing page's own button; no other page has it
    expect(screen.getByRole("link", { name: "Sign in" }).getAttribute("href")).toBe("/login");
    expect(screen.getByRole("link", { name: "Start free" }).getAttribute("href")).toBe("/login?mode=signup");
    expect(screen.getByRole("button", { name: /^Search companies, funds, indices.*(Ctrl K|⌘K)$/ })).toBeTruthy();
    expect(document.querySelector(".nv-topbar")).toBeNull();
  });
  it("the theme button names the theme it switches to and switches it", () => {
    show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: "Switch to dark theme" }));
    expect(st.toggled).toBe(1);
    cleanup(); st.theme = "dark"; show("/dashboard");
    expect(screen.getByRole("button", { name: "Switch to light theme" })).toBeTruthy();
  });
  it("Ask FinLit AI reads 'AI' at 1430 px and narrower; the menus fold into the menu button at 1265 px and narrower (CSS); the phone header at 760 px and narrower", () => {
    expect(css).toMatch(/@media \(max-width: 1430px\) \{[^\n]*\.flh \.flh-ai-t \{ display: none; \} \.flh \.flh-ai-s \{ display: inline; \}/);
    expect(css).toMatch(/@media \(max-width: 1265px\) \{\s*\.flh \.flh-menus \{ display: none; \}\s*\.flh \.flh-tile\.flh-burger \{ display: grid; \}/);
    expect(css).toMatch(/\.flh \.flh-tile\.flh-burger \{ display: none;/);
    expect(PHONE_Q).toBe("(max-width: 760px)");
    expect(css).toMatch(/\.flh-bb \{ display: none; \}\n@media \(max-width: 760px\) \{/);
    width = 761; show("/dashboard");
    expect(document.querySelector("header")!.classList.contains("is-phone")).toBe(false);
    expect(document.querySelector(".flh-logo img")!.getAttribute("height")).toBe("38");
    cleanup(); width = 760; show("/dashboard");
    expect(document.querySelector("header")!.classList.contains("is-phone")).toBe(true);
    expect(document.querySelector(".flh-logo img")!.getAttribute("height")).toBe("32");
    expect(document.querySelectorAll(".flh-logo")).toHaveLength(1);
  });
  it("the folded menu (1265 px and narrower) lists every menu as a section, Plans included", () => {
    width = 1265; show("/dashboard");
    fireEvent.click(within(document.querySelector("header")!).getByRole("button", { name: "Menu" }));
    const fold = document.querySelector(".flh-fold")!;
    expect([...fold.querySelectorAll(".flh-pms-h")].map((b) => b.textContent)).toEqual(HEADER_MENUS.map((m) => m.label));
    fireEvent.keyDown(fold, { key: "Escape" });
    expect(document.querySelector(".flh-fold")).toBeNull();
  });
  it("the bell's label names the count, '9 or more' above 9, and its badge reads 9+", () => {
    member("gold"); st.unread = 12; show("/dashboard");
    const bell = screen.getByRole("button", { name: "Notifications: 9 or more new" });
    expect(bell.querySelector(".flh-badge")!.textContent).toBe("9+");
    cleanup(); st.unread = 3; show("/dashboard");
    expect(screen.getByRole("button", { name: "Notifications: 3 new" })).toBeTruthy();
  });
  it("the sign-in pages get the same visitor header, with Ask FinLit AI and Word of the Day", () => {
    show("/login");
    expect(document.querySelectorAll("header.flh")).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Ask FinLit AI" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /^Word of the Day/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Sign in" })).toBeTruthy();
  });
});

describe("hover intent, the click guard and Esc (points 13 to 16)", () => {
  it("TIMING: the header's menus open after 90 ms, close 160 ms after leaving, and ignore a click within 450 ms of a hover-open", () => {
    expect([TIMING.openTop, TIMING.closeTop, TIMING.clickGuard]).toEqual([90, 160, 450]);
  });
  it("opens 90 ms after the pointer rests on a menu (not at 89), and closes 160 ms after it leaves (not at 159)", () => {
    vi.useFakeTimers();
    show("/");
    hoverIn("research");
    act(() => { vi.advanceTimersByTime(89); });
    expect(panel("research")).toBeNull();
    act(() => { vi.advanceTimersByTime(1); });
    expect(panel("research")).toBeTruthy();
    expect(btn("research").getAttribute("aria-expanded")).toBe("true");
    hoverOut("research");
    act(() => { vi.advanceTimersByTime(159); });
    expect(panel("research")).toBeTruthy();
    act(() => { vi.advanceTimersByTime(1); });
    expect(panel("research")).toBeNull();
  });
  it("a quick sweep opens nothing; with a menu open, another menu opens at once", () => {
    vi.useFakeTimers();
    show("/");
    hoverIn("research"); act(() => { vi.advanceTimersByTime(50); }); hoverOut("research");
    act(() => { vi.advanceTimersByTime(500); });
    expect(document.querySelector(".flh-pnl")).toBeNull();
    hoverIn("markets"); act(() => { vi.advanceTimersByTime(90); });
    hoverOut("markets"); hoverIn("news");
    expect(panel("news")).toBeTruthy();
    expect(panel("markets")).toBeNull();
  });
  it("a click within 450 ms of a hover-open does not close the menu; a click after that does", () => {
    vi.useFakeTimers();
    show("/");
    hoverIn("markets"); act(() => { vi.advanceTimersByTime(90); });
    act(() => { vi.advanceTimersByTime(300); });
    fireEvent.click(btn("markets"), { detail: 1 });
    expect(panel("markets")).toBeTruthy();
    act(() => { vi.advanceTimersByTime(200); });
    fireEvent.click(btn("markets"), { detail: 1 });
    expect(panel("markets")).toBeNull();
    fireEvent.click(btn("markets"), { detail: 1 });   // a click opens it again (toggles)
    expect(panel("markets")).toBeTruthy();
  });
  it("Esc closes the open menu and gives the focus back to its button", () => {
    show("/");
    fireEvent.click(btn("more"), { detail: 1 });
    const p = panel("more")!;
    const row = p.querySelector<HTMLElement>("[role=menuitem]")!;
    row.focus();
    fireEvent.keyDown(row, { key: "Escape" });
    expect(panel("more")).toBeNull();
    expect(document.activeElement).toBe(btn("more"));
  });
  it("a panel is a menu of real links with the json's width; the footer line shows the menu's line, then the hovered row's", () => {
    show("/");
    fireEvent.click(btn("research"), { detail: 1 });
    const p = panel("research")!;
    expect(p.style.width).toBe("1140px");
    expect(within(p).getByRole("menu", { name: "Research" })).toBeTruthy();
    expect(p.querySelector(".flh-foot p")!.textContent).toBe("Research: " + HEADER_MENUS.find((m) => m.id === "research")!.line);
    const row = within(p).getByRole("menuitem", { name: /^Sector Pulse/ });
    expect(row.getAttribute("href")).toBe("/sectors");
    fireEvent.mouseEnter(row);
    expect(p.querySelector(".flh-foot p")!.textContent).toMatch(/^Sector Pulse: Which NSE industries/);
    expect(p.textContent).toContain("Sector Rotation");   // the Sectors group moved to Research
    expect(p.textContent).not.toContain("Moved here from Markets");   // task #660 (SW-9): the "moved" label is gone
  });
  it("task #660 (SW-9): an open menu closes once the page scrolls (it stayed open while the pointer rested on the bar)", () => {
    show("/");
    fireEvent.click(btn("research"), { detail: 1 });
    expect(panel("research")).toBeTruthy();
    act(() => { Object.defineProperty(window, "scrollY", { configurable: true, value: 10 }); dispatchEvent(new Event("scroll")); });
    expect(panel("research")).toBeTruthy();   // a nudge of the wheel keeps it
    act(() => { Object.defineProperty(window, "scrollY", { configurable: true, value: 400 }); dispatchEvent(new Event("scroll")); });
    expect(panel("research")).toBeNull();
    Object.defineProperty(window, "scrollY", { configurable: true, value: 0 });
  });
});

describe("where you are (point 17: aria-current)", () => {
  const cur = () => [...document.querySelectorAll(".flh-mb[aria-current]")].map((b) => b.getAttribute("data-menu"));
  it("/dashboard is My portfolio's, and its Dashboard row is the current page", () => {
    show("/dashboard");
    expect(cur()).toEqual(["mine"]);
    expect(btn("mine").classList.contains("is-here")).toBe(true);
    fireEvent.click(btn("mine"), { detail: 1 });
    expect([...panel("mine")!.querySelectorAll('[aria-current="page"]')].map((a) => a.getAttribute("href"))).toEqual(["/dashboard"]);
  });
  it("/sharpe-ratio-calculator is Research's; /results and (task #752: /timeline leads there) /news are Results & news'", () => {
    for (const [path, id] of [["/news", "news"], ["/sharpe-ratio-calculator", "research"], ["/results", "news"]] as const) {
      show(path);
      expect(cur(), path).toEqual([id]);
      fireEvent.click(btn(id), { detail: 1 });
      expect(panel(id)!.querySelector('[aria-current="page"]')!.getAttribute("href"), path).toBe(path);
      cleanup();
    }
  });
});

describe("Plans (points 18 to 21, 61)", () => {
  it("the data loads lazily (a dynamic import of goliveData), never in the first download", () => {
    const src = readFileSync(join(__dirname, "plansMenu.ts"), "utf8");
    expect(src).toMatch(/import\("\.\.\/\.\.\/landing\/goliveData\.js"\)/);
    expect(src).not.toMatch(/^import [^t].*goliveData/m);
    // the tool total is the data's (PLANS.n: 44 with task #550's SIP Pulse, 45 once the landing counts the News Journal), never a typed number
    for (const f of ["plansMenu.ts", "Menus.tsx", "PhoneMenu.tsx"]) expect(readFileSync(join(__dirname, f), "utf8"), f).not.toMatch(/\b\d+ tools\b/);
  });
  it("prices hidden (SHOW_PRICES false): every paid plan reads 'Launching soon · N of T tools', no price shown", async () => {
    const info = await loadPlans();
    show("/");
    fireEvent.click(btn("plans"), { detail: 1 });
    const p = await waitFor(() => { const x = panel("plans")!; if (!x.querySelector("[data-plan=gold]")) throw new Error("not in"); return x; });
    expect(p.querySelector(".flh-foot p")!.textContent).toBe("Plans: Free works today. Paid plans, and their prices, arrive at launch.");
    expect(p.querySelectorAll(".flh-meta")).toHaveLength(0);
    const gold = p.querySelector<HTMLElement>("a[data-plan=gold]")!;
    const g = info.standard.find((r) => r.key === "gold")!;
    expect(gold.querySelector(".flh-sr")!.textContent).toBe(`Launching soon · ${g.tools} of ${PLANS.n} tools`);
    fireEvent.mouseEnter(gold);
    expect(p.querySelector(".flh-foot p")!.textContent).toBe(`Gold: Launching soon · ${g.tools} of ${PLANS.n} tools`);
    expect(p.querySelector("a[data-plan=free] .flh-sr")!.textContent).toMatch(/^Free for good · /);
    expect([...p.querySelectorAll(".flh-gt")].map((t) => t.textContent)).toEqual(["Standard plans", "Plans for one need", "Choose a plan"]);
    expect(p.textContent).not.toMatch(/₹/);
  });
  it("prices shown (SHOW_PRICES true): the yearly price + GST and the monthly price at the right", async () => {
    st.prices = true;
    const info = await loadPlans();
    show("/");
    fireEvent.click(btn("plans"), { detail: 1 });
    const p = panel("plans")!;
    const g = info.standard.find((r) => r.key === "gold")!;
    expect(p.querySelector("a[data-plan=gold] .flh-meta")!.textContent).toBe("₹" + Math.round(g.yearly / 12).toLocaleString("en-IN") + "/mo");
    expect(p.querySelector("a[data-plan=gold] .flh-sr")!.textContent).toBe(`₹${Math.round(g.yearly).toLocaleString("en-IN")} + GST billed yearly · ${g.tools} of ${PLANS.n} tools`);
    expect(p.querySelector("a[data-plan=free] .flh-meta")!.textContent).toBe("₹0");
  });
  it("a Gold member's own plan carries YOUR PLAN, in the header and the phone menu", async () => {
    await loadPlans();
    member("gold"); show("/");
    fireEvent.click(btn("plans"), { detail: 1 });
    const mine = panel("plans")!.querySelectorAll(".is-mine");
    expect([...mine].map((a) => [a.getAttribute("data-plan"), a.querySelector(".flh-pill")!.textContent])).toEqual([["gold", "YOUR PLAN"]]);
    act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); });
    fireEvent.click(within(screen.getByRole("dialog", { name: "Menu" })).getByRole("button", { name: "Plans" }));
    expect([...document.querySelectorAll(".flh-pm .is-mine")].map((a) => a.textContent)).toEqual(["GoldYOUR PLAN"]);
  });
  it("'Plans', never 'Pricing': the header, the phone menu and the footers (but for the landing page's one button, task #926)", () => {
    show("/plans");
    expect(screen.getByRole("button", { name: "Plans" })).toBeTruthy();
    expect(document.body.textContent).not.toContain("Pricing");
    const layout = readFileSync(join(__dirname, "..", "Layout.tsx"), "utf8"), mobile = readFileSync(join(__dirname, "..", "mobile", "MobileApp.tsx"), "utf8");
    expect(layout.match(/<Link to="\/plans">Plans<\/Link>/g)).toHaveLength(1);   // the full footer; the landing page's opens its own plans view (LandingFootLinks)
    expect(mobile).toMatch(/<Link to="\/plans">Plans<\/Link>/);
    expect(layout + mobile).not.toMatch(/>Pricing</);
    expect(readFileSync(join(__dirname, "SiteHeader.tsx"), "utf8").match(/>Pricing</g)).toHaveLength(1);
  });
});

describe("badges (points 22 to 24)", () => {
  const golds = () => { fireEvent.click(btn("research"), { detail: 1 }); return panel("research")!.querySelectorAll(".flh-pill-gold").length; };
  it("the Gold pill shows for a visitor and a Free member, never for Gold or Platinum", () => {
    show("/"); expect(golds()).toBeGreaterThan(3); cleanup();
    member("free"); show("/"); expect(golds()).toBeGreaterThan(3); cleanup();
    member("gold"); show("/"); expect(golds()).toBe(0); cleanup();
    member("platinum"); show("/"); expect(golds()).toBe(0);
  });
  it("FinLit's own models carry the model mark, and the panel's footer names it", () => {
    show("/");
    fireEvent.click(btn("research"), { detail: 1 });
    const p = panel("research")!;
    const marked = HEADER_MENUS.find((m) => m.id === "research")!.cols.flat().flatMap((g) => g.items).filter((i) => i.model).length;
    expect(marked).toBeGreaterThan(0);
    expect(p.querySelectorAll('.flh-il svg.flh-own[aria-label="FinLit’s own model"]')).toHaveLength(marked);
    expect(p.querySelector(".flh-own-key")).toBeTruthy();
  });
});

describe("the account menu and the Page menu (points 25 to 28)", () => {
  const open = () => { fireEvent.click(document.querySelector(".flh-pill-btn")!); return screen.getByRole("group", { name: "Your account" }); };
  it("'Your account · <plan> plan', Account and plan, Settings, the Page menu's two picture buttons (aria-pressed), Sign out", () => {
    member("gold"); show("/dashboard");
    const m = open();
    expect(m.querySelector(".flh-ahead")!.textContent).toBe("Your account · Gold plan");
    expect([...m.querySelectorAll("a.flh-ar")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Account and plan", "/account/plan"], ["Settings", "/account/appearance"]]);
    const cards = [...m.querySelectorAll(".flh-pos-c")];
    expect(cards.map((b) => [b.textContent, b.getAttribute("aria-pressed")])).toEqual([["At the side", "true"], ["Top bar only", "false"]]);
    expect(m.querySelectorAll(".flh-pos-pic")).toHaveLength(2);
    expect(m.textContent).toContain("Sign out");
    expect(m.textContent).not.toContain("Admins only");
    fireEvent.click(screen.getByRole("button", { name: "Top bar only" }));
    expect(prefs.get().navPosition).toBe("top");
  });
  it("an administrator also gets 'Admins only': View the site as… and System controls", () => {
    member("platinum", true); show("/dashboard");
    const admin = within(open()).getByRole("group", { name: "Admins only" });
    expect(admin.textContent).toContain("View the site as");
    expect(within(admin).getByRole("button", { name: "System controls" })).toBeTruthy();
  });
  it("opening a header menu closes the account menu, and the other way round", () => {
    member("gold"); show("/dashboard");
    open();
    fireEvent.click(btn("markets"), { detail: 1 });
    expect(screen.queryByRole("group", { name: "Your account" })).toBeNull();
    open();
    expect(panel("markets")).toBeNull();
  });
  it("'Top bar only' hides the side menu and adds no top-bar row (.nv-topbar)", () => {
    member("gold"); prefs.set({ navPosition: "top" }, true);
    const { container } = render(<MemoryRouter initialEntries={["/dashboard"]}><SiteHeader /><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    expect(container.querySelector(".nv-panel, .nv-side")).toBeNull();
    expect(container.querySelector(".nv-topbar")).toBeNull();
    expect(container.querySelector(".shell")!.classList.contains("is-top")).toBe(true);
    cleanup(); prefs.set({ navPosition: "side" }, true);
    const r = render(<MemoryRouter initialEntries={["/dashboard"]}><SiteHeader /><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    expect(r.container.querySelector(".nv-side")).toBeTruthy();
  });
  it("the side menu sits under the 65 px header", () => {
    for (const f of ["sidebar.css", "nav43.css"]) expect(readFileSync(join(__dirname, "..", "..", "styles", f), "utf8"), f).toMatch(/--shell-top-h[,:] 65px/);
  });
});

describe("search (point 29)", () => {
  it("on the landing page the header's search focuses the hero's company search; elsewhere it opens the search", () => {
    const opened = vi.fn();
    addEventListener(OPEN_SEARCH, opened);
    const hero = document.createElement("input"); hero.id = "lp-co-in";
    hero.getClientRects = () => [{}] as unknown as DOMRectList; hero.scrollIntoView = vi.fn();
    document.body.appendChild(hero);
    show("/");
    fireEvent.click(screen.getByRole("button", { name: /^Search companies/ }));
    expect(document.activeElement).toBe(hero);
    expect(opened).not.toHaveBeenCalled();
    cleanup(); hero.remove();
    show("/dashboard");
    fireEvent.click(screen.getByRole("button", { name: /^Search companies/ }));
    expect(opened).toHaveBeenCalledTimes(1);
    removeEventListener(OPEN_SEARCH, opened);
  });
});

describe("the phone: header, bottom bar and phone menu (points 30 to 37, 62)", () => {
  it("the phone header: the 32 px logo, Word of the Day, AI, search and Start free; no menus", () => {
    width = 390; show("/dashboard");
    const bar = document.querySelector("header .flh-bar")!;
    expect(bar.querySelector(".flh-logo img")!.getAttribute("height")).toBe("32");
    expect([...bar.children].map((c) => (c.getAttribute("aria-label") ?? c.textContent)!.replace(/^Word of the Day.*/, "Word of the Day"))).toEqual(["FinLit Ventures home", "Word of the Day", "Ask FinLit AI", "Search", "Start free"]);
    expect(bar.querySelector(".flh-ai")!.textContent).toBe("AI");
    expect(document.querySelector(".flh-mb")).toBeNull();
  });
  it("the bottom bar: Home · Research · Markets · Portfolio · Menu, the current section's tab with aria-current", () => {
    width = 390; show("/sharpe-ratio-calculator");
    const bb = screen.getByRole("navigation", { name: "Quick links" });
    expect([...bb.children].map((c) => c.textContent)).toEqual(["Home", "Research", "Markets", "Portfolio", "Menu"]);
    // task #660 (37-g4): signed out, Portfolio opens the sign-in with a preview of what it shows (it went through the dashboard's loader)
    expect([...bb.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual(["/", "/research", "/markets", st.me.user ? "/dashboard" : "/login?next=%2Fdashboard&for=portfolio"]);
    expect([...bb.querySelectorAll('[aria-current="page"]')].map((a) => a.textContent)).toEqual(["Research"]);
    cleanup(); show("/dashboard");
    expect(document.querySelector('.flh-bb [aria-current="page"]')!.textContent).toBe("Portfolio");
    cleanup(); show("/");
    expect(document.querySelector('.flh-bb [aria-current="page"]')!.textContent).toBe("Home");
  });
  it("the bar is fixed at the bottom with the safe-area inset, and the page gets the same room at its foot", () => {
    expect(css).toMatch(/\.flh-bb \{ display: grid; grid-template-columns: repeat\(5, minmax\(0, 1fr\)\); position: fixed;[^}]*bottom: 0;/);
    expect(css).toMatch(/calc\(4px \+ env\(safe-area-inset-bottom, 0px\)\)/);
    expect(css).toMatch(/html:has\(\.flh-bb\) body \{ padding-bottom: calc\(57px \+ env\(safe-area-inset-bottom, 0px\)\)/);
  });
  it("Menu opens the full-screen phone menu: search, every section, Ask FinLit AI, Word of the Day, Sign in / Start free, the theme; Esc closes it", () => {
    width = 390; show("/dashboard");
    fireEvent.click(within(screen.getByRole("navigation", { name: "Quick links" })).getByRole("button", { name: "Menu" }));
    const pm = screen.getByRole("dialog", { name: "Menu" });
    expect(pm.getAttribute("aria-modal")).toBe("true");
    expect([...pm.querySelectorAll(".flh-pms-h")].map((b) => b.textContent)).toEqual(["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans", "More"]);
    for (const n of ["Ask FinLit AI", "Word of the Day"]) expect(within(pm).getByRole("button", { name: n })).toBeTruthy();
    for (const n of ["Sign in", "Start free"]) expect(within(pm).getByRole("link", { name: n })).toBeTruthy();
    expect(within(pm).getByRole("switch", { name: "Dark theme" })).toBeTruthy();
    expect(document.documentElement.style.overflow).toBe("hidden");
    fireEvent.click(within(pm).getByRole("button", { name: "My portfolio" }));
    expect(pm.querySelector('[aria-current="page"]')!.getAttribute("href")).toBe("/dashboard");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: "Menu" })).toBeNull();
  });
  it("the phone menu shows a member's account line and the admins' controls only to admins", () => {
    member("gold"); width = 390; show("/dashboard");
    act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); });
    const pm = screen.getByRole("dialog", { name: "Menu" });
    expect(pm.querySelector(".flh-pm-acct small")!.textContent).toBe("Your account · Gold plan");
    expect(pm.textContent).not.toContain("System controls");
    cleanup(); member("platinum", true); show("/dashboard");
    act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); });
    expect(screen.getByRole("dialog", { name: "Menu" }).textContent).toContain("System controls");
  });
  it("the old phone tabs, Menu sheet and header are gone from the code", () => {
    const mobile = readFileSync(join(__dirname, "..", "mobile", "MobileApp.tsx"), "utf8");
    expect(mobile).not.toMatch(/function MobileTabs|function MobileMenu|OPEN_PHONE_MENU/);
    const layout = readFileSync(join(__dirname, "..", "Layout.tsx"), "utf8").replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
    expect(layout).toMatch(/<SiteHeader /);
    expect(layout).toMatch(/<BottomBar \/>/);
    expect(layout).toMatch(/<PhoneMenu \/>/);
    expect(layout).not.toMatch(/function Header\(|TopNav|headerFit|className="mnav"|burger/);
  });
});

describe("tokens (HEADER-SPEC 'Tokens')", () => {
  it("the spec's tokens live on the header's own roots in both themes, not on the page", () => {
    expect(css).toMatch(/^\.flh, \.flh-pm, \.flh-bb \{/m);
    expect(css).toMatch(/^:root\[data-theme="dark"\] :is\(\.flh, \.flh-pm, \.flh-bb\) \{/m);
    expect(css).not.toMatch(/^:root \{/m);
  });
  it("theme is saved under 'finlit-theme'", () => {
    expect(readFileSync(join(__dirname, "..", "..", "lib", "theme.ts"), "utf8")).toMatch(/THEME_STORAGE_KEY = "finlit-theme"/);
  });
});
