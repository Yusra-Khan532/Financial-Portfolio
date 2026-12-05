// @vitest-environment jsdom
// Task #449 (Sector Rotation, developer file 43): the step bar (one section at a time, All sections, keys), the ⋯ menu and its panel, What the labels mean,
// the plain counts, On Sector Pulse and the wallet in place of YOURS and ★, on the 6 Nov 2026 weekly close.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import rot from "../lib/__fixtures__/rotation-6nov.json";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import type { RotationMap } from "../lib/rotation";

const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationMap: () => q(rot) }));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(board) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: vi.fn(() => new Promise(() => {})), useSearchIndex: () => ({ data: undefined }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
import { SectorRotationPage } from "./SectorRotation";

const M = rot as unknown as RotationMap;
beforeEach(() => { localStorage.clear(); sessionStorage.clear(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);
const at = (path = "/sectors/rotation") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}><SectorRotationPage /></MemoryRouter></QueryClientProvider>);
const visible = () => [...document.querySelectorAll<HTMLElement>("[data-r49-step]")].filter((s) => !s.hidden).map((s) => s.dataset.r49Step);
const current = () => document.querySelector('.r49-st[aria-current="step"]')?.getAttribute("data-step");

describe("task #449: the step bar (01 §1)", () => {
  it("opens on Today alone; a step shows only its own blocks; ← → Home End move; the choice is remembered for the session", () => {
    at();
    expect(visible()).toEqual(["today"]);
    expect(current()).toBe("today");
    fireEvent.click(screen.getByRole("button", { name: /^3 What changed/ }));
    expect(visible()).toEqual(["chg"]);
    const bar = document.querySelector(".r49-steps")!;
    fireEvent.keyDown(bar, { key: "ArrowRight" });
    expect(current()).toBe("chk");
    fireEvent.keyDown(bar, { key: "Home" });
    expect(current()).toBe("today");
    fireEvent.keyDown(bar, { key: "End" });
    expect(current()).toBe("inside");
    expect([...document.querySelectorAll(".r49-st")].filter((b) => b.getAttribute("tabindex") === "0").length).toBe(1);   // a roving tabindex
    expect(sessionStorage.getItem("rp449:step:industries")).toBe("inside");
  });
  it("the previous and next row: Go deeper after the quick check, Back to 1 Today at the end", () => {
    at();
    expect(document.querySelector('[data-r49-step="today"] .r49-quick')?.textContent).toBe("That's the quick check. The steps after this cover the whole market, for when you have more time.");
    expect(within(document.querySelector('[data-r49-step="today"]') as HTMLElement).getByRole("button", { name: "Go deeper: 2 All groups →" })).toBeTruthy();
    expect(within(document.querySelector('[data-r49-step="inside"]') as HTMLElement).getByRole("button", { name: "Back to 1 Today ↑", hidden: true })).toBeTruthy();
  });
  it("All sections shows every step and reads One section at a time; remembered", () => {
    at();
    fireEvent.click(screen.getByRole("button", { name: "All sections" }));
    expect(visible()).toEqual(["today", "all", "chg", "chk", "inside"]);
    expect(screen.getByRole("button", { name: "One section at a time" }).getAttribute("aria-pressed")).toBe("true");
    expect(sessionStorage.getItem("rp449:all:industries")).toBe("1");
  });
  it("new since your last visit: dots on All and What changed (a group changed box), gone once opened", () => {
    at();
    const named = (n: string) => document.querySelector(`.r49-st[data-step="${n}"]`)!.getAttribute("aria-label")!;
    expect(named("chg")).toMatch(/, new since your last visit$/);
    expect(document.querySelector(".r49-legend")?.textContent).toContain("New since your last visit");
    fireEvent.click(screen.getByRole("button", { name: /^3 What changed/ }));
    fireEvent.click(screen.getByRole("button", { name: /^1 Today/ }));
    expect(named("chg")).not.toMatch(/new since/);
  });
});

describe("task #449: the ⋯ menu (01 §3) and What the labels mean (04 §4)", () => {
  it("names its items; an item opens over the page as a dialog; Esc closes it and focus goes back to ⋯", () => {
    at();
    const more = screen.getByRole("button", { name: "More on this page: How to read and use this page, What the labels mean, Words on this page" });
    expect(more.getAttribute("aria-haspopup")).toBe("menu");
    fireEvent.click(more);
    fireEvent.click(screen.getByRole("menuitem", { name: "What the labels mean" }));
    const d = screen.getByRole("dialog", { name: "What the labels mean" });
    expect(d.getAttribute("aria-modal")).toBe("true");
    const heads = [...d.querySelectorAll("h3")].map((h) => h.textContent);
    expect(heads).toEqual(["Sector Rotation: 6 months and the last month.", "Sector Pulse: the last few weeks.", "Your shares against their own group.", "Other labels"]);   // Rotation's part first
    expect(d.textContent).toContain("A group or a stock you hold shares in.");
    expect(d.textContent).not.toMatch(/\bbuy\b(?! or sell)/);
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(more);
  });
  it("the two time spans are one line at the foot of Today, and What the labels mean opens the labels card (task #537, T9: in place of the first-visit line)", () => {
    at();
    const foot = document.querySelector("#sx-today .spx-scale") as HTMLElement;
    expect(foot.textContent).toContain("Two pages, two time spans");
    expect(within(foot).getByRole("img").getAttribute("aria-label")).toBe("Sector Rotation looks back 6 months; Sector Pulse at the last few weeks, so a group can read differently on each");
    expect(within(foot).getByRole("link", { name: "Sector Pulse" })).toBeTruthy();
    fireEvent.click(within(foot).getByRole("button", { name: "What the labels mean" }));
    expect(screen.getByRole("dialog", { name: "What the labels mean" })).toBeTruthy();
  });
});

describe("task #449: words and counts (05)", () => {
  it("no '· N' in headings or pills, On Sector Pulse in plain words, no ★ or YOURS, tiles in words", () => {
    sessionStorage.setItem("rp449:all:industries", "1");
    at();
    expect(document.body.textContent).toContain(`Changed box this week: ${M.moved_this_week.length} groups`);
    expect(document.body.textContent).not.toMatch(/Changed box this week · |May change box next week · /);
    expect(document.body.textContent).not.toMatch(/Does Sector Pulse agree|★|\bYOURS\b|\(yours\)|vs last week|no change\b|\blately\b|longer run|wks|~\d/);
    expect(document.querySelectorAll(".rp-chg th.r49-div").length).toBe(2);                     // the short divider before On Sector Pulse
    expect(document.querySelector(".rp-chg .rp-ag")?.textContent).toMatch(/^Pulse (also weak|also strong|still weak|turning up|unclear|stronger)$/);
    expect([...document.querySelectorAll(".sx-tile small")].every((s) => /^(\d+ (more|fewer) than last week|same as last week)$/.test(s.textContent ?? ""))).toBe(true);
    expect(screen.getAllByRole("button", { name: /^Ahead and gaining \d+$/, hidden: true }).length).toBeGreaterThan(0);   // the map toggle's plain count
  });
});
