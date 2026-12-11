// @vitest-environment jsdom
// Task #449 (Sector Rotation, developer file 43): a signed-in member with shares. Count by (Value / Number of shares) on Your sectors, the wallet and its key
// line, and the new-step dots kept in the member's prefs.viewsSeen (not only for the browser session).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import rot from "../lib/__fixtures__/rotation-6nov.json";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import { prefs } from "../lib/prefs";

const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
const HELD = [{ id: "1", symbol: "SUNPHARMA", qty: 10, price: 1, owned: true }, { id: "2", symbol: "CIPLA", qty: 5, price: 1, owned: true }, { id: "3", symbol: "DIXON", qty: 2, price: 1, owned: true }, { id: "4", symbol: "NOGROUP", qty: 1, price: 1, owned: true }];
const GROUP: Record<string, string> = { SUNPHARMA: "pharmaceuticals-biotechnology", CIPLA: "pharmaceuticals-biotechnology", DIXON: "aerospace-defense" };
vi.mock("../lib/rotation", async (orig) => ({ ...(await orig<typeof import("../lib/rotation")>()), useRotationMap: () => q(rot) }));
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(board) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: { id: "u1", email: "m@example.com", name: "M", role: "investor", plan: "gold" } }) }));
vi.mock("../lib/portfolio", async (orig) => ({ ...(await orig<typeof import("../lib/portfolio")>()), usePortfolio: () => ({ holdings: HELD }) }));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn((path: string) => path.startsWith("/api/sectors/membership") ? Promise.resolve({ groups: Object.fromEntries(Object.entries(GROUP).map(([s, slug]) => [s, { slug }])) }) : new Promise(() => {})),
  useSearchIndex: () => ({ data: undefined }),
  useQuotesFor: () => ({ data: { fields: [], rows: [["SUNPHARMA", 100], ["CIPLA", 100], ["DIXON", 250], ["NOGROUP", 500]] } }),
}));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }) }));
import { SectorRotationPage } from "./SectorRotation";

beforeEach(() => { localStorage.clear(); sessionStorage.clear(); prefs.set({ viewsSeen: [] }); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);
const at = async () => { render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors/rotation?show=industries"]}><SectorRotationPage /></MemoryRouter></QueryClientProvider>); await act(async () => { await Promise.resolve(); }); };

describe("task #449: a member with shares", () => {
  it("Your sectors: Count by Value (default) and Number of shares change the lead, the bar and the rows", async () => {
    await at();
    fireEvent.click(screen.getByRole("button", { name: /^2 Your groups/ }));
    const step = document.querySelector('[data-r49-step="yours"]') as HTMLElement;
    const g = within(step).getByRole("group", { name: "Count by" });
    expect(within(g).getByRole("button", { name: "Value" }).getAttribute("aria-pressed")).toBe("true");
    // value: pharma 1,500, aerospace 500, no group 500 → 60% · 20% · 20%
    expect(step.querySelector(".r49-lead")?.textContent).toBe("60% of your portfolio value is in groups that are ahead and gaining.");
    fireEvent.click(within(step).getByRole("button", { name: /^About “How your .* compare”$/ }));          // task #537 (T11): the rest is in the title's i
    expect(screen.getByRole("tooltip", { hidden: true }).textContent).toContain("The rest: 20% ahead but slowing and 20% with no NSE industry.");
    expect(step.querySelectorAll(".r49-stack > i").length).toBe(3);
    fireEvent.click(within(g).getByRole("button", { name: "Number of shares" }));
    expect(step.querySelector(".r49-lead")?.textContent).toBe("1 of your 2 groups is ahead and gaining.");
    expect(step.textContent).toContain("2 of your shares");
    expect(step.querySelector(".r49-peerline")?.textContent).toMatch(/^Your shares vs their group/);   // task #537 (T12): the label line's words
    expect(within(step.querySelector(".r49-peerline") as HTMLElement).getByRole("button", { name: "About “Against its own sector”" })).toBeTruthy();
  });
  it("the wallet marks the member's groups, with its key line under the facts", async () => {
    await at();
    expect((await screen.findAllByRole("img", { name: "The wallet mark" })).length).toBe(1);
    expect(screen.getAllByRole("img", { name: "In your portfolio", hidden: true }).length).toBeGreaterThan(0);
    expect(document.querySelector(".r49-key")?.textContent).toBe(" marks a group or a stock you hold shares in");
    expect(within(document.querySelector(".r49-key") as HTMLElement).getByRole("img", { name: "The wallet mark" })).toBeTruthy();
  });
  it("new-step dots are kept in the member's prefs.viewsSeen, keyed by view and the reading's date", async () => {
    await at();
    expect(prefs.get().viewsSeen).toContain(`r49i:${rot.date}-today`);
    fireEvent.click(screen.getByRole("button", { name: /^4 What changed/ }));
    expect(prefs.get().viewsSeen).toContain(`r49i:${rot.date}-chg`);
    expect(sessionStorage.getItem(`rp449:seen:industries:${rot.date}`)).toBeNull();   // a member's are not only for the session
    cleanup(); await at();
    expect(document.querySelector('.r49-st[data-step="chg"]')?.getAttribute("aria-label")).not.toMatch(/new since/);
  });
});
