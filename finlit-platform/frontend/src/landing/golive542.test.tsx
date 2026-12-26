// @vitest-environment jsdom
// Task #542 (batch "copy"), the home page:
//   item 15 (lines 30, 126): signed in, the start buttons read "Go to dashboard" and go there; visitors keep "Start free" and sign-up;
//   item 65 (lines 87, 144): the plan table shows the prices, from the same data as /plans, and says "Payments open soon. Start on Free today." once;
//     since task #553 the prices follow lib/config SHOW_PRICES, the site's one switch: off until paid plans launch, each paid price reads
//     "Launching soon" on the home page and /plans alike (golive553.test.tsx holds both states);
//   line 149: the example's caption reads "From the report of 22 Nov 2026 · Reliance Industries".
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { LandingMarkup } from "./r926/Landing926";
import { initGoLive } from "./golive";

const TOUR = { src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" };
const noop = { navigate: () => {}, searchIndex: async () => ({ rows: [] }), quote: async () => null };
const setWidth = (w: number) => Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: w });
beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  (globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  HTMLMediaElement.prototype.play = function () { return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function () {};
  HTMLMediaElement.prototype.load = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
});
afterEach(() => { cleanup(); setWidth(1024); });

/** The home page as pages/Home.tsx starts it. */
function home(signedIn: boolean, width = 1440) {
  setWidth(width);
  const { container } = render(<main><LandingMarkup tour={TOUR} member={signedIn ? "" : null} /></main>);
  let stop = () => {};
  act(() => { stop = initGoLive({ redesign: true, ...noop, signedIn }); });
  return { container, stop: () => stop() };
}
const homeSrc = () => readFileSync(join(__dirname, "../pages/Home.tsx"), "utf8");

describe("task #542 item 15: the signed-in home page", () => {
  it("signed in: every start button reads Go to dashboard and links there; none says Start free", () => {
    const { container, stop } = home(true);
    const go = [...container.querySelectorAll<HTMLAnchorElement>("a.hh-go")].filter((a) => !a.closest(".lp-co-act"));
    expect(go.length).toBe(2);   // the hero and the plan table's Free column (task #926: the closing button opens the ways to start)
    expect(container.querySelector('a[href="/login?mode=signup"]')).toBeNull();
    for (const a of go) { expect(a.textContent!.trim()).toBe("Go to dashboard"); expect(a.getAttribute("href")).toBe("/dashboard"); }
    expect(container.textContent).not.toMatch(/Start free(?!\. Add Prism)/);   // the compare heading "Start free. Add Prism when you need it." stays
    stop();
  });
  it("a visitor keeps Start free and sign-up", () => {
    const { container, stop } = home(false);
    const go = [...container.querySelectorAll<HTMLAnchorElement>("a.hh-go")].filter((a) => !a.closest(".lp-co-act"));
    for (const a of go) { expect(a.textContent!.trim()).toBe("Start free"); expect(a.getAttribute("href")).toBe("/login?mode=signup"); }
    stop();
  });
  it("the phone plan view's Free button follows too", () => {
    const { container, stop } = home(true, 390);
    const free = [...container.querySelectorAll<HTMLAnchorElement>(".lq-pv a.hh-go")];
    expect(free.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Go to dashboard", "/dashboard"]]);
    stop();
  });
  it("Home passes who is signed in to the markup and to the page script", () => {
    expect(homeSrc()).toMatch(/signedIn,\n\s*redesign: true,[^\n]*\n\s*\}\), \[navigate, qc, signedIn\]\);/);
    expect(homeSrc()).toContain("<Landing926 tour={tour} live={goLiveOptions} member={user ? firstName(user.name) : null} />");
  });
});

describe("task #542 item 65: the home plan table follows the same prices as /plans (task #553: one switch, off until launch)", () => {
  it("the same price cells as /plans (Launching soon while SHOW_PRICES is off), no Coming soon, and one payments line", () => {
    expect(homeSrc()).not.toMatch(/pricesLive\s*:/);   // no page has its own price switch any more
    const { container, stop } = home(false);
    const head = container.querySelector(".lq-head")!;
    expect([...head.querySelectorAll(".lq-pr")].map((p) => p.textContent)).toEqual(["₹0", "Launching soon", "Launching soon", "Launching soon", "Launching soon", "Launching soon"]);
    expect(container.querySelector(".lq-soon")).toBeNull();
    const t = container.querySelector("#lp-cq")!.textContent!;
    expect(t).not.toContain("Prices are coming soon");
    expect(t.split("Payments open soon. Start on Free today.").length - 1).toBe(1);
    stop();
  });
});

describe("task #542 line 149: the examples name the report's date first", () => {
  it("Reliance and the fund example", () => {
    const { container } = render(<LandingMarkup tour={TOUR} />);
    const caps = [...container.querySelectorAll(".lp-sh-cap")].map((p) => p.textContent);
    expect(caps).toContain("From the report of 22 Nov 2026 · Reliance Industries · An example, not a recommendation");
    expect(caps).toContain("From the fund page of 23 Nov 2026 · Parag Parikh Flexi Cap Fund, Direct plan · An example, not a recommendation");
    expect(caps.join(" ")).not.toContain("From the live");
  });
});
