// @vitest-environment jsdom
// Task #961, fix 15, and the brief's "Keep it fixed": one overlay at a time. What the visitor opened comes first, then the cookie bar; nothing opens by itself.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { useState } from "react";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { OneOverlay } from "../components/OneOverlay";
import { CookieBanner } from "../components/CookieBanner";
import { resetAnalyticsForTest, setAnalyticsActiveForTest } from "./analytics";
import { overlaysShowing } from "./oneOverlay";

function Box({ name, inner }: { name: string; inner?: string }) {
  const [on, setOn] = useState(false);
  return <><button onClick={() => setOn(true)}>open {name}</button>
    {on && <div role="dialog" aria-label={name} style={{ position: "fixed" }}><button aria-label="Close" onClick={() => setOn(false)}>×</button>{inner && <Box name={inner} />}</div>}</>;
}
const tick = async () => { await act(async () => { await new Promise((r) => setTimeout(r, 340)); }); };
const press = (n: string) => { const b = screen.getByRole("button", { name: n }); fireEvent.pointerDown(b); fireEvent.click(b); };
const open = () => screen.queryAllByRole("dialog").map((d) => d.getAttribute("aria-label"));
const bar = () => screen.queryByRole("region", { name: "Cookie choice" });

beforeEach(() => {
  resetAnalyticsForTest(); setAnalyticsActiveForTest(true); localStorage.clear();
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ left: 10, top: 10, right: 200, bottom: 100, width: 190, height: 90, x: 10, y: 10, toJSON: () => ({}) });
});
afterEach(() => { cleanup(); setAnalyticsActiveForTest(null); vi.restoreAllMocks(); });

describe("one overlay at a time", () => {
  it("the cookie bar steps aside for what the visitor opened, and comes back when that closes", async () => {
    render(<MemoryRouter><OneOverlay /><CookieBanner /><Box name="A" /></MemoryRouter>);
    await tick(); expect(bar()).toBeTruthy();
    press("open A"); await tick();
    expect(open()).toEqual(["A"]); expect(bar()).toBeNull();
    press("Close"); await tick();
    expect(open()).toEqual([]); expect(bar()).toBeTruthy();
  });
  it("opening a second one closes the first, in either order", async () => {
    render(<MemoryRouter><OneOverlay /><Box name="A" /><Box name="B" /></MemoryRouter>);
    for (const [x, y] of [["A", "B"], ["B", "A"]]) {
      press("open " + x); await tick(); press("open " + y); await tick();
      expect(open()).toEqual([y]);
      press("Close"); await tick(); expect(open()).toEqual([]);
    }
  });
  it("one opened from inside another keeps it: a dialog's own question, a list in a dialog", async () => {
    render(<MemoryRouter><OneOverlay /><Box name="A" inner="A's question" /></MemoryRouter>);
    press("open A"); await tick(); press("open A's question"); await tick();
    expect(open()).toEqual(["A", "A's question"]); expect(overlaysShowing().length).toBe(1);
  });
});

describe("nothing opens by itself", () => {
  const read = (p: string) => readFileSync(resolve(process.cwd(), "src", p), "utf8");
  it("the home page mounts no pop-up (the Launching soon card came on the first scroll)", () => { expect(read("pages/Home.tsx")).not.toMatch(/<LaunchSoon/); });
  it("the rule is mounted for the whole site; an alert's card and the new-version bar wait for it and for the cookie bar", () => {
    expect(read("components/Layout.tsx")).toContain("<OneOverlay />");
    expect(read("components/Notifications.tsx")).toContain("if (!shown.length || busy || cookie) return");
    expect(read("components/UpdateBanner.tsx")).toContain("dismissed === key || busy || cookie) return null;");
  });
});
