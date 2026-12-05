// @vitest-environment jsdom
// Task #537 (dev-pack 47 v4.4), Find in the header of Sector Pulse and Sector Rotation: G2 (the list opens over the sticky steps bar) and L2 (Find, as the app
// should behave: every sector and every stock; up to 4 sectors or industries, then stocks, exact and shorter tickers first, then names; a sector opens its page, a
// stock its company report in a new tab, an industry on an Industries page scrolls to its row and flashes it; ↑ ↓ Enter Esc; widths; long names wrap).
// Made-up figures only. Each test renders its own page and its own query cache, so none depends on another's order.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SearchIndex } from "../../../lib/api";
import type { Show } from "../../../lib/sectors";

const INDEX: SearchIndex = {
  fields: ["symbol", "name", "bse", "ready"],
  rows: [["RELIANCE", "Reliance Industries Ltd", "500325", 1], ["HDFCBANK", "HDFC Bank Ltd", "500180", 1], ["RELAXO", "Relaxo Footwears Ltd", "530517", 1],
    ["REL", "Rel Made Up Ltd", null, 1], ["RELINFRA", "Reliance Infrastructure Ltd", "500390", 1], ["ABCX", "Reliable Data Services Ltd", null, 1],
    ["ZZBANK", "Not A Bank Co", null, 1], ["SBIN", "State Bank Of India", "500112", 1], ["BANKA", "Banka Made Up Ltd", null, 1]],
  industries: ["Petroleum Products", "Banks", "Footwear"], ind: [0, 1, 2, -1, -1, -1, 1, 1, -1],
};
const TAX = { macro_sectors: [], sectors: [], basic_industries: [], industries: [{ industry: "Petroleum Products", sector: "Oil, Gas & Consumable Fuels" }, { industry: "Banks", sector: "Financial Services" }] };
const SECTORS_BOARD = {
  rows: [{ name: "Financial Services", slug: "financial-services", kind: "sector", stocks_counted: 153, rotation: { rank: 8, ranked: 19 } },
    { name: "Information Technology", slug: "information-technology", kind: "sector", stocks_counted: 66, rotation: { rank: 16, ranked: 19 } },
    { name: "Realty", slug: "realty", kind: "sector", stocks_counted: 35, rotation: { rank: 9, ranked: 19 } }],
  too_few_stocks: [{ name: "Utilities", slug: "utilities", kind: "sector", stocks_counted: 6 }],
};
const st = vi.hoisted(() => ({ asked: [] as string[], indexOn: [] as boolean[] }));
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: vi.fn((path: string) => { st.asked.push(path); return Promise.resolve(path.startsWith("/api/sectors?show=sectors") ? SECTORS_BOARD : path === "/api/taxonomy" ? TAX : {}); }),
  useSearchIndex: (on: boolean) => { st.indexOn.push(on); return { data: on ? INDEX : undefined, isLoading: false }; } }));
import { FIND_GROUPS, FIND_MAX, PackHead, findHits, type FindGroup, type FindStock } from "./PulseHead";

function Where() { const l = useLocation(); return <output data-testid="where">{l.pathname + l.search}</output>; }
let qc: QueryClient;
type Row = { name: string; slug: string; kind?: string; stocks_counted?: number; rank?: number | null; ranked?: number | null; rotation?: { rank: number | null; ranked: number | null } | null };
function page({ show, rows, view = "simple", table = null }: { show: Show; rows: Row[]; view?: "simple" | "full"; table?: React.ReactNode }) {
  qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/sectors"]}>
    <div className="wrap sx sp sx-new">
      <PackHead page="pulse" title="Sector Pulse" desc="d" meta={null} side={null} view={view} onView={() => {}} industries={rows} show={show} onShow={() => {}} more={<button type="button" className="sx-dots">⋯</button>} />
      {table}
    </div><Where /></MemoryRouter></QueryClientProvider>);
}
const input = () => document.getElementById("sp-find-in") as HTMLInputElement;
const type = (t: string) => { fireEvent.focus(input()); fireEvent.change(input(), { target: { value: t } }); };
const options = () => screen.queryAllByRole("option");
const labels = () => options().map((o) => o.querySelector("b")?.textContent);
/** Wait until Find's lists are in (the sectors board and NSE's industries), and the page has drawn them. */
const settle = async () => {
  await waitFor(() => { expect(qc.getQueryData(["sectors", "board", "sectors"])).toBeTruthy(); expect(qc.getQueryData(["taxonomy-index"])).toBeTruthy(); });
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
};

