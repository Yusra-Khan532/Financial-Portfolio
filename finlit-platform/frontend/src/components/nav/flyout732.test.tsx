// @vitest-environment jsdom
// Task #732: the team's calculators QA report (12 Dec 2026), Q01 (the Calculators flyout stays open while scrolling, and opens again after Escape) and Q02
// (the "new notices" card covers a calculator's results on every page opened, even after it was closed).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ notices: { items: [] as unknown[], ready: false } }));
vi.mock("../../lib/auth", async (orig) => {
  const real = await orig<typeof import("../../lib/auth")>();
  const auth = () => ({ user: { id: "m1" }, planKey: "free", isAdmin: false, ready: true, plan: "basic", limits: real.LIMITS.basic, seesAll: false, showcase: [], prismReportsPerDay: null, features: [], refresh: async () => undefined, signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../../lib/alerts", async (orig) => ({
  ...(await orig<typeof import("../../lib/alerts")>()),
  useAlerts: () => ({ alerts: [] }), useBrowserNotify: () => undefined,
  useNotices: () => ({ items: st.notices.items, unread: st.notices.items.length, markRead: () => undefined, clear: () => undefined, loading: !st.notices.ready, ready: st.notices.ready }),
}));
import { prefs } from "../../lib/prefs";
import { AppShell } from "../AppShell";
import { TipLayer } from "./parts";
import { SIDE_TIMING } from "./SideNav";
import { AlertToasts } from "../Notifications";

class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
(window as unknown as { PointerEvent: typeof PE }).PointerEvent = PE;

const show = () => render(<MemoryRouter initialEntries={["/eps-calculator"]}><Routes><Route element={<AppShell />}><Route path="*" element={<p>page</p>} /></Route></Routes><TipLayer /></MemoryRouter>);
const calc = () => screen.getByRole("button", { name: "Valuation & SIP calculators" });
const fly = () => screen.queryByRole("group", { name: "Valuation & SIP calculators" });

beforeEach(() => { prefs.set({ navPosition: "side" }, true); vi.useFakeTimers(); st.notices = { items: [], ready: false }; });
afterEach(() => { cleanup(); localStorage.clear(); sessionStorage.clear(); vi.useRealTimers(); document.getElementById("root")?.remove(); });

describe("task #732 Q01: the Calculators flyout", () => {
  it("closes when the page scrolls, opened by hover or by a click", () => {
    show();
    fireEvent.pointerEnter(calc(), { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(SIDE_TIMING.openSide + 5); });
    expect(fly()).toBeTruthy();
    act(() => { window.dispatchEvent(new Event("scroll")); });
    expect(fly()).toBeNull();
    fireEvent.click(calc());   // clicked open (pinned)
    expect(fly()).toBeTruthy();
    act(() => { window.dispatchEvent(new Event("scroll")); });
    expect(fly()).toBeNull();
  });

  it("after Escape (focus back on the item) it does not open again on hover until the pointer has left the item", () => {
    show();
    fireEvent.pointerEnter(calc(), { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(SIDE_TIMING.openSide + 5); });
    expect(fly()).toBeTruthy();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(fly()).toBeNull();
    expect(document.activeElement).toBe(calc());
    fireEvent.pointerEnter(calc(), { pointerType: "mouse" });   // a re-entry the page's movement causes, without leaving
    act(() => { vi.advanceTimersByTime(1000); });
    expect(fly()).toBeNull();
    fireEvent.pointerLeave(calc(), { pointerType: "mouse" });
    fireEvent.pointerEnter(calc(), { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(SIDE_TIMING.openSide + 5); });
    expect(fly()).toBeTruthy();   // a real new hover opens it as before
  });

  it("closed by a second click, it is not reopened by the hover still resting on it", () => {
    show();
    fireEvent.click(calc());
    expect(fly()).toBeTruthy();
    fireEvent.click(calc());
    expect(fly()).toBeNull();
    fireEvent.pointerEnter(calc(), { pointerType: "mouse" });
    act(() => { vi.advanceTimersByTime(1000); });
    expect(fly()).toBeNull();
  });
});

describe("task #732 Q02: the new-notices card", () => {
  const n = (id: number, kind = "alert") => ({ id, kind, title: `Notice ${id}`, body: "", link: "/alerts", read: false, createdAt: new Date().toISOString() });
  const mount = () => render(<MemoryRouter><AlertToasts /></MemoryRouter>);
  it("does not pop up for notices that were already there when the page opened (it did, on every page, because it counted before the list arrived)", () => {
    const v = mount();
    st.notices = { items: [n(1, "notice"), n(2), n(3)], ready: true };   // the server's list arrives after the first render
    v.rerender(<MemoryRouter><AlertToasts /></MemoryRouter>);
    expect(document.querySelector(".alx-toast")).toBeNull();
  });
  it("pops up for a notice that arrives while the page is open, closes by itself after 6 s, and a closed card does not come back on the next page", () => {
    st.notices = { items: [n(1)], ready: true };
    const v = mount();
    st.notices = { items: [n(1), n(2, "notice"), n(3)], ready: true };
    v.rerender(<MemoryRouter><AlertToasts /></MemoryRouter>);
    expect(document.querySelector(".alx-sum b")!.textContent).toBe("2 new notices");
    fireEvent.click(screen.getByRole("button", { name: "Dismiss" }));
    expect(document.querySelector(".alx-toast")).toBeNull();
    cleanup();
    // the next page of the same visit: the list loads with 2 and 3 unread, then a fourth arrives
    st.notices = { items: [], ready: false };
    const w = mount();
    st.notices = { items: [n(1)], ready: true };
    w.rerender(<MemoryRouter><AlertToasts /></MemoryRouter>);
    st.notices = { items: [n(1), n(2, "notice"), n(3), n(4)], ready: true };
    w.rerender(<MemoryRouter><AlertToasts /></MemoryRouter>);
    expect([...document.querySelectorAll(".alx-toast")].map((t) => t.textContent)).toHaveLength(1);   // only 4: 2 and 3 were closed
    act(() => { vi.advanceTimersByTime(6100); });
    expect(document.querySelector(".alx-toast")).toBeNull();
  });
});
