// @vitest-environment jsdom
// Phase 2 pack 01 (task #632): Market breadth inside Sector Pulse, step 1, on the 6 Nov 2026 board. The switch off leaves the page as it was; on, one link and one closed
// band are added, the header, the "N counted" line and the block show one scanned count, and "N of every 100 stocks rising" is the block's Rising for the same close.
import { act, cleanup, configure, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import history from "../../public/demo/sector-history.json";
import { ApiError } from "../lib/api";
import type { Board } from "../lib/sectors";
import type { Breadth, BreadthDay, BreadthSize } from "../lib/p2breadth";

const st = vi.hoisted(() => ({ board: null as unknown, user: null as unknown, breadth: null as unknown, asked: [] as string[] }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(st.board) }));
vi.mock("../lib/sectorHistory", async (orig) => ({ ...(await orig<typeof import("../lib/sectorHistory")>()), useSectorHistory: () => ({ data: history }) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryMap: () => ({ data: undefined }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: undefined }),
  apiGet: vi.fn((url: string) => { st.asked.push(url); if (url === "/api/sectors/breadth") return st.breadth instanceof Error ? Promise.reject(st.breadth) : Promise.resolve(st.breadth); return new Promise(() => {}); }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/taxonomy", async (orig) => ({ ...(await orig<typeof import("../lib/taxonomy")>()), useTaxonomyIndex: () => ({ data: { industries: Array.from({ length: 59 }, (_, i) => ({ industry: `Industry ${i}`, sector: `Sector ${i % 22}` })) } }) }));
import { SectorPulsePage } from "./SectorPulse";

configure({ asyncUtilTimeout: 10_000 });   // a whole page; a loaded machine can take more than the default second to draw it
vi.setConfig({ testTimeout: 60_000 });

const B = board as unknown as Board;
// jsdom has no PointerEvent (React reads the pointer's position from the native event)
class PE extends MouseEvent { pointerType: string; constructor(t: string, i: PointerEventInit = {}) { super(t, i); this.pointerType = i.pointerType ?? "mouse"; } }
(window as unknown as { PointerEvent: typeof PE }).PointerEvent = PE;
/** A year of weekday sessions ending on the board's close (6 Nov 2026), worked out so each figure is easy to check. */
function year(end = "2026-11-06"): BreadthDay[] {
  const out: BreadthDay[] = [];
  const t = new Date(end + "T00:00:00Z");
  while (out.length < 250) { const w = t.getUTCDay(); if (w !== 0 && w !== 6) out.unshift({ d: t.toISOString().slice(0, 10), n: 1200, a20: 600, a50: 540, a200: 480, n200: 1180, rose: 620, fell: 540, hi52: 9, lo52: 4 }); t.setUTCDate(t.getUTCDate() - 1); }
  const last = out[out.length - 1];
  Object.assign(last, { n: 1199, a20: 563, a50: 529, a200: 501, n200: 1173, rose: 603, fell: 560, hi52: 58, lo52: 11 });
  return out;
}
const size = (band: BreadthSize["band"], n: number): BreadthSize => ({ band, n, a20: Math.round(n * 0.5), a50: Math.round(n * 0.45), a200: Math.round(n * 0.4), n200: n, rose: Math.round(n / 2), fell: Math.round(n / 3), hi52: 3, lo52: 1, a50_month_ago_pct: 40, a50_3m_pct: Array.from({ length: 60 }, (_, i) => 40 + (i % 10)) });
const BR = (o: Partial<Breadth> = {}): Breadth => ({ as_of: "2026-11-06", counted: 1202, board_date: "2026-11-06", traded: 1199, days: year(), month_ago: "2026-10-06", unsized: 0,
  sizes: [size("large", 140), size("mid", 160), size("small", 230), size("micro", 669)], shown_to: "everyone", ...o });

beforeEach(() => { sessionStorage.clear(); for (const v of ["industries", "sectors"]) sessionStorage.setItem(`finlit:steps:sp:${v}`, JSON.stringify({ mode: "all" })); localStorage.clear(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); st.board = B; st.user = { id: "u" }; st.breadth = BR(); st.asked = []; });
afterEach(cleanup);
/** React's generated ids differ from one render to the next; the first-visit fold is per browser (both reset). */
const ids = (h: string) => h.replace(/_r_[0-9a-z]+_/g, "_r_");
const at = () => { localStorage.clear(); return render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors?show=industries"]}><SectorPulsePage /></MemoryRouter></QueryClientProvider>); };
const meter = () => document.querySelector(".spx-br-b span")!.textContent;
const band = () => document.getElementById("p2L-br")!;
/** What the page shows today, with the breadth request answering "hidden" (switch off). */
async function offPage() {
  st.breadth = { available: false, status: "hidden" };
  const r = at();
  await waitFor(() => expect(st.asked).toContain("/api/sectors/breadth"));
  await act(async () => { await new Promise((res) => setTimeout(res, 0)); });
  const html = ids(r.container.innerHTML);
  cleanup();
  return html;
}

describe("switch off (hidden), not on the plan (403), not counted yet, a failed request", () => {
  it("the page is today's page: no link, no band, the meter and header as before", async () => {
    const html = await offPage();
    expect(html).not.toContain("p2-");
    expect(html).not.toContain("p2L-");
    const doc = new DOMParser().parseFromString(html, "text/html");
    expect(doc.querySelector(".spx-br-b span")!.textContent).toMatch(/^\d+ of every 100 stocks rising · 1,202 counted$/);
    for (const e of [new ApiError(403, { status: "plan_required" }), { available: false, status: "not_loaded" }, new ApiError(500, { status: "error" })]) {
      st.breadth = e; st.asked = [];
      const r = at();
      await waitFor(() => expect(st.asked).toContain("/api/sectors/breadth"));
      await act(async () => { await new Promise((res) => setTimeout(res, 0)); });
      expect(ids(r.container.innerHTML)).toBe(html);
      cleanup();
    }
  });
});

describe("switch on", () => {
  it("adds only the link and the closed band; the rest of step 1 and the page is unchanged", async () => {
    const off = await offPage();
    st.breadth = BR();
    const r = at();
    await screen.findByRole("button", { name: "How this has moved over a year, and by company size ↓" });
    // take out the two new parts and the meter whose figures they now feed (checked in the next test): the rest is identical to the switch-off page
    const strip = (h: string) => { const c = document.createElement("div"); c.innerHTML = h; c.querySelectorAll(".p2-root, figure.spx-br").forEach((e) => e.remove()); return c.innerHTML; };
    expect(strip(ids(r.container.innerHTML))).toBe(strip(off));
    expect(document.querySelectorAll("figure.spx-br")).toHaveLength(1);
    expect(document.querySelectorAll(".p2-root")).toHaveLength(2);
    for (const root of document.querySelectorAll(".p2-root")) {
      expect(root.getAttribute("data-p2")).toBe("breadth");
      for (const el of root.querySelectorAll("[class]")) for (const k of (el.getAttribute("class") ?? "").split(/\s+/).filter(Boolean)) expect(k).toMatch(/^p2(L?-|m-)/);
    }
  });
  it("one scanned count in the header, the N counted line and the block; Rising on the block = N of every 100", async () => {
    st.breadth = BR({ counted: 1208 });
    at();
    await screen.findByRole("button", { name: /Market breadth/ });
    expect(document.body.textContent).toContain("1,208 actively traded stocks");
    expect(meter()).toBe("47 of every 100 stocks rising · 1,208 counted");          // 563 of 1,199 = 46.96% (the 20-day simple average)
    const head = within(band()).getByRole("button", { name: /Market breadth/ });
    expect(head.textContent).toContain("47.0% of counted stocks rising, 3.0 pts fewer than a month ago · 42.7% above their 200-day average");
    fireEvent.click(head);
    expect(within(band()).getByText(/^After the 6 Nov close/).textContent).toBe("After the 6 Nov close · 1,199 counted stocks traded");
  });
  it("a block for an earlier close leaves the meter's figure as today's", async () => {
    const off = await offPage();
    const was = new DOMParser().parseFromString(off, "text/html").querySelector(".spx-br-b span")!.textContent!;
    st.breadth = BR({ as_of: "2026-11-05", days: year("2026-11-05") });
    at();
    await screen.findByRole("button", { name: /Market breadth/ });
    expect(meter()!.split(" · ")[0]).toBe(was.split(" · ")[0]);
  });
  it("closed on load; the link opens it and scrolls to it; the row is the button", async () => {
    const scrolled: Element[] = [];
    Element.prototype.scrollIntoView = function (this: Element) { scrolled.push(this); };
    at();
    const link = await screen.findByRole("button", { name: "How this has moved over a year, and by company size ↓" });
    const head = within(band()).getByRole("button", { name: /Market breadth/ });
    expect(head.getAttribute("aria-expanded")).toBe("false");
    expect(head.getAttribute("aria-controls")).toBe("p2L-brb");
    expect(head.textContent).toContain("Show a year of it");
    expect(document.getElementById("p2L-brb")!.hidden).toBe(true);
    // the link sits in the market column, right under the meter
    expect(document.querySelector(".spx-mkt")!.contains(link)).toBe(true);
    expect(document.querySelector(".spx-br")!.nextElementSibling!.contains(link)).toBe(true);
    // the band sits between the columns and "Two pages, two time spans"
    const sec = document.querySelector(".spx-brief")!, kids = [...sec.children];
    const bi = kids.findIndex((k) => k.contains(band()));
    expect(kids[bi - 1].classList.contains("spx-cols") || kids[bi - 1].classList.contains("spx-invite")).toBe(true);
    expect(kids[bi + 1].textContent).toContain("Two pages, two time spans");
    await act(async () => { fireEvent.click(link); await new Promise((r) => requestAnimationFrame(() => r(null))); });
    expect(head.getAttribute("aria-expanded")).toBe("true");
    expect(head.textContent).toContain("Hide");
    expect(scrolled).toContain(band());
    fireEvent.click(head);
    expect(head.getAttribute("aria-expanded")).toBe("false");
  });
  it("open: five boxes with ⓘ, In simple words, the chart's switches and Period, the size table with ⓘ on every column, the footer", async () => {
    at();
    fireEvent.click(await within(await screen.findByTestId("sector-pulse")).findByRole("button", { name: /Market breadth/ }));
    const body = document.getElementById("p2L-brb")!;
    const kpis = body.querySelectorAll(".p2-kpi");
    expect([...kpis].map((k) => k.querySelector(".p2-kl")!.textContent!.replace(/i$/, ""))).toEqual(["Rising", "Above 50-day average", "Above 200-day average", "Rose · fell", "52-week highs · lows"]);
    kpis.forEach((k) => expect(k.querySelector("button.p2-i")).toBeTruthy());
    expect(kpis[0].querySelector(".p2-kv")!.textContent).toBe("47.0%");
    expect(kpis[0].querySelector(".p2-ks")!.textContent).toBe("−3.0 pts on a month ago");
    expect(kpis[0].querySelector(".p2m-dn")).toBeTruthy();
    expect(kpis[1].querySelector(".p2-ks")!.textContent).toBe("−0.9 pts on a month ago");
    expect(kpis[2].querySelector(".p2-ks .p2m-up")!.textContent).toBe("+2.0 pts");
    expect(kpis[3].textContent).toContain("603 / 560on 6 Nov");
    expect(kpis[4].textContent).toContain("58 / 11new on 6 Nov");
    expect(body.querySelector(".p2-read")!.textContent).toBe("In simple words. Fewer than half of the counted stocks are rising (47.0%, down from 50.0% a month ago), and 42.7% are above their 200-day average, while the Nifty 50 is 4.6% above its own. More stocks rose than fell on 6 Nov (603 to 560); new 52-week highs outnumbered new lows 58 to 11.");
    // the chart: Above averages, 50-day first; a year of sessions; Period 1 year first
    const chart = within(body).getByRole("group", { name: "Chart" });
    expect(within(chart).getAllByRole("button").map((x) => [x.textContent, x.getAttribute("aria-pressed")])).toEqual([["Above averages", "true"], ["Rose minus fell", "false"], ["Highs and lows", "false"]]);
    const avg = within(body).getByRole("group", { name: "Average" });
    expect(within(avg).getAllByRole("button").map((x) => [x.textContent, x.getAttribute("aria-pressed")])).toEqual([["Rising (20-day)", "false"], ["50-day", "true"], ["200-day", "false"]]);
    const per = within(body).getByRole("combobox") as HTMLSelectElement;
    expect([...per.options].map((o) => o.textContent)).toEqual(["3 months", "6 months", "1 year"]);
    expect(per.value).toBe("0");
    expect(body.querySelector(".p2m-take")!.textContent).toBe("44.1% of counted stocks are above their 50-day average now, down 0.9 pts on a month ago.");
    expect(body.querySelector(".p2m-mid")).toBeTruthy();
    expect(within(body).getByText("Half of all stocks")).toBeTruthy();
    const ticks = () => [...body.querySelectorAll("svg.p2-svg text.p2m-ax")].map((t) => t.textContent!).filter((t) => /^[A-Z][a-z]{2}( \d{4})?$/.test(t));
    expect(ticks()).toContain("Jan 2026");
    // Rose minus fell, then Highs and lows (weekly bars)
    fireEvent.click(within(chart).getByRole("button", { name: "Rose minus fell" }));
    expect(body.querySelector(".p2m-take")!.textContent).toMatch(/^Over the last 10 sessions, on average \d+ more stocks rose than fell each day/);
    expect(within(body).getByText("More rose ↑")).toBeTruthy();
    expect(within(body).getByText("More fell ↓")).toBeTruthy();
    expect(within(body).queryByRole("group", { name: "Average" })).toBeNull();
    fireEvent.click(within(chart).getByRole("button", { name: "Highs and lows" }));
    expect(body.querySelector(".p2m-take")!.textContent).toMatch(/^Last 4 weeks: \d+ new 52-week highs and \d+ new lows; highs have outnumbered lows for \d+ weeks running\. The last bar is the week so far \(5 sessions\)|^Last 4 weeks: /);
    const bars = body.querySelectorAll("svg.p2-svg rect.p2m-fup");
    expect(bars.length).toBeGreaterThan(48);
    expect(bars.length).toBeLessThan(56);                            // one bar per week, not per day
    // Period redraws: 3 months has fewer weeks
    fireEvent.change(per, { target: { value: "63" } });
    expect(body.querySelectorAll("svg.p2-svg rect.p2m-fup").length).toBeLessThan(15);
    // the size table: every header with ⓘ; rows add up to the traded count; "By sector" goes to step 3
    const table = within(body).getByRole("table");
    const ths = [...table.querySelectorAll("thead th")];
    expect(ths.map((t) => t.textContent!.replace(/i$/, ""))).toEqual(["Company size", "Stocks", "Rising", "Above 50-day", "50-day vs a month ago", "Above 200-day", "Rose · fell", "Highs · lows", "50-day, 3 months"]);
    ths.forEach((t) => expect(t.querySelector("button.p2-i")).toBeTruthy());
    const rows = [...table.querySelectorAll("tbody tr")];
    expect(rows.map((x) => x.querySelector("th")!.textContent)).toEqual(["Large caps", "Mid caps", "Small caps", "Micro caps"]);
    expect(rows.reduce((t, x) => t + Number(x.querySelectorAll("td")[0].textContent!.replace(/,/g, "")), 0)).toBe(1199);
    rows.forEach((x) => expect(x.querySelector("svg.p2-spark polyline")!.getAttribute("points")!.split(" ")).toHaveLength(60));
    expect(rows[0].querySelectorAll("td")[3].textContent).toBe("+5.0 pts");
    const went: string[] = [];
    const on = (e: Event) => went.push((e as CustomEvent).detail);
    document.addEventListener("finlit:step", on);
    fireEvent.click(within(body).getByRole("button", { name: "By industry: the bars in 2 All groups" }));
    document.removeEventListener("finlit:step", on);
    expect(went).toEqual(["all"]);
    expect(body.textContent).toContain("Last column: share above the 50-day average over the past three months; the faint line is half.");
    expect(body.textContent).toContain("Describes past prices; not a forecast and not a recommendation. The list of counted stocks is today’s; it is reviewed once a month.");
    expect(body.textContent).not.toMatch(/\b(bullish|bearish|overbought|oversold|healthy market|buy|sell|hold|setup|entry|breakout)\b/i);
  });
  it("the tooltip follows the pointer: the date, the figures and the stocks traded; weekly in Highs and lows", async () => {
    at();
    fireEvent.click(await screen.findByRole("button", { name: /Market breadth/ }));
    const body = document.getElementById("p2L-brb")!;
    const svg = body.querySelector("svg.p2-svg") as SVGSVGElement;
    svg.getBoundingClientRect = () => ({ left: 0, top: 0, width: 700, height: 280, right: 700, bottom: 280, x: 0, y: 0, toJSON: () => ({}) });
    const hit = body.querySelector("rect.p2m-hit")!;
    fireEvent.pointerMove(hit, { clientX: 700, clientY: 100 });
    const tip = body.querySelector(".p2-tip")!;
    expect(tip.textContent).toBe("6 Nov 2026Rising 47.0%Above 50-day 44.1%Above 200-day 42.7%1,199 stocks traded");
    expect(body.querySelector("line.p2m-cross")).toBeTruthy();
    fireEvent.click(within(body).getByRole("button", { name: "Rose minus fell" }));
    fireEvent.pointerDown(body.querySelector("rect.p2m-hit")!, { clientX: 700, clientY: 100 });   // touch
    expect(body.querySelector(".p2-tip")!.textContent).toMatch(/^6 Nov 2026Rose 603Fell 56010-session average \+\d+1,199 stocks traded$/);
    fireEvent.click(within(body).getByRole("button", { name: "Highs and lows" }));
    fireEvent.pointerMove(body.querySelector("rect.p2m-hit")!, { clientX: 700, clientY: 100 });
    expect(body.querySelector(".p2-tip")!.textContent).toBe("Week to 6 Nov 20265 sessionsNew 52-week highs 94New 52-week lows 27");
    fireEvent.pointerLeave(body.querySelector(".p2-chart")!);
    expect(body.querySelector(".p2-tip")).toBeNull();
  });
});

describe("the size table's link names the page's All step", () => {
  it("with a Your step the All step is 3 (the pack's words); the Sectors view says sector", async () => {
    const { BreadthBand } = await import("../components/p2/breadth/BreadthBand");
    render(<BreadthBand b={BR()} open onToggle={() => {}} nifty={null} allStep="3 All sectors" noun="sector" />);
    expect(screen.getByRole("button", { name: "By sector: the bars in 3 All sectors" })).toBeTruthy();
    expect(screen.getByText(/^In simple words\./).parentElement!.textContent).not.toContain("Nifty");
  });
});
