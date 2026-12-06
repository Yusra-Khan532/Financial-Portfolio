// @vitest-environment jsdom
// Task #471 (the team, 28 Nov 2026: "remove these arrows from the header in home page"): the header menus showed their name only, with no down arrow.
// Task #553 (developer files of 6 Dec 2026, HEADER-SPEC "Menus (computer)" and screenshot 06) supersedes it: each of the seven menu buttons has the
// spec's 12 px chevron, which turns over while its menu is open. What #471 also asked stays: each menu opens by mouse, keyboard and touch, one at a time.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/auth", async (orig) => {
  const real = await orig<typeof import("../lib/auth")>();
  const auth = () => ({ user: null, planKey: "free", isAdmin: false, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, features: [], signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../lib/ui", async (orig) => {
  const ui = () => ({ theme: "light", toggleTheme: () => undefined, plan: "basic", setPlan: () => undefined, has: () => false });
  return { ...(await orig<typeof import("../lib/ui")>()), useUI: ui, useUIMaybe: ui };
});
vi.mock("../lib/alerts", async (orig) => ({ ...(await orig<typeof import("../lib/alerts")>()), useNotices: () => ({ items: [], unread: 0, markRead: () => undefined, clear: () => undefined }) }));
import { HEADER_MENUS } from "../lib/nav";
import { SiteHeader } from "./header/SiteHeader";

afterEach(cleanup);
const bar = () => render(<MemoryRouter initialEntries={["/"]}><SiteHeader /></MemoryRouter>).container;

describe("task #471 / #553: the header menu buttons", () => {
  it("every menu button is its name and the spec's chevron (task #553 brings the arrow back), hidden from screen readers", () => {
    const btns = [...bar().querySelectorAll<HTMLButtonElement>(".flh-mb")];
    expect(btns.map((b) => b.textContent)).toEqual(HEADER_MENUS.map((m) => m.label));
    for (const b of btns) {
      const chev = b.querySelector("svg.flh-chev")!;
      expect(chev, b.textContent!).toBeTruthy();
      expect(chev.getAttribute("aria-hidden")).toBe("true");
    }
    expect(readFileSync(join(__dirname, "..", "styles", "flh.css"), "utf8")).toMatch(/\.flh \.flh-mb\.is-open \.flh-chev, [^{]*\{ transform: rotate\(180deg\); \}/);
  });
  it("each menu still opens on a click (or tap) and closes on Escape, one at a time, and says so to screen readers", () => {
    const c = bar();
    for (const m of HEADER_MENUS) {
      const b = c.querySelector<HTMLButtonElement>(`.flh-mb[data-menu="${m.id}"]`)!;
      expect(b.getAttribute("aria-haspopup")).toBe("true");
      fireEvent.click(b, { detail: 1 });
      expect(b.getAttribute("aria-expanded")).toBe("true");
      expect(c.querySelector(`.flh-pnl[data-menu="${m.id}"]`), m.label).toBeTruthy();
      expect(c.querySelectorAll(".flh-pnl")).toHaveLength(1);
      fireEvent.keyDown(b, { key: "Escape" });
      expect(b.getAttribute("aria-expanded")).toBe("false");
    }
  });
  it("leaves no styling behind for the old header's menus", () => {
    const tools = readFileSync(join(__dirname, "..", "styles", "tools.css"), "utf8");
    const luxe = readFileSync(join(__dirname, "..", "styles", "luxe.css"), "utf8");
    expect(tools).not.toMatch(/(^|[\s}])\.ddb svg/);
    expect(luxe).not.toMatch(/\.topnav/);
  });
});