beforeEach(() => { st.asked = []; st.indexOn = []; });
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("L2 the order of the list (findHits)", () => {
  const stocks: FindStock[] = INDEX.rows.map((r) => ({ symbol: r[0], name: r[1], sector: null }));
  it("puts the exact ticker first, then shorter tickers, then names", () => {
    const h = findHits("rel", [], stocks).map((x) => x.label);
    expect(h.slice(0, 4)).toEqual(["REL", "RELAXO", "RELIANCE", "RELINFRA"]);   // REL is exact; then 6, 8, 8 letters (A to Z)
    expect(h[4]).toBe("ABCX");                                                // a name match ("Reliable Data") after every ticker match
    expect(findHits("RELIANCE", [], stocks)[0].label).toBe("RELIANCE");
  });
  it("names after tickers: a word that starts with the text, and nothing for an empty text", () => {
    const h = findHits("bank", [], stocks).map((x) => x.label);
    expect(h[0]).toBe("BANKA");                                               // the only ticker starting with BANK
    expect(h.slice(1).sort()).toEqual(["HDFCBANK", "SBIN", "ZZBANK"].sort());  // then the names with the word "Bank"
    expect(findHits("  ", [], stocks)).toEqual([]);
  });
  it("shows up to 4 sectors or industries, then stocks, 8 in all", () => {
    const groups: FindGroup[] = Array.from({ length: 7 }, (_, i) => ({ k: "sec", name: `Rel group ${i}`, slug: `g${i}`, sub: "Sector" }));
    const h = findHits("rel", groups, stocks);
    expect(h.filter((x) => x.k === "sec")).toHaveLength(FIND_GROUPS);
    expect(h).toHaveLength(FIND_MAX);
    expect(h.slice(0, FIND_GROUPS).every((x) => x.k === "sec")).toBe(true);    // groups first
    expect(h.slice(FIND_GROUPS).every((x) => x.k === "stk")).toBe(true);
  });
  it("finds a sector by the start of its name or a word, and by its initials (IT)", () => {
    const groups: FindGroup[] = [{ k: "sec", name: "Capital Goods", slug: "capital-goods", sub: "" }, { k: "sec", name: "Information Technology", slug: "information-technology", sub: "" }];
    expect(findHits("it", groups, []).map((x) => x.label)).toEqual(["Information Technology"]);   // not "cap-it-al": two letters inside a word do not count
    expect(findHits("tech", groups, []).map((x) => x.label)).toEqual(["Information Technology"]);
  });
});

