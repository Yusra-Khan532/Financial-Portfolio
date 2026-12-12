// @vitest-environment jsdom
// Task #656 (FinLit MF, ETF and SIP Pulse change list, 12 Dec 2026), "Tour position", the team's words:
// C1 "Before showing each step, scroll its target into view and anchor the card to that element (below it, flipping above when there is no room)."
// C2 "Dim the rest of the page."   C3 "Close the tour if the user scrolls away; leave 'Take the tour' to restart it."
// C4 "Keep the launcher in the same spot on every page: the right end of the section strip, as SIP Pulse has it."
// The ETF page had no tour; it now has one on SIP Pulse's placement code (lib/pageTour). jsdom has no layout, so the targets' boxes are set here.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../lib/api";
import { demoGet } from "./demo";
import type { EtfDetail } from "../lib/etf";
import { PageTour, type TourStepDef } from "../components/PageTour";
import { ETF_TOUR } from "./tour";

vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("./Holdings", () => ({ EtfHoldings: ({ title }: { title?: string }) => <section className="card"><h3>{title}</h3></section> }));
vi.mock("../components/world/GlobalLinksSlot", () => ({ GlobalLinksSlot: () => null }));
const det: { d: EtfDetail | null } = { d: null };
vi.mock("../lib/etf", async (orig) => ({ ...(await orig<typeof import("../lib/etf")>()),
  useEtf: () => ({ data: det.d, isLoading: false, isError: false, error: null, refetch: () => undefined }),
  useEtfTracking: () => ({ data: { symbol: "NIFTYBEES", index: null, why: "The index this ETF follows could not be told.", disclaimer: "" }, isLoading: false, isError: false }) }));
import { EtfDetailPage } from "./Detail";
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

const boxes = new Map<string, { top: number; height: number }>();
let scrolled: number[] = [];
const frames = () => act(() => new Promise((r) => setTimeout(r, 120)));
beforeEach(() => {
  scrolled = []; localStorage.clear();
  Object.defineProperty(window, "innerWidth", { value: 1440, configurable: true });
  Object.defineProperty(window, "innerHeight", { value: 900, configurable: true });
  vi.spyOn(window, "scrollTo").mockImplementation(((o: ScrollToOptions) => { scrolled.push(o.top ?? 0); }) as typeof window.scrollTo);
  vi.spyOn(window, "requestAnimationFrame").mockImplementation((cb) => setTimeout(() => cb(0), 4) as unknown as number);
  // the card is 340 x 150 px, as drawn at 1440 px
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockImplementation(function (this: HTMLElement) { return this.classList.contains("ptour-card") ? 150 : 0; });
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockImplementation(function (this: HTMLElement) { return this.classList.contains("ptour-card") ? 340 : 0; });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const b = boxes.get(this.id) ?? { top: 0, height: 0 };
    return { top: b.top, bottom: b.top + b.height, left: 200, right: 800, width: 600, height: b.height, x: 200, y: b.top, toJSON: () => ({}) } as DOMRect;
  });
});
afterEach(() => { cleanup(); boxes.clear(); vi.restoreAllMocks(); document.querySelectorAll(".ptour-spot").forEach((x) => x.remove()); });

const STEPS: TourStepDef[] = [
  { sel: "#t-a", title: "First", text: "The first part." },
  { sel: "#t-b", title: "Second", text: "The second part." },
  { sel: "#t-missing", title: "Not on this page", text: "Left out." },
];
function Page() {
  return <div><div id="t-a">A</div><div id="t-b">B</div><PageTour steps={STEPS} inset={() => 120} name="Test page" /></div>;
}
const card = () => document.querySelector(".ptour-card") as HTMLElement | null;
const spot = () => document.querySelector(".ptour-spot") as HTMLElement;

