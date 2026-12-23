// @vitest-environment jsdom
// #898 (22 Dec 2026): the sector build did not start in its morning hours, so the board still showed Friday 18 Dec at Tuesday's open while its header
// said "as of the latest close". While the board is a session behind the market's calendar (the board's latest_session, from the API), the header
// says so in plain words: "Not yet updated for Monday 21 Dec; showing the close of Friday 18 Dec." No alarm, no advice; otherwise the usual line.
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import board from "../lib/__fixtures__/pulse-board-6nov.json";
import history from "../../public/demo/sector-history.json";
import { behindLine } from "../lib/pulsePack";
import type { Board } from "../lib/sectors";

const st = vi.hoisted(() => ({ board: null as unknown }));
const q = (d: unknown) => ({ data: d, isLoading: false, isError: false, error: null, refetch: () => {} });
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorBoard: () => q(st.board) }));
vi.mock("../lib/sectorHistory", async (orig) => ({ ...(await orig<typeof import("../lib/sectorHistory")>()), useSectorHistory: () => ({ data: history }) }));
vi.mock("../lib/sectorExtra", async (orig) => ({ ...(await orig<typeof import("../lib/sectorExtra")>()), useIndustryMap: () => ({ data: undefined }) }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: null }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: vi.fn(() => new Promise(() => {})), useSearchIndex: () => ({ data: undefined }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold", upgrade: vi.fn(), has: () => true }), TIER: { basic: { n: "Basic", ic: "sprout", tc: "--t-basic" }, silver: { n: "Silver", ic: "medal", tc: "--t-silver" }, gold: { n: "Gold", ic: "crown", tc: "--t-gold" } } }));
vi.mock("../lib/taxonomy", async (orig) => ({ ...(await orig<typeof import("../lib/taxonomy")>()), useTaxonomyIndex: () => ({ data: { industries: Array.from({ length: 59 }, (_, i) => ({ industry: `Industry ${i}`, sector: `Sector ${i % 22}` })) } }) }));
import { SectorPulsePage } from "./SectorPulse";

beforeEach(() => { sessionStorage.clear(); localStorage.clear(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(cleanup);
const B = board as unknown as Board;
const at = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/sectors"]}><SectorPulsePage /></MemoryRouter></QueryClientProvider>);

describe("#898: the header says when the board is a session behind", () => {
  it("names the session it lacks and the close it shows", () => {
    expect(behindLine({ date: "2026-12-18", latest_session: "2026-12-21" })).toBe("Not yet updated for Monday 21 Dec; showing the close of Friday 18 Dec.");
  });
  it("says nothing extra when the board is current, the calendar is unknown, or there is no board", () => {
    expect(behindLine({ date: "2026-12-21", latest_session: "2026-12-21" })).toBeNull();
    expect(behindLine({ date: "2026-12-21", latest_session: "2026-12-18" })).toBeNull();
    expect(behindLine({ date: "2026-12-18", latest_session: null })).toBeNull();
    expect(behindLine({ date: "2026-12-18" })).toBeNull();
    expect(behindLine(null)).toBeNull();
  });
  it("the page's header line reads it while behind, and the usual line otherwise", () => {
    st.board = { ...B, date: "2026-12-18", latest_session: "2026-12-21" };
    at();
    expect(document.body.textContent).toContain("Not yet updated for Monday 21 Dec; showing the close of Friday 18 Dec.");
    expect(document.body.textContent).not.toContain("as of the latest close");
    cleanup();
    st.board = { ...B, latest_session: B.date };
    at();
    expect(document.body.textContent).toContain("as of the latest close");
    expect(document.body.textContent).not.toContain("Not yet updated");
  });
  it("gives no advice and raises no alarm", () => {
    const line = behindLine({ date: "2026-12-18", latest_session: "2026-12-21" }) ?? "";
    expect(line).not.toMatch(/\b(buy|sell|warning|error|alert|urgent)\b/i);
    expect(line).not.toContain("!");
  });
});