describe("L2 Find on the page", () => {
  it("asks for nothing until it is used, then reads every sector and every stock", async () => {
    page({ show: "sectors", rows: [] });
    expect(st.indexOn.every((x) => !x)).toBe(true);
    expect(st.asked).toEqual([]);
    type("fin");
    await settle();
    expect(st.indexOn.at(-1)).toBe(true);
    expect(st.asked).toEqual(expect.arrayContaining(["/api/sectors?show=sectors", "/api/taxonomy"]));
  });
  it("a sector's row shows its stocks and its rank, and opens the sector page", async () => {
    page({ show: "sectors", rows: [{ name: "Financial Services", slug: "financial-services", kind: "sector", stocks_counted: 153, rotation: { rank: 8, ranked: 19 } }] });
    type("fin");
    await settle();
    const o = options().find((x) => x.querySelector("b")?.textContent === "Financial Services")!;
    expect(o.textContent).toContain("Sector · 153 counted stocks · rank 8 of 19");
    const a = within(o).getByRole("link");
    expect(a.getAttribute("href")).toBe("/sectors/financial-services?show=sectors");
    expect(a.getAttribute("target")).toBeNull();
    fireEvent.click(a);
    expect(screen.getByTestId("where").textContent).toBe("/sectors/financial-services?show=sectors");
  });
  it("on Rotation the rank is the rotation rank from the page's own rows; a sector too small for a rank says so", async () => {
    page({ show: "sectors", rows: [{ name: "Financial Services", slug: "financial-services", kind: "sector", stocks_counted: 153, rank: 3, ranked: 19 }] });
    type("fin");
    await settle();
    expect(options().find((x) => x.querySelector("b")?.textContent === "Financial Services")!.textContent).toContain("rank 3 of 19");
    fireEvent.change(input(), { target: { value: "util" } });
    await settle();
    expect(options()[0].textContent).toContain("Sector · 6 counted stocks · too few stocks for a rank");
  });
  it("a stock's row shows its name and sector and opens the company report in a new tab (↗)", async () => {
    page({ show: "sectors", rows: [] });
    type("reliance");
    await settle();
    const o = options().find((x) => x.querySelector("b")?.textContent === "RELIANCE")!;
    expect(o.querySelector("small")?.textContent).toBe("Reliance Industries Ltd · Oil, Gas & Consumable Fuels");
    const a = within(o).getByRole("link");
    expect(a.getAttribute("href")).toBe("/stocks/RELIANCE");
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toContain("noopener");
    expect(a.className).toContain("spx-find-stk");                            // the ↗ after the ticker (sectors-premium.css)
    expect(a.getAttribute("aria-label")).toContain("new tab");
  });
  it("↑ ↓ move through the list, Enter opens the choice, Esc closes it", async () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    page({ show: "sectors", rows: [] });
    type("rel");
    await settle();
    const n = options().length;
    expect(n).toBeGreaterThan(2);
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    expect(options()[0].getAttribute("aria-selected")).toBe("true");
    expect(input().getAttribute("aria-activedescendant")).toBe(options()[0].id);
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    expect(options()[1].getAttribute("aria-selected")).toBe("true");
    expect(options()[0].getAttribute("aria-selected")).toBe("false");
    fireEvent.keyDown(input(), { key: "ArrowUp" });
    fireEvent.keyDown(input(), { key: "ArrowUp" });
    expect(options()[n - 1].getAttribute("aria-selected")).toBe("true");     // up from the first goes round to the last
    fireEvent.keyDown(input(), { key: "Escape" });
    expect(screen.queryByRole("listbox")).toBeNull();
    expect(input().getAttribute("aria-expanded")).toBe("false");
    fireEvent.change(input(), { target: { value: "reli" } });
    fireEvent.keyDown(input(), { key: "ArrowDown" });
    const first = labels()[0];
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(open).toHaveBeenCalledWith(`/stocks/${first}`, "_blank", "noopener,noreferrer");
    expect(screen.queryByRole("listbox")).toBeNull();
  });
  it("Enter on a sector opens its page", async () => {
    page({ show: "sectors", rows: [] });
    type("realty");
    await settle();
    expect(labels()[0]).toBe("Realty");
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(screen.getByTestId("where").textContent).toBe("/sectors/realty?show=sectors");
  });
  it("says so when nothing matches", async () => {
    page({ show: "industries", rows: [] });
    type("qqqq");
    await settle();
    expect(options()).toHaveLength(0);
    expect(await screen.findByText("No sector, industry or stock matches “qqqq”.")).toBeTruthy();   // once the lists are in ("Looking through…" before)
  });
});