describe("task #656: the page tour (shared, React pages)", () => {
  it("does not start by itself; Take the tour scrolls the first target into view, then ties the card below it with the page dimmed", async () => {
    render(<Page />);
    expect(card()).toBeNull();
    boxes.set("t-a", { top: -1400, height: 160 });          // the reader has scrolled far down
    fireEvent.click(screen.getByRole("button", { name: /Take the tour/ }));
    expect(scrolled.length).toBe(1);                          // scrolled before the card is placed
    expect(card()!.style.visibility).toBe("hidden");
    boxes.set("t-a", { top: 300, height: 160 });              // where it lands once the scroll stops
    await frames();
    expect(card()!.style.visibility).toBe("");
    expect(card()!.dataset.side).toBe("below");
    expect(parseFloat(card()!.style.top)).toBe(472);          // 300 + 160 + 12
    expect(spot().hidden).toBe(false);
    expect(parseFloat(spot().style.top)).toBe(294);
    expect(card()!.getAttribute("aria-label")).toBe("Test page tour, step 1 of 2: First");   // the missing target's step is left out
  });

  it("flips the card above a target near the bottom of the screen, and does not scroll when both already fit", async () => {
    render(<Page />);
    boxes.set("t-a", { top: 300, height: 100 });
    boxes.set("t-b", { top: 760, height: 60 });
    fireEvent.click(screen.getByRole("button", { name: /Take the tour/ }));
    await frames();
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await frames();
    expect(scrolled.length).toBe(0);
    expect(card()!.dataset.side).toBe("above");
    expect(parseFloat(card()!.style.top)).toBe(760 - 12 - 150);
    expect(screen.getByRole("button", { name: "Done" })).toBeTruthy();
  });

  it("closes when the reader scrolls the target away, and Take the tour starts it again from step 1", async () => {
    render(<Page />);
    boxes.set("t-a", { top: 300, height: 100 });
    fireEvent.click(screen.getByRole("button", { name: /Take the tour/ }));
    await frames();
    expect(card()).not.toBeNull();
    boxes.set("t-a", { top: -400, height: 100 });             // scrolled up past the sticky top
    fireEvent.scroll(window);
    await frames();
    expect(card()).toBeNull();
    expect(spot().hidden).toBe(true);
    boxes.set("t-a", { top: 300, height: 100 });
    fireEvent.click(screen.getByRole("button", { name: /Take the tour/ }));
    await frames();
    expect(card()!.getAttribute("aria-label")).toContain("step 1 of 2");
  });

  it("Escape, Skip tour and Done close it", async () => {
    render(<Page />);
    boxes.set("t-a", { top: 300, height: 100 }); boxes.set("t-b", { top: 500, height: 100 });
    const go = async () => { fireEvent.click(screen.getByRole("button", { name: /Take the tour/ })); await frames(); };
    await go(); fireEvent.keyDown(document, { key: "Escape" }); expect(card()).toBeNull();
    await go(); fireEvent.click(screen.getByRole("button", { name: "Skip tour" })); expect(card()).toBeNull();
    await go(); fireEvent.click(screen.getByRole("button", { name: "Next" })); await frames();
    fireEvent.click(screen.getByRole("button", { name: "Done" })); expect(card()).toBeNull();
  });
});

describe("task #656: the ETF page's tour", () => {
  async function open() {
    det.d = await demoGet<EtfDetail>("/api/etf/NIFTYBEES?range=1Y");
    vi.spyOn(api, "apiGet").mockImplementation((async () => { throw new api.ApiError(404, { detail: "Not Found" }); }) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/etfs/NIFTYBEES"]}><Routes><Route path="/etfs/:symbol" element={<EtfDetailPage />} /></Routes></MemoryRouter></QueryClientProvider>);
    await waitFor(() => expect(document.getElementById("etf-p-facts")).toBeTruthy());
  }

  it("has its launcher at the right end of the section strip, after the links", async () => {
    await open();
    const strip = document.getElementById("etf-strip")!;
    const btn = screen.getByRole("button", { name: /Take the tour/ });
    expect(strip.contains(btn)).toBe(true);
    expect(strip.lastElementChild!.contains(btn)).toBe(true);
    expect(strip.querySelector("nav.etf-strip")!.compareDocumentPosition(btn) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("every step points at something on the page, and its words describe (no advice)", async () => {
    await open();
    for (const s of ETF_TOUR) expect(document.querySelector(s.sel), s.sel).not.toBeNull();
    const words = ETF_TOUR.map((s) => s.title + " " + s.text).join(" ");
    expect(words).not.toMatch(/\b(buy|sell|hold|switch|target|best|should)\b/i);
  });

  it("walks the ETF page from the price to the facts", async () => {
    await open();
    boxes.set("etf-strip", { top: 64, height: 50 });
    fireEvent.click(screen.getByRole("button", { name: /Take the tour/ }));
    await frames();
    expect(card()!.getAttribute("aria-label")).toBe(`ETF page tour, step 1 of ${ETF_TOUR.length}: Price today`);
    for (let k = 1; k < ETF_TOUR.length; k++) { fireEvent.click(screen.getByRole("button", { name: "Next" })); await frames(); }
    expect(card()!.getAttribute("aria-label")).toContain("Key facts and data");
  });
});
