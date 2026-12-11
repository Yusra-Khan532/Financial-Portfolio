// @vitest-environment jsdom
// Task #449, the Gold check of 29 Nov 2026 (signed-in Gold member, My portfolio): (1) Count by Value read "54% of your portfolio value…" though the member's
// shares have no quantities; Value now counts only a real quantity × last close, is off with its reason when none has one, and says how many it counts when
// some do; (2) the share with no NSE sector is named as "value not known", never "0.0%"; (4) Inside a sector folds after 5 rows for every filter (Leaders
// showed all 10 unfolded); the stock page's "Open Sector Rotation" link goes to /sectors/rotation (3).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import rot from "../lib/__fixtures__/rotation-6nov.json";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import { prefs } from "../lib/prefs";

type H = { id: string; symbol: string; qty: number; price: number; owned?: boolean };
const st = vi.hoisted(() => ({ holdings: [] as H[] }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
const GROUP: Record<string, string> = { SUNPHARMA: "pharmaceuticals-biotechnology", CIPLA: "pharmaceuticals-biotechnology", DIXON: "aerospace-defense" };   // NOGROUP: no NSE industry
// 12 counted stocks, 10 of them Leaders (as the founder saw in Capital Goods)
const STOCKS = Array.from({ length: 12 }, (_, i) => ({ symbol: `S${i + 1}`, name: `Stock ${i + 1}`, return_6m_pct: 50 - i, peer_label: i < 10 ? "Leader" : "Laggard" }));
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationMap: () => q(rot) }));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(board) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "u1", email: "m@example.com", name: "M", role: "investor", plan: "gold" }, seesAll: false }) }));
vi.mock("../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../lib/portfolio")>()), usePortfolio: () => ({ holdings: st.holdings }) }));
vi.mock("../lib/prismScores", async (orig) => ({ ...(await orig<typeof import("../lib/prismScores")>()), usePrismScores: () => ({}) }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn((path: string) => path.startsWith("/api/sectors/membership") ? Promise.resolve({ groups: Object.fromEntries(Object.entries(GROUP).map(([s, slug]) => [s, { slug }])) })
    : path.startsWith("/api/sectors/") ? Promise.resolve({ slug: "x", name: "X", stocks: STOCKS, not_counted: null }) : new Promise(() => {})),
  useSearchIndex: () => ({ data: undefined }),
  useQuotesFor: () => ({ data: { fields: [], rows: [["SUNPHARMA", 100], ["CIPLA", 100], ["DIXON", 250], ["NOGROUP", 500]] } }),
}));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }) }));
import { SectorRotationPage } from "./SectorRotation";

