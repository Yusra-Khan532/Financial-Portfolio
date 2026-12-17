// @vitest-environment jsdom
// Task #656 ("Tour position", SIP Pulse): before, the step card was placed from a measure taken while the page was still scrolling, so after
// scrolling step 1 ("Start here") was drawn off screen or floated over the charts, and step 8 ("Sources") sat at the bottom edge. Now each step
// scrolls its target into view, waits for the scroll to end, ties the card to the target, dims the rest of the page around a ring, and the
// tour closes once the target leaves the screen. jsdom has no layout, so the targets' boxes are set here.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mountSipPulse, type SipPulseData } from "./engine.js";
import fixture from "./fixture550.json";

const data = fixture as unknown as SipPulseData;
let host: HTMLDivElement | null = null;
let page: { destroy: () => void; startTour: () => void } | null = null;
const boxes = new Map<string, { top: number; height: number }>();
let scrolled: number[] = [];
const frames = () => new Promise((r) => setTimeout(r, 120));

beforeEach(() => {
  scrolled = [];
  Object.defineProperty(window, "innerWidth", { value: 1440, configurable: true });
  Object.defineProperty(window, "innerHeight", { value: 900, configurable: true });
  vi.spyOn(window, "scrollTo").mockImplementation(((o: ScrollToOptions) => { scrolled.push(o.top ?? 0); }) as typeof window.scrollTo);
  vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => setTimeout(() => cb(0), 4) as unknown as number);
  // the card is 340 x 134 px, as drawn at 1440 px
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockImplementation(function (this: HTMLElement) { return this.classList.contains("spl-pop") ? 134 : 0; });
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockImplementation(function (this: HTMLElement) { return this.classList.contains("spl-pop") ? 340 : 0; });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const b = boxes.get(this.id) ?? { top: 0, height: 0 };
    return { top: b.top, bottom: b.top + b.height, left: 200, right: 800, width: 600, height: b.height, x: 200, y: b.top, toJSON: () => ({}) } as DOMRect;
  });
});
afterEach(() => { page?.destroy(); host?.remove(); page = null; host = null; boxes.clear(); vi.restoreAllMocks(); });
const mount = () => { host = document.createElement("div"); document.body.appendChild(host); page = mountSipPulse(host, data, { tour: false }); return host; };

describe("task #656: the tour card is tied to its target", () => {
  it("scrolls step 1 into view first, then shows the card below it with the page dimmed around a ring", async () => {
    const h = mount();
    boxes.set("spl-tldr", { top: -1400, height: 150 }); // the reader has scrolled far down the page
    page!.startTour();
    const pop = h.querySelector(".spl-pop") as HTMLElement, spot = h.querySelector(".spl-tspot") as HTMLElement;
    expect(scrolled.length).toBe(1); // the page is scrolled to the target before the card is placed
    expect(pop.style.visibility).toBe("hidden");
    boxes.set("spl-tldr", { top: 300, height: 150 }); // where it lands once the scroll ends
    await frames();
    expect(pop.hidden).toBe(false);
    expect(pop.style.visibility).toBe("");
    expect(pop.dataset.side).toBe("below");
    expect(parseFloat(pop.style.top)).toBe(462);
    expect(spot.hidden).toBe(false);
    expect(parseFloat(spot.style.top)).toBe(294);
    expect(h.querySelector("#spl-tldr")!.classList.contains("spl-tour-hl")).toBe(true);
  });

  it("flips the card above a target near the bottom of the page (step 8, Sources)", async () => {
    const h = mount();
    boxes.set("spl-disc", { top: 760, height: 48 });
    page!.startTour();
    const pop = h.querySelector(".spl-pop") as HTMLElement;
    const n = pop.querySelectorAll(".spl-tdots i").length;
    for (let i = 1; i < n; i++) (pop.querySelector("[data-tour=next]") as HTMLElement).click();
    await frames();
    expect(pop.querySelector(".spl-tstep")!.textContent).toBe(`${n} of ${n}`);
    expect(pop.dataset.side).toBe("above");
    expect(parseFloat(pop.style.top)).toBeLessThan(760);
  });

  it("closes when the reader scrolls the target away, and Take the tour starts it again", async () => {
    const h = mount();
    boxes.set("spl-tldr", { top: 300, height: 150 });
    page!.startTour();
    await frames();
    const pop = h.querySelector(".spl-pop") as HTMLElement, spot = h.querySelector(".spl-tspot") as HTMLElement;
    expect(pop.hidden).toBe(false);
    expect(scrolled.length).toBe(0); // it already fitted: no scroll
    boxes.set("spl-tldr", { top: 200, height: 150 }); // a small scroll: the card follows
    window.dispatchEvent(new Event("scroll"));
    await frames();
    expect(pop.hidden).toBe(false);
    expect(parseFloat(pop.style.top)).toBe(362);
    boxes.set("spl-tldr", { top: -900, height: 150 }); // scrolled away
    window.dispatchEvent(new Event("scroll"));
    await frames();
    expect(pop.hidden).toBe(true);
    expect(spot.hidden).toBe(true);
    expect(h.querySelector(".spl-tour-hl")).toBeNull();
    boxes.set("spl-tldr", { top: 300, height: 150 });
    (h.querySelector("[data-act=tour]") as HTMLElement).click();
    await frames();
    expect(pop.hidden).toBe(false);
    expect(pop.querySelector(".spl-tstep")!.textContent).toMatch(/^1 of /);
  });

  it("the launcher sits at the right end of the section strip", () => {
    const bar = mount().querySelector("#spl-bar0")!;
    // task #660 part S (33-ph2): the launcher carries the long and the short ("Tour", for a phone) words; its name stays "Take the tour"
    const tb = bar.lastElementChild!.querySelector("[data-act=tour]")!;
    expect(tb.getAttribute("aria-label")).toBe("Take the tour");
    expect(tb.querySelector(".spl-tl")!.textContent).toBe("Take the tour");
    expect(bar.firstElementChild!.matches("nav.spl-snav")).toBe(true);
  });
});
