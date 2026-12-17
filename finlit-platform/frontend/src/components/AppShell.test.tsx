// @vitest-environment jsdom
// The shell every product page sits in. Task #499 (developer file 43, 1 Dec 2026) replaced the 280px expandable menu and its icon rail with the side menu
// (hover flyouts) and All pages, or the top bar for a member who moved the menu there; the menus' own behaviour is locked in by components/nav/nav43.test.tsx.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

let signedIn = false;
vi.mock("../lib/auth", async (orig) => {
  const real = await orig<typeof import("../lib/auth")>();
  const auth = () => ({ user: signedIn ? { id: "1", email: "a@b.c", name: "A", role: "investor" } : null, isAdmin: false, planKey: "gold", plan: "gold" });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../lib/alerts", () => ({ useAlerts: () => ({ alerts: [] }), useNotices: () => ({ unread: 0 }) }));

import { AppShell, DESKTOP_Q } from "./AppShell";
import { prefs } from "../lib/prefs";

afterEach(() => { cleanup(); localStorage.clear(); signedIn = false; prefs.set({ navPosition: "side" }, true); delete (window as { matchMedia?: unknown }).matchMedia; });
const show = (path: string) => render(<MemoryRouter initialEntries={[path]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
const media = (desktop: boolean) => Object.defineProperty(window, "matchMedia", { configurable: true, value: (q: string) => ({ matches: q === DESKTOP_Q ? desktop : q.includes("min-width: 1280px") ? desktop : false, addEventListener() {}, removeEventListener() {} }) });

describe("AppShell", () => {
  it("task #660 (SW-8): with no saved choice the page has the top bar only (no side column), for a visitor too", () => {
    prefs.set({ navPosition: undefined, navV: 0 } as never, true);
    expect(prefs.get().navPosition).toBe("top");
    const { container } = show("/screener");
    expect(container.querySelector(".nv-panel")).toBeNull();
    expect(container.querySelector(".shell")!.className).toBe("shell nv-shell is-top");
  });
  it("on a computer, with the side menu chosen: the side menu beside the page, in the 112px column", () => {
    prefs.set({ navPosition: "side" }, true);
    const { container } = show("/screener");
    expect(screen.getByRole("navigation", { name: "Main menu" })).toBeTruthy();
    expect(container.querySelector(".shell")!.className).toBe("shell nv-shell is-side");
    expect(container.querySelector(".shell-main")!.textContent).toBe("page");
  });
  it("the same menu on every tool page, the company report included", () => {
    for (const p of ["/dashboard", "/stocks/RELIANCE", "/sectors", "/advanced-score-screener", "/xirr-calculator", "/timeline"]) {
      expect(show(p).container.querySelector(".nv-rail"), p).toBeTruthy();
      cleanup();
    }
  });
  it("a member who moved the menu to the top bar: no side column (the header draws the menu)", () => {
    signedIn = true; prefs.set({ navPosition: "top" }, true);
    const { container } = show("/screener");
    expect(container.querySelector(".nv-panel")).toBeNull();
    expect(container.querySelector(".shell")!.classList.contains("is-top")).toBe(true);
  });
  it("on a phone (860px and narrower): no side menu; the phone app's Menu sheet lists every page", () => {
    media(false);
    const { container } = show("/screener");
    expect(container.querySelector(".nv-panel")).toBeNull();
    expect(container.querySelector(".shell-main")!.textContent).toBe("page");
  });
});
