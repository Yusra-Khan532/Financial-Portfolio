// @vitest-environment jsdom
// Task #831 (FinLit AI D10): the morning brief page shows each line with its figure and its source, grouped by holdings, watchlists and
// the economy; the switch is prefs.morningBrief; no brief yet says when the first one comes; a visitor is asked to sign in.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const st = vi.hoisted(() => ({ user: { id: "u1", email: "m@x.in" } as unknown, body: null as unknown, fail: false }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user, ready: true }) }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async () => { if (st.fail) throw new Error("down"); return st.body; }) }));

import { BriefPage, type BriefResp } from "./Brief";
import { prefs } from "../lib/prefs";

const BODY: BriefResp = {
  on: true, note: "Your morning brief describes what was filed and published ... Information only, not investment advice.",
  briefs: [
    { day: "2026-12-18", since: "2026-12-17T01:00:00Z", createdAt: "2026-12-18T01:00:00Z", counts: { held: 2, economy: 1 }, lines: [
      { kind: "trend", group: "held", symbol: "BRA", company: "Bra Ltd", title: "Operating margin below its own range",
        figure: "11.0% in the quarter to Sep 2026; the previous 8 quarters ran from 15.2% to 16.2%", source: "FinLit's quarterly results", link: "/stocks/BRA", date: null },
      { kind: "result", group: "held", symbol: "BRA", company: "Bra Ltd", title: "Financial Results: unaudited results", topic: "Results",
        figure: "Revenue Rs 1,234 cr (+12.3% YoY) · net profit Rs 120 cr (-4.0% YoY), quarter to Sep 2026", source: "Exchange filing",
        link: "https://nsearchives.nseindia.com/corporate/BRA_0.pdf", date: "2026-12-17" },
      { kind: "policy", group: "economy", symbol: null, company: null, title: "India CPI inflation", figure: "3.1% (previous 2.9%)",
        source: "FinLit's economic calendar", link: "https://mospi.gov.in/", date: "2026-12-17" }] },
    { day: "2026-12-17", since: "2026-12-16T01:00:00Z", createdAt: "2026-12-17T01:00:00Z", counts: { followed: 1 }, lines: [
      { kind: "filing", group: "followed", symbol: "BRB", company: "Brb Ltd", title: "Award of Order: Rs 410 crore", topic: "Orders & contracts",
        figure: null, source: "Exchange filing", link: "https://nsearchives.nseindia.com/corporate/BRB_1.pdf", date: "2026-12-16" }] }],
};

const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <MemoryRouter><BriefPage /></MemoryRouter></QueryClientProvider>);

beforeEach(() => { st.user = { id: "u1", email: "m@x.in" }; st.body = BODY; st.fail = false; prefs.set({ morningBrief: true }, true); });
afterEach(cleanup);

describe("the morning brief page", () => {
  it("shows each line with its figure and source, by holdings and the economy", async () => {
    open();
    const held = await screen.findByRole("region", { name: "Your holdings" });
    expect(within(held).getByText("Operating margin below its own range")).toBeTruthy();
    expect(within(held).getByText(/Revenue Rs 1,234 cr \(\+12\.3% YoY\)/)).toBeTruthy();
    const src = within(held).getByRole("link", { name: "Exchange filing" });
    expect(src.getAttribute("href")).toBe("https://nsearchives.nseindia.com/corporate/BRA_0.pdf");
    expect(src.getAttribute("rel")).toContain("noopener");
    expect(within(held).getAllByRole("link", { name: "Bra Ltd" })[0].getAttribute("href")).toBe("/stocks/BRA");
    const eco = screen.getByRole("region", { name: "The economy" });
    expect(within(eco).getByText("3.1% (previous 2.9%)")).toBeTruthy();
    expect(screen.queryByRole("region", { name: "Your watchlists" })).toBeNull();
    expect(screen.getByText(/not investment advice/)).toBeTruthy();
  });

  it("opens an earlier day", async () => {
    open();
    fireEvent.click(await screen.findByRole("button", { name: /17 Dec/ }));
    const w = await screen.findByRole("region", { name: "Your watchlists" });
    expect(within(w).getByText("Award of Order: Rs 410 crore")).toBeTruthy();
    expect(within(w).getByText("Orders & contracts")).toBeTruthy();
  });

  it("the switch is the member's preference", async () => {
    open();
    const sw = await screen.findByRole("checkbox", { name: /morning brief/ });
    expect((sw as HTMLInputElement).checked).toBe(true);
    fireEvent.click(sw);
    expect(prefs.get().morningBrief).toBe(false);
  });

  it("says when the first brief comes, or asks a visitor to sign in", async () => {
    st.body = { briefs: [], on: true, note: "x" };
    open();
    expect(await screen.findByText(/first brief is built on the next weekday morning/)).toBeTruthy();
    cleanup();
    st.user = null;
    open();
    expect(screen.getByText("Sign in to see your brief")).toBeTruthy();
  });

  it("a brief that did not arrive says so", async () => {
    st.fail = true;
    open();
    expect(await screen.findByRole("alert", undefined, { timeout: 5000 })).toBeTruthy();   // after the page's one retry
  });
});
