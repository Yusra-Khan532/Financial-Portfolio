// @vitest-environment jsdom
// Task #630 (points 8, 16 and 17): the side menu's flyouts (the Calculators one on the P/E, EPS & PEG calculator, and the same component for every item).
// 8: a clicked-open flyout used to stay open over the page while its item kept the focus, and the page's (i) explanations opened under it. It now closes
//    about 150 ms after the pointer leaves it or its item, and on a click outside; it sits in the app's own layer one step under the explanations.
// 16: one dark tooltip everywhere (the flyout's were cream in the dark theme); the i keeps its glyph on hover.
// 17: the flyout is opaque from its first frame (it only moves in, no fade).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("../../lib/auth", async (orig) => {
  const real = await orig<typeof import("../../lib/auth")>();
  const auth = () => ({ user: null, planKey: "free", isAdmin: false, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, showcase: [], prismReportsPerDay: null, features: [], refresh: async () => undefined, signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../../lib/alerts", () => ({ useAlerts: () => ({ alerts: [] }), useNotices: () => ({ unread: 0 }) }));
import { prefs } from "../../lib/prefs";
import { AppShell } from "../AppShell";
import { TipLayer } from "./parts";
import { SIDE_TIMING } from "./SideNav";

// jsdom has no PointerEvent: React reads pointerType (and clientX/Y) from the native event (as in nav43.test.tsx)
class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
(window as unknown as { PointerEvent: typeof PE }).PointerEvent = PE;

const css = readFileSync(join(__dirname, "..", "..", "styles", "nav43.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const overlay = readFileSync(join(__dirname, "..", "..", "styles", "overlay.css"), "utf8");
const show = () => render(<MemoryRouter initialEntries={["/eps-calculator"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes><TipLayer /></MemoryRouter>);
const calc = () => screen.getByRole("button", { name: "Calculators" });
const fly = () => screen.queryByRole("group", { name: "Calculators" });

beforeEach(() => { prefs.set({ navPosition: "side" }, true); vi.useFakeTimers(); });
afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); vi.useRealTimers(); document.getElementById("root")?.remove(); });

describe("task #630 (8): the Calculators flyout closes when the pointer leaves, and on a click outside", () => {
  it("the side menu's close delay is about 150 ms", () => {
    expect(SIDE_TIMING.close).toBe(150);
  });

  it("clicked open (pinned, its item focused), it closes 150 ms after the pointer leaves the item; it used to stay open", () => {
    show();
    calc().focus();
    fireEvent.click(calc());
    expect(fly()).toBeTruthy();
    expect(document.activeElement).toBe(calc());
    // the clear click-catcher appears under the still pointer: that is not a leave
    fireEvent.pointerLeave(calc(), { pointerType: "mouse", relatedTarget: document.querySelector(".nv-catch") });
    act(() => { vi.advanceTimersByTime(1000); });
    expect(fly()).toBeTruthy();
    // the pointer moves off the item (over the catcher): closed after ~150 ms
    const r = calc().getBoundingClientRect();
    fireEvent.pointerMove(document.querySelector(".nv-catch")!, { pointerType: "mouse", clientX: r.right + 400, clientY: r.bottom + 400 });
    act(() => { vi.advanceTimersByTime(100); });
    expect(fly()).toBeTruthy();
    act(() => { vi.advanceTimersByTime(60); });
    expect(fly()).toBeNull();
  });

  it("reaching the flyout keeps it open; leaving the flyout closes it after 150 ms", () => {
    show();
    fireEvent.click(calc());
    const f = fly()!;
    fireEvent.pointerLeave(calc(), { pointerType: "mouse" });
    fireEvent.pointerEnter(f, { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(1000); });
    expect(fly()).toBeTruthy();
    fireEvent.pointerLeave(f, { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(160); });
    expect(fly()).toBeNull();
  });

  it("a click outside closes a flyout opened by hover (the catcher handles a clicked-open one)", () => {
    show();
    fireEvent.pointerEnter(calc(), { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(SIDE_TIMING.openSide + 5); });
    expect(fly()).toBeTruthy();
    fireEvent.pointerDown(fly()!, { pointerType: "mouse" });   // inside: stays
    expect(fly()).toBeTruthy();
    fireEvent.pointerDown(screen.getByText("page"), { pointerType: "mouse" });
    expect(fly()).toBeNull();
  });

  it("the keyboard still opens it (Enter is a click) and Esc closes it", () => {
    show();
    calc().focus();
    fireEvent.click(calc());   // a button's Enter / Space
    act(() => { vi.advanceTimersByTime(2000); });
    expect(fly()).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(fly()).toBeNull();
  });

  it("tooltips open above it: it renders in the app's layer (#root) one z-step under the popover layer that the (i) explanations use", () => {
    const root = document.createElement("div"); root.id = "root"; document.body.appendChild(root);
    render(<MemoryRouter initialEntries={["/eps-calculator"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes></MemoryRouter>, { container: root });
    fireEvent.click(calc());
    expect(fly()!.parentElement).toBe(root);   // not <body>, where it sat above everything inside #root (a stacking context), the explanations included
    expect(css).toMatch(/\.nv-fly \{ position: fixed; z-index: calc\(var\(--z-popover, 400\) - 1\);/);
    expect(overlay).toMatch(/:root:root :is\(\.pop, \.chh-p, \.plf-note\) \{ z-index: var\(--z-popover\); \}/);
    expect(css).toMatch(/\.nv-catch \{[^}]*z-index: calc\(var\(--z-popover, 400\) - 2\)/);
  });
});

describe("task #630 (16, 17): one dark tooltip, a visible i, an opaque flyout", () => {
  // 26 Dec 2026 (the owner: "check if the visibility in the dark mode is right and easy for the user to see"): dark on dark could not be told from the menu
  // behind it, so on the dark theme the explanation is the light sheet again; on the light theme it stays the page tooltip's dark
  it("16. the flyout's tooltip is the page tooltip's dark (--pop-bg, light text) on the light theme, and the light sheet with dark text on the dark theme", () => {
    const tip = css.match(/\.nv-tip \{([^}]*)\}/)![1];
    expect(tip).toContain("background: var(--pop-bg);");
    expect(tip).toContain("color: var(--ui-nv-white);");
    expect(tip).not.toContain("--ui-nv-tip-bg");
    expect(css).toMatch(/:root\[data-theme="dark"\] \.nv-tip \{ background: var\(--ui-nv-tip-bg\); color: var\(--ui-nv-tip-fg\);/);
  });
  it("16. the i turns green on hover, ring and glyph alike, also on a hovered row, so the glyph never takes a fill's colour", () => {
    expect(css).toMatch(/\.nv-item \.nv-i:is\(:hover, \[aria-expanded="true"\]\) \{ border-color: var\(--pri\); color: var\(--pri\); \}/);
    expect(css).toMatch(/^\.nv-i \{[^}]*background: none;/m);
  });
  it("17. the flyout only moves in: its animation has no opacity, so it is opaque from the first frame", () => {
    expect(css).toMatch(/\.nv-fly\.nv-in \{ animation: nv-fly-in 200ms var\(--ui-nv-ease\); \}/);
    const kf = css.match(/@keyframes nv-fly-in \{([^\n]*)\}/)![1];
    expect(kf).toContain("transform");
    expect(kf).not.toContain("opacity");
    expect(css).toMatch(/\.nv-fly\.nv-in \{ animation: none; \}/);   // and nothing moves under reduced motion
  });
});
