// @vitest-environment jsdom
// Task #656 (F2, "Missing and suspect figures"): on the Mirae Asset NYSE FANG+ ETF page, Tracks said "index not told", the expense ratio was a dash and
// Price vs NAV showed +68.40%. Now: the stated benchmark and the expense ratio show; a premium beyond the limit waits for the team's check (Console),
// then shows with the team's note; the check can be withdrawn.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Glance, TrackingSection } from "./Tracking";
import { PremiumCheck, RULE_LABEL, type FundCheckRow } from "../components/admin/FundChecks";
import type { EtfDetail, EtfTracking } from "../lib/etf";

const sent: [string, string, unknown][] = [];
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiSend: async (method: string, path: string, body?: unknown) => { sent.push([method, path, body]); return {}; } }));
afterEach(() => { cleanup(); sent.length = 0; });

const WHY = "Its stated benchmark is the NYSE FANG+ TRI. We do not carry that index's daily levels, so how closely the ETF follows it is not worked out here, and it is not compared with others.";
const T: EtfTracking = { symbol: "MAFANG", disclaimer: "", index: null, why: WHY, stated: { value: "NYSE FANG+ TRI", asOf: "2026-12-10", source: "AMFI fund performance" },
  terPct: 0.66, ter: { value: "0.66%", asOf: "2026-11-30", source: "AMFI TER file" } };
const D = (nav: EtfDetail["nav"]) => ({ symbol: "MAFANG", name: "Mirae Asset NYSE FANG+ ETF", avgTurnover: 1.2e8, nav, headline: [] }) as unknown as EtfDetail;
const HELD = "The exchange price and the NAV are more than 10% apart, so this figure is held back until our team has checked it against the fund house's notices.";

describe("the ETF page of an ETF on an index we do not carry", () => {
  it("Tracks shows the stated benchmark and the expense ratio shows, from the API", () => {
    render(<MemoryRouter><Glance d={D({ value: 151.0855, date: "2026-12-11", premium: null, premiumWhy: HELD, held: true, source: "AMFI" })} t={T} /></MemoryRouter>);
    const cells = screen.getAllByRole("listitem").map((c) => c.textContent ?? "");
    expect(cells[0]).toContain("NYSE FANG+ TRI"); expect(cells[0]).toContain("its stated benchmark"); expect(cells[0]).not.toContain("index not told");
    expect(cells[1]).toContain("0.66%"); expect(cells[1]).toContain("a year · AMFI");
    expect(cells[2]).toContain("held until our team checks it"); expect(cells[2]).not.toContain("68");
    expect(document.body.innerHTML).toContain("more than 10% apart");                     // the dash says why
  });
  it("a checked premium shows with the team's note", () => {
    render(<MemoryRouter><Glance d={D({ value: 151.0855, date: "2026-12-11", premium: 61.14, premiumWhy: null, checked: "Checked by our team on 12 Dec 2026: overseas limit.", source: "AMFI" })} t={T} /></MemoryRouter>);
    const c = screen.getAllByRole("listitem")[2].textContent ?? "";
    expect(c).toContain("+61.14%"); expect(c).toContain("checked by our team");
  });
  it("the tracking part says why it is not worked out", () => {
    render(<MemoryRouter><TrackingSection d={D(null)} t={T} loading={false} /></MemoryRouter>);
    expect(screen.getByText(WHY)).toBeTruthy();
  });
});

describe("Console: the team checks a held premium", () => {
  const row: FundCheckRow = { kind: "etf", key: "MAFANG", figure: "premium", rule: "review", name: "Mirae Asset NYSE FANG+ ETF", house: "Mirae Asset", source: "s",
    sourceValue: "limit ±10%", siteValue: "+61.14%", sourceDate: null, siteDate: null, daysStale: null, note: null, firstSeen: null, link: "/etfs/MAFANG" };
  const show = (r: FundCheckRow) => render(<QueryClientProvider client={new QueryClient()}><PremiumCheck row={r} /></QueryClientProvider>);
  it("marks it as checked with a note of at least 10 characters", async () => {
    show(row);
    fireEvent.click(screen.getByRole("button", { name: "Mark as checked" }));
    const save = screen.getByRole("button", { name: "Save the check" }) as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText(/What was checked/), { target: { value: "too short" } });
    expect(save.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/What was checked/), { target: { value: "  Fund house paused new units: overseas limit. " } });
    expect(save.disabled).toBe(false);
    fireEvent.click(save);
    await waitFor(() => expect(sent).toEqual([["POST", "/api/admin/fund-checks/premium/MAFANG", { note: "Fund house paused new units: overseas limit." }]]));
  });
  it("withdraws a check, and other rules have no button", async () => {
    show({ ...row, rule: "checked" });
    fireEvent.click(screen.getByRole("button", { name: "Withdraw the check" }));
    await waitFor(() => expect(sent).toEqual([["DELETE", "/api/admin/fund-checks/premium/MAFANG", undefined]]));
    cleanup();
    show({ ...row, rule: "stale" });
    expect(screen.queryByRole("button")).toBeNull();
    expect(RULE_LABEL.checked).toBe("Checked, shown with a note");
  });
});
