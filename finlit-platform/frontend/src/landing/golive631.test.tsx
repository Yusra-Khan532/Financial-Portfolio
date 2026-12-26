// @vitest-environment jsdom
// Task #631 (UI/UX audit, 9 Dec 2026), the home page and /plans:
//   H1  "'Where would you like to begin?' cards print the plan name twice (Gold / Gold, Platinum / Platinum …). Fix: render the plan once; use the
//       second line for what the plan unlocks": the page starts its script again when it learns the visitor is signed in, and the first run's plan
//       line stayed. The cleanup now takes it away; the line also says how many tools the plan has, from the plan table's counts.
//   H8  "the 'Go to dashboard' button in the Free column has no side padding; the text touches the pill edges".
//   H11 "'Notify me' for a signed-in user goes to /login?mode=signup … with no confirmation. Fix: register interest in place and show 'We'll email you
//       when Gold opens'".
//   PL2 "Plans copy says 'Gold and Platinum open everything' but Gold opens 41 of 45 tools".
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { LandingMarkup } from "./r926/Landing926";
import { initGoLive } from "./golive";
import { PLANS } from "./goliveData.js";
import { plansLede } from "../pages/Plans";
import { notifyPlan } from "../lib/account";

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
  Element.prototype.scrollIntoView = function () {};
});
afterEach(() => { cleanup(); setWidth(1024); vi.restoreAllMocks(); });

type Opts = Partial<Parameters<typeof initGoLive>[0]>;
function page(width = 1440) {
  setWidth(width);
  return render(<main><LandingMarkup tour={TOUR} /></main>).container;
}
function start(o: Opts = {}) { let stop = () => {}; act(() => { stop = initGoLive({ redesign: true, ...noop, ...o }); }); return () => act(() => stop()); }
const planLines = (c: HTMLElement) => [...c.querySelectorAll<HTMLElement>("[data-goplan]")].map((b) => [...b.querySelectorAll(".lp-go-p")].map((p) => p.textContent));
const notes = (c: HTMLElement) => [...c.querySelectorAll<HTMLAnchorElement>("#lp-cq a.btn.hh-ghost")];
const flush = () => act(async () => { for (let i = 0; i < 5; i++) await Promise.resolve(); });

describe("task #631 H1: each 'Where to begin' card names its plan once", () => {
  it("the page starting its script again (signed out, then signed in) leaves one plan line per card, not two", () => {
    const c = page();
    const stop1 = start({ signedIn: false });
    stop1();   // Home's effect cleans up when `signedIn` changes, then starts again
    const stop2 = start({ signedIn: true });
    expect(planLines(c).map((l) => l.length)).toEqual([1, 1, 1]);   // before the fix: 2 on each ("Gold / Gold")
    stop2();
  });
  it("its cleanup puts each card back as the markup drew it", () => {
    const c = page();
    const before = c.querySelector("#begin")!.innerHTML;
    const stop = start();
    expect(c.querySelectorAll("#begin [data-goplan] .lp-go-x")).toHaveLength(3);
    stop();
    expect(c.querySelector("#begin")!.innerHTML).toBe(before);
  });
  it("the second line says what the plan opens, from the plan table's counts", () => {
    const c = page();
    const stop = start();
    const want = [3, 4, 1].map((k) => `${PLANS.P[k][0]}${PLANS.cnt[k]} of ${PLANS.n} tools`);
    expect(planLines(c).map((l) => l[0])).toEqual(want);
    expect(c.querySelector('[data-goplan="3"] .lp-go-p .lp-go-n')!.textContent).toBe(`${PLANS.cnt[3]} of ${PLANS.n} tools`);
    stop();
  });
});

