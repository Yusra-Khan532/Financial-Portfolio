// @vitest-environment jsdom
// Task #608 (the founder, 10 Dec 2026): "these 2 buttons shall hover properly across the page and not on the footer, as a person can have a problem at any
// part of the page so they can write about it properly. This shall be done in every page." Agreed shape: on a computer a slim tab on the right edge of the
// window opens Raise a Query and Share feedback; on a phone the two are rows in the floating Tools button's list (no new floating button); the footer has neither.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null, plan: null, ready: true, isAdmin: false }) }));
import { FeedbackTab, PageFeedbackHost } from "./PageFeedback";
import { ToolsButton } from "./mobile/MobileApp";
import { panel } from "../lib/pageFeedback";
import { HELP } from "../lib/navMenu";

const SRC = join(__dirname, "..");
const read = (p: string) => readFileSync(join(SRC, p), "utf8");
const strip = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const at = (path: string, ui: React.ReactNode) => render(
  <QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter></QueryClientProvider>);

beforeEach(() => { panel.set(null); localStorage.clear(); });
afterEach(() => { cleanup(); panel.set(null); });

describe("task #608: the right-edge tab on a computer", () => {
  it("is one small button; a click opens the two actions beside it, and each opens the page's dialog", () => {
    at("/funds", <><FeedbackTab /><PageFeedbackHost /></>);
    const tab = screen.getByRole("button", { name: "Feedback" });
    expect(tab.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("menu")).toBeNull();
    fireEvent.click(tab);
    expect(tab.getAttribute("aria-expanded")).toBe("true");
    const menu = screen.getByRole("menu", { name: /Raise a Query or Share feedback/ });
    const items = within(menu).getAllByRole("menuitem").map((b) => b.textContent);
    expect(items).toEqual(["Raise a Query", "Share feedback"]);
    expect(document.activeElement?.textContent).toBe("Raise a Query");   // the keyboard lands on the first action
    fireEvent.click(within(menu).getByRole("menuitem", { name: "Share feedback" }));
    expect(panel.get()).toBe("feedback");
    expect(screen.queryByRole("menu")).toBeNull();                       // the list closes, the dialog opens
    expect(screen.getByRole("dialog", { name: "Share feedback" })).toBeTruthy();
  });
  it("Escape and a click elsewhere close it; arrow keys move between the two", () => {
    at("/stocks/RELIANCE", <><p>page</p><FeedbackTab /></>);
    const tab = screen.getByRole("button", { name: "Feedback" });
    fireEvent.click(tab);
    fireEvent.keyDown(document, { key: "ArrowDown" });
    expect(document.activeElement?.textContent).toBe("Share feedback");
    fireEvent.keyDown(document, { key: "ArrowDown" });
    expect(document.activeElement?.textContent).toBe("Raise a Query");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    expect(document.activeElement).toBe(tab);
    fireEvent.click(tab);
    act(() => { fireEvent.pointerDown(screen.getByText("page")); });
    expect(screen.queryByRole("menu")).toBeNull();
  });
  it("is on every page but the team's /admin pages", () => {
    for (const p of ["/", "/funds", "/funds/120503", "/screener", "/stocks/RELIANCE", "/markets", "/plans", "/blog"]) {
      at(p, <FeedbackTab />);
      expect(screen.getAllByRole("button", { name: "Feedback" }).length, p).toBe(1);
      cleanup();
    }
    at("/admin/feedback", <FeedbackTab />);
    expect(screen.queryByRole("button", { name: "Feedback" })).toBeNull();
  });
  it("sits in the window's right edge, 28 px wide, above the page and under menus and dialogs; hidden on phones, in print and while FinLit AI is open", () => {
    const css = strip(read("styles/pagefeedback.css"));
    expect(css).toMatch(/\.pf-tab \{ position: fixed; right: 0; top: 50%; transform: translateY\(-50%\); z-index: var\(--z-tray\);/);
    expect(css).toMatch(/\.pf-tab-b \{ writing-mode: vertical-rl;[^}]*width: 28px;/);
    expect(css).toMatch(/@media \(max-width: 860px\) \{ \.pf-tab \{ display: none; \} \}/);
    expect(css).toMatch(/@media print \{[^}]*\.pf-tab \{ display: none !important; \}/);
    expect(css).toContain("body:has(.ai.aif) .pf-tab { display: none; }");
    // 11 Dec 2026: wherever the page reaches the window's edge (any layout, any width), its right gutter makes room for the 28 px tab
    expect(css).toContain("@media (min-width: 861px) { body:has(.pf-tab):not(:has(.ai.aif)) #main .wrap:not(.wrap .wrap) { padding-right: max(36px, env(safe-area-inset-right, 0px)); } }");
    expect(css).not.toMatch(/pf-dock|pf-fab/);                          // task #310 part D: still no dock
  });
});

describe("task #608: the phone has the two in the Tools button's list", () => {
  it("Raise a Query and Share feedback are rows of the list, just above All tools, and open the dialog", () => {
    at("/funds", <><ToolsButton /><PageFeedbackHost /></>);
    fireEvent.click(screen.getByRole("button", { name: "Tools" }));
    const list = screen.getByRole("menu", { name: "Tools" });
    const rows = within(list).getAllByRole("menuitem");
    expect(rows.slice(-3).map((r) => r.textContent)).toEqual(["Raise a Query", "Share feedback", "All tools"]);
    expect(rows.every((r) => r.classList.contains("ma-fr"))).toBe(true);   // the arrow keys walk them with the tools
    fireEvent.click(within(list).getByRole("menuitem", { name: "Raise a Query" }));
    expect(panel.get()).toBe("query");
    expect(screen.getByRole("dialog", { name: "Raise a query" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Tools" }).getAttribute("aria-expanded")).toBe("false");
  });
  it("one floating button only: no second one for feedback; not on /admin", () => {
    at("/stocks/RELIANCE", <ToolsButton />);
    expect(document.querySelectorAll(".ma-fab").length).toBe(1);
    expect(document.querySelector(".pf-tab, .pf-dock, .pf-fab")).toBeNull();
    cleanup();
    at("/admin/users", <ToolsButton />);
    fireEvent.click(screen.getByRole("button", { name: "Tools" }));
    expect(screen.queryByRole("menuitem", { name: "Raise a Query" })).toBeNull();
  });
});

describe("task #608: not on the footer", () => {
  it("the footer has no Raise a Query or Share feedback; the left menu and the phone menu keep them", () => {
    const layout = read("components/Layout.tsx");
    expect(layout).not.toMatch(/<HelpActions\b|foot-help/);
    expect(layout).toContain("{!bare && <FeedbackTab />}");
    expect(strip(read("styles/ai-top.css"))).not.toContain("foot-help");
    expect(read("components/header/PhoneMenu.tsx")).toMatch(/<HelpActions className="flh-b flh-pm-row"/);
    expect(HELP.pages.map((p) => p.label)).toEqual(expect.arrayContaining(["Raise a Query", "Share feedback"]));
  });
});
