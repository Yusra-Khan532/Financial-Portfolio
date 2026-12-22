// @vitest-environment jsdom
// Task #436 reopened (team's landing pack of 29 Nov 2026, 01_landing-page-changes.md): the 16 changes on top of the 28 Nov pack.
// One test per change that code can hold; the look of each is checked in the browser (4 views) as well.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { GoLiveMarkup } from "./GoLiveMarkup";
import { initGoLive } from "./golive";

const src = (p: string) => readFileSync(join(__dirname, p), "utf8");
const TOUR = { src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" };
const noop = { navigate: () => {}, searchIndex: async () => ({ rows: [] }), quote: async () => null };
const setWidth = (w: number) => Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: w });
const mm = (q: string) => {
  if (/hover:\s*hover/.test(q)) return true;
  const m = /min-width:\s*(\d+)px/.exec(q), x = /max-width:\s*(\d+)px/.exec(q);
  return (!m || window.innerWidth >= +m[1]) && (!x || window.innerWidth <= +x[1]);
};
let paused = true;
beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: mm(q), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as unknown as typeof window.matchMedia;
  (globalThis as unknown as { IntersectionObserver: unknown }).IntersectionObserver = class { observe() {} disconnect() {} unobserve() {} };
  Object.defineProperty(HTMLMediaElement.prototype, "paused", { configurable: true, get() { return paused; } });
  HTMLMediaElement.prototype.play = function (this: HTMLMediaElement) { paused = false; this.dispatchEvent(new Event("play")); return Promise.resolve(); };
  HTMLMediaElement.prototype.pause = function (this: HTMLMediaElement) { paused = true; this.dispatchEvent(new Event("pause")); };
  HTMLMediaElement.prototype.load = function () {};
  window.scrollTo = (() => {}) as typeof window.scrollTo;
});
afterEach(() => { cleanup(); setWidth(1024); paused = true; });

function landing(width = 1440) {
  setWidth(width);
  const { container } = render(<main><GoLiveMarkup tour={TOUR} /></main>);
  let stop = () => {};
  act(() => { stop = initGoLive(noop); });
  return { container, stop: () => stop() };
}

