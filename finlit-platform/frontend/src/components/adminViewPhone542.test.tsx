// @vitest-environment jsdom
// Task #542, item 41 (M41, 5 Dec 2026): "Admin View bar on phones. Move "View: Everything (admin)" into the account menu on screens under 760 px (admins
// only, but it takes 60 px)." Under 860 px the header's account button is not drawn (mobile-app.css): the account is the top of the phone's Menu sheet, so
// the switch goes there; the strip under the header is not drawn under 760 px unless a plan is being previewed (it then says so, with Back to everything).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const who = vi.hoisted(() => ({ admin: true }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { email: "a@b.c", name: "Asha" }, isAdmin: who.admin, ready: true, signOut: vi.fn(), planKey: "platinum" }) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ theme: "light", toggleTheme: vi.fn(), plan: "basic" }) }));
vi.mock("../lib/planGate", () => ({ useIsGold: () => false }));
vi.mock("./PageFeedback", () => ({ HelpActions: () => null }));
vi.mock("./SystemControl", () => ({ SystemControl: () => null }));
import { MobileMenu, OPEN_PHONE_MENU } from "./mobile/MobileApp";

const css = readFileSync(join(__dirname, "..", "styles/adminView.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const openMenu = () => { render(<MemoryRouter initialEntries={["/"]}><MobileMenu /></MemoryRouter>); act(() => { dispatchEvent(new Event(OPEN_PHONE_MENU)); }); return screen.getByRole("dialog", { name: "Menu" }); };
afterEach(() => { cleanup(); who.admin = true; localStorage.clear(); });

describe("task #542 item 41: the admin's View switch on a phone", () => {
  it("an admin finds 'View: Everything (admin)' in the account part of the Menu", () => {
    const d = openMenu();
    const row = d.querySelector(".ma-row.ma-avw") as HTMLElement;
    expect(row.textContent).toContain("Admin view");
    const sel = within(row).getByRole("combobox", { name: "View the site as" }) as HTMLSelectElement;
    expect(row.querySelector(".avw.avw-acct .avw-k")!.textContent).toBe("View");
    expect(sel.selectedOptions[0].textContent).toBe("Everything (admin)");
  });
  it("a member who is not an admin sees no such row", () => {
    who.admin = false;
    expect(openMenu().querySelector(".ma-avw, .avw")).toBeNull();
  });
  it("under 760 px the 'Everything' strip and its switch are not drawn; the Menu's row is; above it nothing changes", () => {
    expect(css).toMatch(/\.avw\.avw-acct, \.ma-row\.ma-avw \{ display: none; \}/);                         // wider screens: the header or the strip as before
    const phone = css.slice(css.indexOf("@media (max-width: 759px)"));
    expect(phone).toMatch(/\.avw-strip\.avw-all \{ display: none; \}/);
    expect(phone).toMatch(/\.avw-strip \.avw-mob \{ display: none; \}/);
    expect(phone).toMatch(/\.ma-row\.ma-avw \{ display: flex; \}/);
    expect(phone).toMatch(/\.avw\.avw-acct \{ display: inline-flex;/);
    expect(css).toMatch(/@media \(max-width: 860px\) \{ \.avw:not\(\.avw-mob\) \{ display: none; \}/);    // 760 to 860 px: the strip as before
  });
});
