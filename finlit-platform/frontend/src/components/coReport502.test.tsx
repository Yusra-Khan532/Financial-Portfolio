// @vitest-environment jsdom
// Task #502 (dev pack 44): the shell marks the company report's page with the class "co-report", which scopes the report's surface, edge and
// contrast rules. Only /stocks/{symbol} has it, and it goes again when the member moves to another page.
import { act, cleanup, render } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useNavigate } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppShell } from "./AppShell";
import { isCompanyReport } from "../lib/nav";

vi.mock("../lib/auth", () => { const auth = () => ({ user: { email: "a@b.c" }, isAdmin: false }); return { useAuth: auth, useAuthMaybe: auth }; });   // task #499: the menu reads useAuthMaybe
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ plan: "gold" }) }));
vi.mock("../lib/screens", () => ({ useSavedScreens: () => [] }));
vi.mock("../lib/watchlist", () => ({ useWatchlist: () => ({ lists: [] }) }));
vi.mock("../lib/portfolio", () => ({ usePortfolio: () => ({ holdings: [] }) }));
vi.mock("../lib/alerts", () => ({ useAlerts: () => ({ alerts: [] }), useNotices: () => ({ unread: 0 }) }));

afterEach(() => { cleanup(); localStorage.clear(); });

let go: (to: string) => void = () => {};
function Page() { go = useNavigate(); return <p>page</p>; }
const show = (path: string) => render(<MemoryRouter initialEntries={[path]}><Routes><Route element={<AppShell />}><Route path="*" element={<Page />} /></Route></Routes></MemoryRouter>);
const main = (c: HTMLElement) => c.querySelector(".shell-main")!;

describe("task #502: the co-report scope", () => {
  it("is the company report's route only", () => {
    for (const p of ["/stocks/RELIANCE", "/stocks/M&M", "/stocks/RELIANCE/"]) expect(isCompanyReport(p), p).toBe(true);
    for (const p of ["/stocks", "/stocks/", "/stocks/RELIANCE/peers", "/screener", "/research", "/funds/118955", "/compare", "/"]) expect(isCompanyReport(p), p).toBe(false);
  });
  it("puts co-report on shell-main on /stocks/{symbol}, and nowhere else", () => {
    const a = show("/stocks/RELIANCE");
    expect(main(a.container).className).toBe("shell-main co-report");
    cleanup();
    for (const p of ["/research", "/screener", "/funds/118955"]) { const r = show(p); expect(main(r.container).className, p).toBe("shell-main"); cleanup(); }
  });
  it("takes it off again when the member moves on to another page", () => {
    const { container } = show("/stocks/RELIANCE");
    expect(main(container).classList.contains("co-report")).toBe(true);
    act(() => go("/screener"));
    expect(main(container).classList.contains("co-report")).toBe(false);
    act(() => go("/stocks/TCS"));
    expect(main(container).classList.contains("co-report")).toBe(true);
  });
});
