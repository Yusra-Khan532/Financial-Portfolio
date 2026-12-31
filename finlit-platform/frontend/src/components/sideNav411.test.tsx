// @vitest-environment jsdom
// Task #411 (the team's 27 Nov list of live-site bugs, bug 2): on Sector Rotation (/sectors/rotation) the side menu marked both "Sector Pulse" and
// "Sector Rotation" as the current page (Sector Pulse's address, /sectors, is the start of Rotation's). Only the page you are on is marked now, in the
// left menu and in the header's menus; Sector Pulse's industry pages (/sectors/<industry>) stay under Sector Pulse. The same cause marked Company report on
// Stress Lab (/research/stress-lab) and Mutual funds on the fund screener (/funds/screener); both are fixed the same way.
// Task #499: the left menu is All pages and the side menu's flyouts (components/nav); the rule holds in both.
import { prefs } from "../lib/prefs";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "./AppShell";
import { MENU, isHere } from "../lib/nav";
import { ALL_PAGES_KEY, sectionOf } from "../lib/navMenu";

vi.mock("../lib/auth", () => { const auth = () => ({ user: null, isAdmin: false, plan: "basic", planKey: "free" }); return { useAuth: auth, useAuthMaybe: auth }; });   // 26 Dec 2026: a row's crown and pin follow the reader's plan
vi.mock("../lib/alerts", () => ({ useAlerts: () => ({ alerts: [] }), useNotices: () => ({ unread: 0 }) }));

afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); });
// task #660 (SW-8): the top bar is the default now; these tests are about the side menu, so they choose it (as a member can, in the account menu)
beforeEach(() => { prefs.set({ navPosition: "side" }, true); });
const show = (path: string) => {
  localStorage.setItem(ALL_PAGES_KEY, "open");
  return render(<MemoryRouter initialEntries={[path]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
};
/** All pages' rows marked as the current page. */
const current = (c: HTMLElement) => [...c.querySelectorAll('.nv-all a.nv-row[aria-current="page"]')].map((a) => a.querySelector(".nv-row-t")!.textContent);

describe("task #411 bug 2: one current page in the menu on the sector pages", () => {
  it("Sector Rotation: only Sector Rotation is marked", () => {
    expect(current(show("/sectors/rotation").container)).toEqual(["Sector Rotation"]);
  });
  it("Sector Pulse and its industry pages: only Sector Pulse is marked", () => {
    for (const p of ["/sectors", "/sectors/finance"]) {
      expect(current(show(p).container), p).toEqual(["Sector Pulse"]);
      cleanup();
    }
  });
  it("the same cause elsewhere: Stress Lab and the fund screener are marked alone; Company report stays marked on a company's report", () => {
    for (const [p, want] of [["/research/stress-lab", "Stress Lab"], ["/funds/screener", "Mutual fund screener"], ["/funds/120503", "Mutual funds"], ["/research", "Company report"], ["/stocks/RELIANCE", "Company report"]]) {
      expect(current(show(p).container), p).toEqual([want]);
      cleanup();
    }
  });
  it("the side menu's flyout agrees", () => {
    localStorage.setItem(ALL_PAGES_KEY, "closed");
    render(<MemoryRouter initialEntries={["/sectors/rotation"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Sectors" }));   // task #553: the sector pages have their own group
    expect([...document.querySelectorAll('.nv-fly a[aria-current="page"]')].map((a) => a.querySelector(".nv-row-t")!.textContent)).toEqual(["Sector Rotation"]);
  });
  it("the header's menus (lib/nav isHere) agree", () => {
    const items = MENU.flatMap((g) => g.items);
    const here = (p: string) => items.filter((i) => isHere(p, i)).map((i) => i.label);
    expect(here("/sectors/rotation")).toEqual(["Sector Rotation"]);
    expect(here("/sectors")).toEqual(["Sector Pulse"]);
    expect(here("/sectors/finance")).toEqual(["Sector Pulse"]);
    expect(here("/research/stress-lab")).toEqual(["Stress Lab"]);
    expect(here("/funds/screener")).toEqual(["Mutual fund screener"]);
    expect(sectionOf("/research/stress-lab")).toBe("company");
    // no other address is marked twice in the menu
    for (const i of items) expect(here(i.to.split("#")[0]).length, i.to).toBeLessThanOrEqual(1);
  });
});
