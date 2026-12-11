// @vitest-environment jsdom
// Task #471 (the team, 28 Nov 2026: "remove these arrows from the header in home page"): the header menus showed their name only, with no down arrow.
// Task #553 (developer files of 6 Dec 2026) brought a chevron back on all seven menus. Task #651 (the team, 11 Dec 2026: "remove these arrows", the six
// arrows marked from My portfolio to Plans on an app page): those six show their name alone on EVERY page; More keeps its arrow (not marked), which still
// turns over while its menu is open. What #471 also asked stays: each menu opens by mouse, keyboard and touch, one at a time.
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

describe("task #471 / #553 / #651: the header menu buttons", () => {
  it("task #651: the six marked menus have no arrow, More keeps its arrow (hidden from screen readers), on every page", () => {
    const btns = [...bar().querySelectorAll<HTMLButtonElement>(".flh-mb")];
    expect(btns.map((b) => b.textContent)).toEqual(HEADER_MENUS.map((m) => m.label));
    const withArrow = btns.filter((b) => b.querySelector("svg.flh-chev")).map((b) => b.textContent);
    expect(withArrow).toEqual(["More"]);   // the bug: all seven drew one on every page but the landing page
    expect(btns.find((b) => b.textContent === "More")!.querySelector("svg.flh-chev")!.getAttribute("aria-hidden")).toBe("true");
    expect(HEADER_MENUS.filter((m) => m.arrow).map((m) => m.id)).toEqual(["more"]);
    expect(readFileSync(join(__dirname, "..", "styles", "flh.css"), "utf8")).toMatch(/\.flh \.flh-mb\.is-open \.flh-chev, [^{]*\{ transform: rotate\(180deg\); \}/);
  });
  it("task #651: the menus without an arrow are still menus to a screen reader and still open from the keyboard", () => {
    const c = bar();
    for (const m of HEADER_MENUS) {
      const b = c.querySelector<HTMLButtonElement>(`.flh-mb[data-menu="${m.id}"]`)!;
      expect(b.getAttribute("aria-haspopup"), m.label).toBe("true");
      fireEvent.keyDown(b, { key: "ArrowDown" });
      expect(b.getAttribute("aria-expanded"), m.label).toBe("true");
      fireEvent.keyDown(b, { key: "Escape" });
    }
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
