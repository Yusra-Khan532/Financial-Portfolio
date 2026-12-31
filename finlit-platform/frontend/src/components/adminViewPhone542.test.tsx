// @vitest-environment jsdom
// Task #542, item 41 (M41, 5 Dec 2026): "Admin View bar on phones. Move "View: Everything (admin)" into the account menu on screens under 760 px (admins
// only, but it takes 60 px)." Task #553 (HEADER-SPEC "Account menu", PhoneMenu.dc.html) keeps that rule on every screen: the view switch is "View the site
// as…" in the account menu's "Admins only" group and in the phone menu (components/header/PhoneMenu), for admins only; the strip under the header shows
// only while a plan is being previewed (it then says so, with Back to everything); the "Everything" strip and the header's select are gone.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const who = vi.hoisted(() => ({ admin: true }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()),
  useAuth: () => ({ user: { email: "a@b.c", name: "Asha" }, isAdmin: who.admin, ready: true, signOut: vi.fn(), planKey: "platinum" }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ theme: "light", toggleTheme: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/planGate", () => ({ useIsGold: () => false }));
vi.mock("./PageFeedback", () => ({ HelpActions: () => null }));
vi.mock("./SystemControl", () => ({ SystemControl: () => null }));
import { OPEN_PHONE_MENU, PhoneMenu } from "./header/PhoneMenu";
import { AdminViewStrip } from "./AdminViewSwitch";
import { setAdminView } from "../lib/adminView";

const css = readFileSync(join(__dirname, "..", "styles/adminView.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const openMenu = () => { render(<MemoryRouter initialEntries={["/"]}><PhoneMenu /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); }); return screen.getByRole("dialog", { name: "Menu" }); };
afterEach(() => { cleanup(); who.admin = true; localStorage.clear(); setAdminView("all"); });

describe("task #542 item 41 / task #553: the admin's view switch on a phone", () => {
  it("an admin finds 'View the site as…' with the view now on (Everything) in the phone menu, with every plan to choose", () => {
    const d = openMenu();
    const b = within(d).getByRole("button", { name: /^View the site as/ });
    expect(b.textContent).toBe("View the site as… Everything");
    fireEvent.click(b);
    expect([...within(d).getByRole("group", { name: "View the site as" }).querySelectorAll("button")].map((x) => [x.textContent, x.getAttribute("aria-pressed")]))
      .toEqual([["Everything", "true"], ["Free", "false"], ["Mutual Fund + ETF", "false"], ["Equity Portfolio", "false"], ["Combined", "false"], ["Gold", "false"], ["Platinum", "false"]]);
  });
  it("a member who is not an admin sees no such row", () => {
    who.admin = false;
    expect(openMenu().textContent).not.toContain("View the site as");
  });
  it("the strip under the header shows only while a plan is previewed, with Back to everything; no 'Everything' strip and no select anywhere", () => {
    const { container, unmount } = render(<AdminViewStrip />);
    expect(container.innerHTML).toBe("");
    unmount();
    setAdminView("gold");
    render(<AdminViewStrip />);
    expect(screen.getByRole("button", { name: "Back to everything" })).toBeTruthy();
    expect(document.querySelector("select")).toBeNull();
    expect(css).not.toMatch(/\.avw[^-]|\.avw-all|\.ma-avw/);
  });
});