beforeEach(() => { localStorage.clear(); sessionStorage.clear(); prefs.set({ viewsSeen: [] }); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);
const at = async () => {
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors/rotation?show=industries"]}><SectorRotationPage /></MemoryRouter></QueryClientProvider>);
  await act(async () => { await Promise.resolve(); await Promise.resolve(); });
};
const yours = async () => {
  await at();
  fireEvent.click(screen.getByRole("button", { name: /^2 Your groups/ }));
  return document.querySelector('[data-r49-step="yours"]') as HTMLElement;
};
/** The section title's i, opened: its text (task #537, T11: the verdict's rest is there). */
const titleTip = (step: HTMLElement) => { fireEvent.click(within(step).getByRole("button", { name: /^About “How your .* compare”$/ })); return screen.getByRole("tooltip", { hidden: true }).textContent ?? ""; };
const name = (symbol: string): H => ({ id: symbol, symbol, qty: 1, price: 0 });                  // a name added without a quantity: kept as 1 share, not owned
const buy = (symbol: string, qty: number): H => ({ id: symbol, symbol, qty, price: 1, owned: true });

describe("the Gold check: Count by Value", () => {
  it("no share has a quantity: Value is off with its reason and Number of shares is used; no 'portfolio value' and no %", async () => {
    st.holdings = [name("SUNPHARMA"), name("CIPLA"), name("DIXON"), name("NOGROUP")];
    const step = await yours();
    const g = within(step).getByRole("group", { name: "Count by" });
    const value = within(g).getByRole("button", { name: "Value" });
    expect(value.hasAttribute("disabled")).toBe(true);
    expect(within(g).getByRole("button", { name: "Number of shares" }).getAttribute("aria-pressed")).toBe("true");
    // task #537 (B11): Count by sits in the header's toolbar row; its reason is the line under the header
    const why = step.querySelector("p.r49-cbwhy") as HTMLElement;
    expect(why.textContent).toContain("None of your 4 shares has a quantity yet: add quantities in My portfolio to count by value. Until then each share counts once.");
    expect(within(why).getByRole("link", { name: "Add quantities" }).getAttribute("href")).toBe("/portfolio");
    expect(step.querySelector(".r49-lead")?.textContent).toBe("1 of your 2 groups is ahead and gaining.");
    expect(titleTip(step)).toContain("1 of your 2 groups is ahead and gaining. 1 is ahead but slowing.");
    expect(step.textContent).not.toMatch(/portfolio value|of your portfolio|of the value counted|0\.0%/);
    const fy = await screen.findByTestId("for-you");   // waits: the box shows once the groups are fetched (a slow runner missed it, 11 Dec 2026)
    expect(fy.querySelector(".spx-pf2")).toBeNull();                                               // For you this week: no value figure either (task #537: the line became a figure)
    expect(fy.textContent).not.toMatch(/of your portfolio|of the value counted|0\.0%/);
  });
  it("some shares have a quantity: Value counts those, says how many, and names the no-industry share as not known (never 0.0%)", async () => {
    st.holdings = [buy("SUNPHARMA", 10), name("CIPLA"), buy("DIXON", 2), name("NOGROUP")];
    const step = await yours();
    const g = within(step).getByRole("group", { name: "Count by" });
    expect(within(g).getByRole("button", { name: "Value" }).getAttribute("aria-pressed")).toBe("true");
    // value: pharma 10 × 100 = 1,000, aerospace 2 × 250 = 500 → 67% · 33%; CIPLA and NOGROUP have no quantity
    expect(step.querySelector(".r49-lead")?.textContent).toBe("67% of the value counted is in groups that are ahead and gaining.");
    expect(titleTip(step)).toContain("67% of the value counted is in groups that are ahead and gaining. The rest: 33% ahead but slowing.");   // task #537 (T11): the rest in the i
    expect(step.querySelector("p.r49-cbwhy")?.textContent).toBe("Value counts 2 of your 4 shares, the ones with a quantity and a last close. The other 2 have no quantity yet (CIPLA and NOGROUP), so they are left out. That includes the share with no NSE industry (NOGROUP), so its value is not known. Add quantities");
    expect(step.textContent).not.toMatch(/0\.0%|of your portfolio/);
    expect(step.textContent).toContain("of the value counted");
    const pf = (await screen.findByTestId("for-you")).querySelector(".spx-pf2")!;                          // task #537: the value line is the figure's name
    expect(pf.getAttribute("aria-label")).toMatch(/^\d+% of the value of the 2 of your 4 shares with a quantity and a last close is in groups ahead of the average group/);
    expect(pf.getAttribute("aria-label")).not.toMatch(/of your portfolio is/);
  });
  it("every share has a quantity: 'your portfolio value', the no-industry share by its own value, and no note", async () => {
    st.holdings = [buy("SUNPHARMA", 10), buy("CIPLA", 5), buy("DIXON", 2), buy("NOGROUP", 1)];
    const step = await yours();
    expect(step.querySelector(".r49-lead")?.textContent).toBe("60% of your portfolio value is in groups that are ahead and gaining.");
    expect(titleTip(step)).toContain("60% of your portfolio value is in groups that are ahead and gaining. The rest: 20% ahead but slowing and 20% with no NSE industry.");
    expect(step.querySelector(".r49-cbwhy")).toBeNull();
  });
});

describe("For you this week on Sector Rotation (task #537: T1, T9, J5, K9)", () => {
  it("the verdict, a week ago against now in groups ahead, the groups that changed box, every group at a glance, the foot", async () => {
    st.holdings = [buy("SUNPHARMA", 10), buy("CIPLA", 5), buy("DIXON", 2)];
    await at();
    const fy = await screen.findByTestId("for-you");   // waits: the box shows once the groups are fetched (a slow runner missed it, 11 Dec 2026)
    expect(fy.closest(".spx-cols")!.classList.contains("is-solo")).toBe(false);                   // two halves: For you beside The market
    expect(document.getElementById("spx-you-h")!.textContent).toMatch(/^For you this weekYour 3 shares, in 2 groups/);
    expect(fy.querySelector(".spx-verdict")!.textContent).toMatch(/^(None|\d) of your 2 groups changed box this week\.$/);
    // pharma 1,500 + aerospace 500: each group's share of the portfolio, largest first
    const glance = [...fy.querySelectorAll(".spx-glance li")];
    expect(glance.map((li) => li.querySelector(".spx-g-w b")!.textContent)).toEqual(["75%", "25%"]);
    expect(glance.every((li) => li.querySelector(".sp-chip, .rp-chip, [class*=box]"))).toBe(true);
    const rows = [...fy.querySelectorAll<HTMLElement>(".spx-pf2-r")];
    expect(rows.map((r) => r.querySelector("span")!.textContent)).toEqual(["A week ago", "Now"]);
    fireEvent.focus(rows[1]);
    expect(within(fy).getByRole("tooltip").textContent).toMatch(/^Now · \d+% of your portfolio/);
    fireEvent.blur(rows[1]);
    expect(within(fy).getByRole("button", { name: "See all your groups →" })).toBeTruthy();
    expect(screen.queryByTestId("no-shares")).toBeNull();
  });
});

describe("the Gold check: Inside an industry folds the same way for every filter", () => {
  it("All 12 and Leaders (10) both show 5 rows, then Show all N", async () => {
    st.holdings = [buy("SUNPHARMA", 10)];
    await at();
    fireEvent.click(screen.getByRole("button", { name: /^\d Inside an industry/ }));
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    const step = document.querySelector('[data-r49-step="inside"]') as HTMLElement;
    const rows = () => step.querySelectorAll(".sx-t tbody tr").length;
    const f = within(step).getByRole("group", { name: "Filter" });
    expect(rows()).toBe(5);
    expect(within(step).getByRole("button", { name: "Show all 12 ▾" })).toBeTruthy();
    fireEvent.click(within(f).getByRole("button", { name: "Leaders" }));
    expect(rows()).toBe(5);
    fireEvent.click(within(step).getByRole("button", { name: "Show all 10 ▾" }));
    expect(rows()).toBe(10);
    expect(within(step).getByRole("button", { name: "Show fewer ▴" })).toBeTruthy();
    fireEvent.click(within(f).getByRole("button", { name: /^All 12/ }));                            // a new filter starts folded again
    expect(rows()).toBe(5);
  });
});

describe("the Gold check: /sector-rotation", () => {
  it("the stock page links to /sectors/rotation, and the app sends the old address there", () => {
    // task #437 (developer file 54): the Rotation tab moved from WhereStands.tsx to IndustryNow.tsx; the link follows it
    const where = readFileSync(resolve(__dirname, "../stock/pack/WhereStands.tsx"), "utf8"), now = readFileSync(resolve(__dirname, "../stock/pack/IndustryNow.tsx"), "utf8"),
      app = readFileSync(resolve(__dirname, "../App.tsx"), "utf8");
    expect(where + now).not.toContain('to="/sector-rotation"');
    expect(now).toContain('to="/sectors/rotation">Open Sector Rotation');
    expect(app).toContain('<Route path="sector-rotation" element={<Navigate to="/sectors/rotation" replace />} />');
  });
});