describe("L2 Industries: every industry on the page too; one scrolls to its row and flashes it", () => {
  const rows = [{ name: "Banks", slug: "banks", kind: "industry", stocks_counted: 41 }, { name: "Realty", slug: "realty", kind: "industry", stocks_counted: 35 }];
  const table = <table><tbody>
    <tr className="sp-row" data-testid="row-banks"><td><button type="button" className="sp-exp" aria-controls="sp-x-banks">Banks</button></td></tr>
    <tr className="sp-row"><td><button type="button" className="sp-exp" aria-controls="sp-x-realty">Realty</button></td></tr></tbody></table>;
  it("lists the industry before the sectors, and choosing it scrolls to its row and flashes it", async () => {
    vi.spyOn(Element.prototype, "getClientRects").mockImplementation(() => [{}] as unknown as DOMRectList);   // jsdom draws nothing: every row is "on screen"
    const scroll = vi.fn(), had = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = scroll;
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      page({ show: "industries", rows, view: "full", table });
      type("realty");
      await settle();
      expect(options().map((o) => [o.querySelector("b")?.textContent, o.querySelector("small")?.textContent])).toEqual(expect.arrayContaining([
        ["Realty", "Industry on this page · go to its row"], ["Realty", "Sector · 35 counted stocks · rank 9 of 19"]]));
      expect(options()[0].querySelector("small")?.textContent).toBe("Industry on this page · go to its row");
      fireEvent.change(input(), { target: { value: "bank" } });
      await settle();
      expect(labels()[0]).toBe("Banks");
      fireEvent.click(within(options()[0]).getByRole("link"));
      const tr = screen.getByTestId("row-banks");
      expect(tr.classList.contains("spx-find-hit")).toBe(true);
      expect(scroll).toHaveBeenCalledWith({ block: "center", behavior: "smooth" });
      expect(screen.getByTestId("where").textContent).toBe("/sectors");       // stays on the page
      expect(input().value).toBe("Banks");
      act(() => { vi.advanceTimersByTime(2300); });
      expect(tr.classList.contains("spx-find-hit")).toBe(false);              // the flash ends
    } finally { vi.useRealTimers(); Element.prototype.scrollIntoView = had; }
  });
  it("with no line for it in this view (a closed step), it opens the industry's page", async () => {
    page({ show: "industries", rows });
    type("bank");
    await settle();
    expect(options()[0].querySelector("small")?.textContent).toBe("Industry · go to it");
    fireEvent.keyDown(input(), { key: "Enter" });
    expect(screen.getByTestId("where").textContent).toBe("/sectors/banks");
  });
});

describe("G2 and L2 styles (sectors-premium.css)", () => {
  const css = readFileSync(join(process.cwd(), "src/styles/sectors-premium.css"), "utf8");
  const block = css.slice(css.indexOf("/* Task #537 Find (G2, L2)"));
  it("raises the list over the sticky steps bar (z-index 60 against the bar's 30)", () => {
    expect(block).toMatch(/\.sp-find-box \.sp-find-list \{ z-index: 60 !important;/);
    expect(css).toMatch(/html \.wrap\.sx\.sp\.sx-new \.sp-find-list \{ z-index: 60 !important; \}/);
  });
  it("Find is 23vw between 250 and 310 px on desktop, fills the header row on tablets, the whole row on phones; the list wraps long names", () => {
    expect(css).toContain(".sp-find input { width: clamp(250px, 23vw, 310px) !important; }");
    expect(block).toMatch(/@media \(min-width: 761px\) and \(max-width: 1180px\) \{ html \.wrap\.sx\.sp\.sx-new \.sp-head-bar \.sp-find \{ max-width: none; \} \}/);
    expect(css).toMatch(/@media \(max-width: 760px\) \{\s*html \.wrap\.sx\.sp\.sx-new \.sp-find \{ flex: 1 1 calc\(100% - 56px\) !important;/);
    expect(block).toMatch(/@media \(max-width: 760px\) \{ html \.wrap\.sx\.sp\.sx-new \.sp-find-box \.sp-find-list \{ left: 0; right: 0; width: auto !important;/);
    expect(css).toMatch(/\.sp-find-list a :is\(b, small\) \{ white-space: normal !important;/);
    expect(css).toMatch(/a\.spx-find-stk b::after \{ content: ""; display: inline-block;[^}]*mask: url\("data:image\/svg\+xml,[^"]*M14 4h6v6M20 4l-9 9/);   // task #542 item 29: the site's external icon, not a typed ↗
  });
});
