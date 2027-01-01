// @vitest-environment jsdom
// Task #937 (1 Jan 2027): on the Dashboard, the Markets pages and the sector pages the market strip (34 px) lies over the bar until the page scrolls. The
// menus counted on a bar at the very top of the window: the side menu ended 34 px under the window ("Use the top menu" was out of sight), and the floating
// menu and the menu button's list lay 34 px over the bar. They follow the bar's real place now (useBarDown).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ALL_PAGES_KEY } from "../../lib/navMenu";
import { prefs } from "../../lib/prefs";
import { AppShell } from "../AppShell";
import { SiteHeader } from "../header/SiteHeader";
import { MenuDrawer } from "./SideNav";

vi.mock("../../lib/auth", async (orig) => {
  const real = await orig<typeof import("../../lib/auth")>();
  const auth = () => ({ user: null, planKey: "free", isAdmin: false, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, showcase: [], prismReportsPerDay: null, features: [], refresh: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../../lib/ui", async (orig) => { const ui = () => ({ theme: "light", toggleTheme: () => undefined, plan: "basic", setPlan: () => undefined, has: () => false }); return { ...(await orig<typeof import("../../lib/ui")>()), useUI: ui }; });
vi.mock("../../lib/alerts", async (orig) => ({ ...(await orig<typeof import("../../lib/alerts")>()), useNotices: () => ({ items: [], unread: 0, markRead: () => undefined, clear: () => undefined }) }));

const css = (f: string) => readFileSync(join(__dirname, "..", "..", "styles", f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const box = (top: number, height: number) => ({ top, bottom: top + height, height, left: 0, right: 1440, width: 1440, x: 0, y: top, toJSON: () => ({}) }) as DOMRect;
/** What stands over the bar, and between the bar and the page (a banner), in px; the page's scroll takes the first away. */
let over = 34, between = 0;
beforeEach(() => {
  over = 34; between = 0; localStorage.setItem(ALL_PAGES_KEY, "open"); prefs.set({ navPosition: "side" }, true);
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: Element) {
    if (this.matches("header.flh")) return box(over, 65);
    if (this.matches(".nv-panel:not(.is-float)")) return box(Math.max(65, over + 65 + between), 835);   // sticky under the bar
    return box(0, 0);   // .nv-side too, as in the browser: it is display: contents and has no box
  });
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); localStorage.clear(); });
const show = () => render(<MemoryRouter initialEntries={["/markets"]}><SiteHeader /><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
const v = (sel: string, name: string) => document.querySelector<HTMLElement>(sel)!.style.getPropertyValue(name);

describe("the menus follow the bar under the market strip", () => {
  it("the side menu is shorter by the strip, and full height again once the page has scrolled it away", () => {
    show();
    expect(v(".nv-side", "--nv-dock")).toBe("34px"); expect(v("header.flh", "--nv-down")).toBe("34px");
    over = 17; act(() => { fireEvent.scroll(window); }); expect(v(".nv-side", "--nv-dock")).toBe("17px");
    over = 0; act(() => { fireEvent.scroll(window); }); expect(v(".nv-side", "--nv-dock")).toBe("0px"); expect(v(".nv-side", "--nv-down")).toBe("0px");
  });
  it("a page with nothing over the bar keeps the menus exactly where they were", () => {
    over = 0; show();
    expect(v(".nv-side", "--nv-dock")).toBe("0px"); expect(v(".nv-side", "--nv-down")).toBe("0px"); expect(v("header.flh", "--nv-down")).toBe("0px");
  });
  it("a banner between the bar and the page counts for the docked menu only", () => {
    over = 0; between = 40; show();
    expect(v(".nv-side", "--nv-dock")).toBe("40px"); expect(v(".nv-side", "--nv-down")).toBe("0px");
  });
  it("the menu button's list and its veil start under the bar, not over it", () => {
    render(<MemoryRouter><header className="flh" /><MenuDrawer unread={0} onClose={() => undefined} /></MemoryRouter>);
    expect(v(".is-drawer", "--nv-down")).toBe("34px"); expect(v(".nv-scrim", "--nv-down")).toBe("34px");
  });
  it("the styles use both lengths, 0px where nothing was measured", () => {
    expect(css("sidebar.css")).toContain("height: calc(100dvh - var(--shell-top-h) - var(--nv-dock, 0px));");
    const nav = css("nav43.css"), flh = css("flh.css");
    expect(nav).toContain("top: calc(var(--shell-top-h, 65px) + var(--nv-down, 0px)); height: calc(100dvh - var(--shell-top-h, 65px) - var(--nv-down, 0px));");
    expect(nav).toContain("inset: calc(var(--shell-top-h, 65px) + var(--nv-down, 0px)) 0 0;");
    expect(nav).toContain("max-height: calc(100dvh - 77px - var(--nv-down, 0px));");
    expect(flh).toContain("max-height: calc(100dvh - 78px - var(--nv-down, 0px));");
    expect(flh).toContain("max-height: calc(100vh - 80px - var(--nv-down, 0px));");
  });
});