describe("29 Nov pack: the top of the page", () => {
  it("1. every sign-up button says Start free: header, hero, bottom call to action, the Free plan card, the short-video dialog", () => {
    const { container, stop } = landing();
    expect(container.textContent).not.toMatch(/Create (free )?account/);
    expect(container.querySelector(".hh-top .cta-row .hh-go")!.textContent!.trim()).toBe("Start free");
    expect(container.querySelector(".lp-cta .cta-row .hh-go")!.textContent!.trim()).toBe("Start free");
    act(() => { (container.querySelector("[data-cq=groups]") as HTMLElement).click(); });
    expect([...container.querySelectorAll("#lp-cq a, #lp-cq button")].some((b) => b.textContent!.trim() === "Start free")).toBe(true);
    // task #553: the one header's Start free (computer and phone bars, the phone menu) opens the sign-up form
    expect(src("../components/header/SiteHeader.tsx").match(/to=\{DEMO \? "\/login" : "\/login\?mode=signup"\} className="flh-btn flh-free"[^>]*>Start free<\/Link>/g)).toHaveLength(2);
    // task #660 (GS-3): links inside the phone menu take the menu's history entry (replace), so Back after them goes to the page before
    expect(src("../components/header/PhoneMenu.tsx")).toContain('<Link to="/login?mode=signup" replace className="flh-pm-free" onClick={close}>Start free</Link>');
    expect(src("golive.js")).toContain("a.textContent=START.label+' →';");   // task #542 item 15: a member reads "Go to dashboard" (golive542.test)
    expect(src("golive.js")).toContain("{to:'/login?mode=signup',label:'Start free'}");
    stop();
  });
  it("2-3. the strip reads Quantify the market × Analyse every company × Track what matters; the headline has no full stops", () => {
    const { container, stop } = landing();
    expect(container.querySelector(".hh-strip")!.textContent).toBe("Quantify the market×Analyse every company×Track what matters");
    const h1 = container.querySelector("h1")!;
    expect(h1.textContent).toBe("Research deeperInvest with clarity");
    expect(h1.querySelector("br")).toBeTruthy();
    expect(h1.querySelector("em")!.textContent).toBe("Invest with clarity");
    stop();
  });
  it("4. the hero: search first, then one Start free button and the sample report as a text link; no Explore the platform", () => {
    const { container, stop } = landing();
    const row = container.querySelector(".hh-top .cta-row")!;
    expect([...row.children].map((c) => c.className)).toEqual(["btn lg hh-go", "lp-sample"]);
    expect(row.querySelector(".hh-go")!.getAttribute("href")).toBe("/login?mode=signup");
    const link = row.querySelector(".lp-sample")!;
    expect(link.getAttribute("href")).toBe("/stocks/RELIANCE");
    expect(link.textContent).toBe("See a sample company report →");
    expect(container.querySelector(".hh-top")!.textContent).not.toContain("Explore the platform");
    expect(container.querySelector("#lp-co")!.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    stop();
  });
  it("16. the tab title loses its full stops", () => {
    const home = src("../pages/Home.tsx");
    expect(home).toContain('useDocTitle("Research deeper, invest with clarity",');
    expect(home).not.toContain("Research deeper. Invest with clarity.");
  });
});

describe("29 Nov pack: the hero video", () => {
  it("5. no browser controls; a bar under the picture with the label, pause/play and full screen; the labels follow the state", () => {
    const { container, stop } = landing();
    const fig = container.querySelector("#lp-vid")!, v = fig.querySelector("video")!;
    expect(v.hasAttribute("controls")).toBe(false);
    const bar = fig.querySelector(".lp-vid-f + .lp-vc")!;
    expect(bar.querySelector(".lp-vc-k")!.textContent).toBe("Product tour · 40 sec");
    const pb = bar.querySelector(".lp-vc-p") as HTMLButtonElement, fb = bar.querySelector(".lp-vc-f")!;
    expect(fb.getAttribute("aria-label")).toBe("Watch the tour full screen");
    act(() => { v.pause(); });
    expect(pb.getAttribute("aria-label")).toBe("Play the tour");
    expect(fig.classList.contains("is-paused")).toBe(true);
    act(() => { fireEvent.click(pb); });
    expect(pb.getAttribute("aria-label")).toBe("Pause the tour");
    expect(fig.classList.contains("is-paused")).toBe(false);
    act(() => { fireEvent.click(v); });                                            // clicking the picture pauses it too
    expect(fig.classList.contains("is-paused")).toBe(true);
    stop();
  });
  it("6. phones: the tour sits under the button row, so the search and Start free show first", () => {
    const { container, stop } = landing(390);
    const fig = container.querySelector("#lp-vid")!;
    expect(fig.previousElementSibling).toBe(container.querySelector(".hh-top .cta-row"));
    stop();
  });
});

describe("29 Nov pack: the scores", () => {
  it("7. a pillar box pins its highlight on click, Enter or Space; another box moves the pin; the pinned box again unpins it", () => {
    const { container, stop } = landing();
    const [a, b] = [...container.querySelectorAll("#mf-score .hpz-feats .hpz-feat")] as HTMLElement[];
    expect(a.getAttribute("aria-current")).toBe("false");
    act(() => { fireEvent.click(a); });
    expect(a.getAttribute("aria-current")).toBe("true");
    act(() => { fireEvent.mouseLeave(a); });
    expect(a.classList.contains("lit")).toBe(true);                                 // stays lit after the mouse leaves
    act(() => { fireEvent.keyDown(b, { key: "Enter" }); });
    expect(a.getAttribute("aria-current")).toBe("false");
    expect(a.classList.contains("lit")).toBe(false);
    expect(b.getAttribute("aria-current")).toBe("true");
    act(() => { fireEvent.keyDown(b, { key: " " }); });
    expect(b.getAttribute("aria-current")).toBe("false");
    stop();
  });
  it("8. What it tells you: grey dots in place of green ticks (CSS)", () => {
    const css = src("golive.css");
    expect(css).toContain("#scores .lp-tl li>svg{display:none!important}");
    expect(css).toMatch(/#scores \.lp-tl li::before\{content:"";[^}]*border-radius:50%;background:color-mix\(in srgb,var\(--muted\)/);
  });
  it("9. phones: the technical views and the comparison facts fold behind a button that reads Show less when open", () => {
    const { container, stop } = landing(390);
    for (const [box, part, label] of [["#prism .nx", ".nx-tech", "Show the two technical views"], ["#mf-score .nx", ".nx-facts", "Show how it compares with its group"]]) {
      const nx = container.querySelector(box)!, b = nx.querySelector(".nx-more") as HTMLButtonElement;
      expect(b.textContent).toBe(label);
      expect(b.getAttribute("aria-controls")).toBe(nx.querySelector(part)!.id);
      expect(nx.classList.contains("nx-folded")).toBe(true);
      act(() => { b.click(); });
      expect(b.getAttribute("aria-expanded")).toBe("true");
      expect(b.textContent).toBe("Show less");
      expect(nx.classList.contains("nx-folded")).toBe(false);
    }
    stop();
    expect(container.querySelectorAll(".nx-more")).toHaveLength(0);                 // removed with the page
  });
});

describe("29 Nov pack: the platform explorer, the dialog, Where to begin, the plans", () => {
  it("11. the area's line sits at the top of the tools column, not under the area's name", () => {
    const { container, stop } = landing();
    expect(container.querySelectorAll("#lp-ex .lp-ex-a small")).toHaveLength(0);
    expect(container.querySelector("#lp-ex .lp-ex-t > .lp-ex-k + .lp-ex-line")!.textContent!.length).toBeGreaterThan(10);
    stop();
  });
  it("10, 12, 15. hover and selected bar, outlined play icons, roomier tiles, area names in the table's sans (CSS)", () => {
    const css = src("golive.css");
    expect(css).toContain(".lp-ex-a button[aria-selected=true]{box-shadow:inset 3px 0 0 var(--gain)}");
    expect(css).toContain(".lp-ex-t .lp-i.has{background:transparent!important;");
    expect(css).toContain("#compare .lq-gh .lq-gl b{font:600 var(--fs-16)/1.3 var(--sans)!important;");
    expect(css).toMatch(/@media \(prefers-reduced-motion:reduce\)\{\.lp-ex-a button\{transition:none\}/);
  });
  it("13. the short-video dialog never starts blank", () => {
    const { stop } = landing();
    const dlg = document.querySelector(".lp-rec")!;
    expect(dlg.querySelector("h3")!.textContent).toBe("Short video");
    const a = dlg.querySelector("footer a")!;
    expect(a.textContent).toBe("Start free →");
    expect(a.getAttribute("href")).toBe("/login?mode=signup");
    stop();
  });
  it("14. Where to begin: every card names its plan; no Price coming soon line", () => {
    const { container, stop } = landing();
    const cards = [...container.querySelectorAll("#begin [data-goplan] .lp-go-p")];
    expect(cards).toHaveLength(4);
    for (const c of cards) { expect(c.textContent).not.toContain("Price coming soon"); expect(c.querySelector("span")!.textContent!.length).toBeGreaterThan(2); }
    expect(src("golive.css")).toContain("#begin .lp-go-q{display:none!important}");
    stop();
  });
});