describe("task #631 H11: Notify me", () => {
  it("a visitor's Notify me still creates a free account first", () => {
    const c = page();
    const stop = start({ signedIn: false, notify: vi.fn() });
    const a = notes(c);
    expect(a.length).toBe(5);
    for (const x of a) { expect(x.getAttribute("href")).toBe("/login?mode=signup"); expect(x.dataset.notify).toBeUndefined(); }
    stop();
  });
  it("signed in, each plan's link opens the account's Plan tab with that plan picked (the page without its script)", () => {
    const c = page();
    const stop = start({ signedIn: true, notify: vi.fn() });
    expect(notes(c).map((a) => a.getAttribute("href"))).toEqual(["gold", "platinum", "mfetf", "equity", "combined"].map((k) => `/account/plan?want=${k}`));
    expect(notes(c).some((a) => a.getAttribute("href") === "/login?mode=signup")).toBe(false);   // before the fix: every one went to sign-up
    stop();
  });
  it("signed in, Notify me registers in place and says so: \"We'll email you when Gold opens\"", async () => {
    const c = page();
    const notify = vi.fn(async () => "requested" as const), navigate = vi.fn();
    const stop = start({ signedIn: true, notify, navigate });
    const gold = c.querySelector<HTMLAnchorElement>('#lp-cq a[data-notify="3"]')!;
    const ev = new MouseEvent("click", { bubbles: true, cancelable: true });
    act(() => { gold.dispatchEvent(ev); });
    expect(ev.defaultPrevented).toBe(true);   // the page stays where it is
    expect(c.querySelector('#lp-cq a[data-notify="3"]')!.textContent).toBe("Sending…");
    await flush();
    expect(notify).toHaveBeenCalledWith("gold");
    const after = c.querySelector<HTMLAnchorElement>('#lp-cq a[data-notify="3"]')!;
    expect(after.textContent).toBe("We’ll email you when Gold opens");
    expect(after.classList.contains("lq-sent")).toBe(true);
    expect(after.getAttribute("aria-disabled")).toBe("true");
    expect(document.activeElement).toBe(after);   // the redrawn button keeps the focus, so its new words are read out
    expect(navigate).not.toHaveBeenCalled();
    act(() => { fireEvent.click(after); });
    await flush();
    expect(notify).toHaveBeenCalledTimes(1);   // asked once
    stop();
  });
  it("a plan the member already has reads 'Already in your plan'; a failed request opens the Plan tab instead", async () => {
    const c = page();
    const notify = vi.fn(async (p: string) => (p === "mfetf" ? "included" as const : "failed" as const)), navigate = vi.fn();
    const stop = start({ signedIn: true, notify, navigate });
    act(() => { fireEvent.click(c.querySelector('#lp-cq a[data-notify="1"]')!); });
    await flush();
    expect(c.querySelector('#lp-cq a[data-notify="1"]')!.textContent).toBe("Already in your plan");
    act(() => { fireEvent.click(c.querySelector('#lp-cq a[data-notify="4"]')!); });
    await flush();
    expect(navigate).toHaveBeenCalledWith("/account/plan?want=platinum");
    expect(c.querySelector('#lp-cq a[data-notify="4"]')!.textContent).toBe("Notify me");
    stop();
  });
  it("the phone's 'Tell me when … opens' registers the same way", async () => {
    const c = page(390);
    const notify = vi.fn(async () => "requested" as const);
    const stop = start({ signedIn: true, notify });
    act(() => { fireEvent.click(c.querySelector('.lp-pp-b[data-cqp="3"]')!); });
    const tell = c.querySelector<HTMLAnchorElement>('#lp-cq .lq-pv a[data-notify="3"]')!;
    expect(tell.textContent).toBe("Tell me when Gold opens");
    expect(tell.getAttribute("href")).toBe("/account/plan?want=gold");
    act(() => { fireEvent.click(tell); });
    await flush();
    expect(c.querySelector('#lp-cq .lq-pv a[data-notify="3"]')!.textContent).toBe("We’ll email you when Gold opens");
    stop();
  });
  it("lib/account notifyPlan: the account's plan request, noted as from the table; 409 is 'included', anything else 'failed'", async () => {
    const calls: [string, RequestInit][] = [];
    const answer = (status: number, body: object) => vi.spyOn(globalThis, "fetch").mockImplementation(async (u, init) => {
      calls.push([String(u), init as RequestInit]); return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }); });
    answer(201, { status: "requested" });
    expect(await notifyPlan("gold")).toBe("requested");
    expect(calls[0][0]).toContain("/api/me/plan-request");
    expect(JSON.parse(String(calls[0][1].body))).toEqual({ plan: "gold", note: "Notify me, from the plan table" });
    vi.restoreAllMocks(); answer(409, { status: "already_included" });
    expect(await notifyPlan("mfetf")).toBe("included");
    vi.restoreAllMocks(); answer(429, { status: "rate_limited" });
    expect(await notifyPlan("platinum")).toBe("failed");
  });
  it("the page's cleanup stops a late answer from drawing", async () => {
    const c = page();
    let done: (v: "requested") => void = () => {};
    const stop = start({ signedIn: true, notify: () => new Promise((r) => { done = r; }) });
    act(() => { fireEvent.click(c.querySelector('#lp-cq a[data-notify="3"]')!); });
    stop();
    await act(async () => { done("requested"); await Promise.resolve(); await Promise.resolve(); });
    expect(c.textContent).not.toContain("We’ll email you");
  });
});

describe("task #631 H8: the plan table's buttons keep their side padding", () => {
  it("12px each side, and a long label wraps inside the pill", () => {
    const css = readFileSync(join(__dirname, "landing-overrides.css"), "utf8");
    expect(css).toContain("#lp-cq .lq-cta .btn{height:auto!important;padding:6px 12px!important;white-space:normal;");
  });
});

describe("task #631 PL2: the /plans summary agrees with the table", () => {
  it("is written from the plan data: each plan's tool count of the total", () => {
    const t = plansLede();
    expect(t).toBe(`Free to start, with ${PLANS.cnt[0]} of ${PLANS.n} tools. Mutual Fund + ETF (${PLANS.cnt[1]} tools) and Equity Portfolio (${PLANS.cnt[2]}) are each built for one kind of investor, and the Combined plan brings the two together. Gold has ${PLANS.cnt[3]} of the ${PLANS.n} tools; Platinum has all ${PLANS.cnt[4]}.`);
    expect(t).not.toMatch(/open everything|one area each/);   // the audit's two wrong claims
  });
  it("says 'all' only for a plan that has every tool", () => {
    const t = plansLede();
    expect(t.includes(`Platinum has all ${PLANS.n}`)).toBe(PLANS.cnt[4] === PLANS.n);
    expect(t).not.toMatch(/Gold has all/);
  });
  it("the page shows it under the title", () => {
    expect(readFileSync(join(__dirname, "../pages/Plans.tsx"), "utf8")).toContain('<p className="pl410-lede">{plansLede()}</p>');
  });
});
