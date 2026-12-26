// @vitest-environment jsdom
// Task #666: the landing page's plain links ("See a sample company report", "Start free") open inside the site from its first draw. Until landing/golive.js
// ran (the page: landing/r926/Landing926.tsx, siteLink in r926/views.ts), which waits for the load event and two more frames, a quick tap on one loaded the whole site again.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Home } from "./Home";
import "../landing/r926/Landing926";   // the page is a file of its own (task #926): here already, so it is drawn at once

const golive = vi.hoisted(() => ({ init: vi.fn(), stop: vi.fn() }));
vi.mock("../landing/golive", () => ({ initGoLive: golive.init }));
vi.mock("../landing/OpeningAnimation", () => ({ OpeningAnimation: () => null }));
vi.mock("../landing/LaunchSoon", () => ({ LaunchSoon: () => null }));

let ready: DocumentReadyState = "loading";
const Where = () => { const l = useLocation(); return <output>{l.pathname + l.search + l.hash}</output>; };
const open = async () => {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Home /><Where /></MemoryRouter></QueryClientProvider>);
  await vi.waitFor(() => expect(document.querySelector("a.lp-sample")).toBeTruthy());
};
/** A click; true when the page took it (the browser would otherwise load the address as a new page). */
const click = (el: Element, init: MouseEventInit = {}) => {
  const e = new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, ...init });
  const stop = (x: Event) => { taken = x.defaultPrevented; x.preventDefault(); };   // jsdom cannot load a page
  let taken = false;
  window.addEventListener("click", stop, { once: true });
  act(() => { el.dispatchEvent(e); });
  return taken;
};
const at = () => document.querySelector("output")!.textContent;

beforeEach(() => {
  ready = "loading"; golive.init.mockReset().mockReturnValue(golive.stop);
  vi.spyOn(document, "readyState", "get").mockImplementation(() => ready);
  vi.stubGlobal("matchMedia", (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} }));
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("the landing page's links before golive.js runs", () => {
  it.each([["a.lp-sample", "/stocks/RELIANCE"], ["a.hh-go", "/login?mode=signup"], ['a[href*="#fd-score"]', "/funds/122639#fd-score"]])("%s opens inside the site", async (sel, to) => {
    await open();
    expect(click(document.querySelector(sel)!)).toBe(true);
    expect(golive.init).not.toHaveBeenCalled();
    expect(at()).toBe(to);
  });
  it("a click for a new tab, on a link with a target or on something else is left to the browser", async () => {
    await open();
    const a = document.querySelector<HTMLAnchorElement>("a.lp-sample")!;
    for (const init of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { button: 1 }]) expect(click(a, init)).toBe(false);
    a.target = "_blank";
    expect(click(a)).toBe(false);
    expect(click(document.querySelector("#hh-title")!)).toBe(false);
    expect(at()).toBe("/");
  });
  it("steps aside once golive.js runs, which opens them itself: never both", async () => {
    ready = "complete";
    await open();
    await vi.waitFor(() => expect(golive.init).toHaveBeenCalledTimes(1));
    expect(click(document.querySelector("a.lp-sample")!)).toBe(false);
    expect(at()).toBe("/");
  });
});
