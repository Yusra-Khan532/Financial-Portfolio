// @vitest-environment jsdom
// Task #666: the first page opened is drawn when its file is here, not after React's own 0.3 s pause; later pages keep that pause. On a clock of our own, so
// a busy machine changes nothing: it is set before React is loaded, as React keeps the timers it finds then.
import { afterAll, afterEach, beforeEach, expect, it, vi } from "vitest";
vi.hoisted(() => vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout", "setImmediate", "clearImmediate", "performance", "Date"] }));
import { cleanup, render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider } from "react-router";
import { FONTS_WAIT_MS, resetFirstPage } from "../lib/firstPage";
import { lazyPage } from "../lib/resilience";
import { PageSlot } from "./PageSlot";

const REACT_PAUSE_MS = 300;
beforeEach(resetFirstPage);
afterEach(() => { cleanup(); Reflect.deleteProperty(document, "fonts"); });
afterAll(() => { vi.useRealTimers(); });
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const fonts = (ready: Promise<unknown>) => Object.defineProperty(document, "fonts", { configurable: true, value: { status: "loading", ready } });
/** Opens a page whose file takes `ms` to come: when it is drawn, in ms from the start. */
async function drawnAt(ms: number): Promise<number> {
  const Page = lazyPage(() => wait(ms).then(() => ({ default: () => <h1>The page</h1> })));
  const router = createMemoryRouter([{ element: <PageSlot />, children: [{ path: "/", element: <Page /> }] }]);
  const start = performance.now();
  const { container, unmount } = render(<RouterProvider router={router} />);
  expect(container.querySelector('[role="status"]')).toBeTruthy();   // the loading logo, as before
  while (!container.querySelector("h1")) { await vi.advanceTimersByTimeAsync(1); if (performance.now() - start > 3000) throw new Error("the page was never drawn"); }
  expect(container.querySelector('[role="status"]')).toBeNull();
  const at = performance.now() - start;
  unmount();
  return at;
}
const near = (at: number, ms: number) => { expect(at).toBeGreaterThanOrEqual(ms); expect(at).toBeLessThanOrEqual(ms + 10); };

it("the first page at once, the next after React's pause", async () => {
  near(await drawnAt(30), 30);
  near(await drawnAt(30), REACT_PAUSE_MS);
});
it("a file that comes at once still draws the first page at once", async () => {
  near(await drawnAt(0), 0);
});
it("fonts still on their way: the page waits for them, also past React's own retry", async () => {
  fonts(wait(120));
  near(await drawnAt(30), 120);
  resetFirstPage(); fonts(wait(380));
  near(await drawnAt(200), 380);
});
it("fonts that never come: 0.5 s at most", async () => {
  fonts(new Promise(() => undefined));
  near(await drawnAt(30), 30 + FONTS_WAIT_MS);
});
