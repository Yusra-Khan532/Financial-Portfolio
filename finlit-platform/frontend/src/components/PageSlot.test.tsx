// @vitest-environment jsdom
// Task #666: the first page opened is drawn when its file is here, not after React's own 0.3 s pause; later pages keep that pause.
import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, expect, it } from "vitest";
import { createMemoryRouter, RouterProvider } from "react-router";
import { resetFirstPage } from "../lib/firstPage";
import { lazyPage } from "../lib/resilience";
import { PageSlot } from "./PageSlot";

beforeEach(resetFirstPage);
afterEach(() => { cleanup(); Reflect.deleteProperty(document, "fonts"); });
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
/** Opens a page whose file takes `ms` to come; how long after that it is drawn. */
async function drawnAfter(ms: number): Promise<number> {
  let came = 0;
  const Page = lazyPage(() => wait(ms).then(() => { came = performance.now(); return { default: () => <h1>The page</h1> }; }));
  const router = createMemoryRouter([{ element: <PageSlot />, children: [{ path: "/", element: <Page /> }] }]);
  const { container, unmount } = render(<RouterProvider router={router} />);
  expect(container.querySelector('[role="status"]')).toBeTruthy();   // the loading logo, as before
  while (!container.querySelector("h1")) { await wait(2); if (came && performance.now() - came > 3000) throw new Error("the page was never drawn"); }
  const took = performance.now() - came;
  expect(container.querySelector('[role="status"]')).toBeNull();
  unmount();
  return took;
}
it("the first page at once, the next after React's pause", async () => {
  expect(await drawnAfter(30)).toBeLessThan(150);
  expect(await drawnAfter(30)).toBeGreaterThan(200);
});
it("a file that comes before the loading screen is up still draws the first page", async () => {
  expect(await drawnAfter(0)).toBeLessThan(150);
});
it("fonts still on their way: the page waits for them, 0.5 s at most", async () => {
  const fonts = (ready: Promise<unknown>) => Object.defineProperty(document, "fonts", { configurable: true, value: { status: "loading", ready } });
  fonts(wait(120));
  const took = await drawnAfter(30);
  expect(took).toBeGreaterThan(60); expect(took).toBeLessThan(220);
  resetFirstPage(); fonts(wait(380));   // later than React's own retry: it must not draw the page in the stand-in font either
  expect(await drawnAfter(200)).toBeGreaterThan(150);
  resetFirstPage(); fonts(new Promise(() => undefined));
  expect(await drawnAfter(30)).toBeLessThan(800);
});
