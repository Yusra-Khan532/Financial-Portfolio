// @vitest-environment jsdom
// Task #804 (FinLit AI D5): the research reports page builds a report, shows its audit line and keeps the member's reports.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ResearchReports, auditLine, symbolsOf } from "./ResearchReports";

const api = vi.hoisted(() => ({ sent: [] as unknown[][], fail: false }));
const REPORT = { id: 7, title: "Reliance Industries Ltd: research report", kind: "company", text: "1. Overview\n- P/E: 41.36x (TTM)\n- Revenue: ₹1,92,113 Cr (Q2 FY27) [Results filing, 2026-10-17, p.3](https://nsearchives.nseindia.com/corporate/RIL_Q2.pdf#page=3)\n\n2. Quarterly results\n| Period | Q2 FY27 |\n|---|---|\n| Revenue (₹ Cr) | 1,92,113 |", sources: ["get_company_card"], missing: [],
  audit: { figures: 1, found: 1, cut: 0, advice: 0 }, disclaimer: "Information only, not investment advice.", builtWith: "FinLit's data, no outside model" };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: async (p: string) => (p === "/api/research" ? { reports: [{ id: 7, title: REPORT.title, builtAt: "2026-12-18T09:00:00" }] } : REPORT),
  apiSend: async (...a: unknown[]) => { api.sent.push(a); if (api.fail) throw new Error("x"); return REPORT; } }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: { id: "u1" } }) }));
afterEach(() => { cleanup(); api.sent = []; api.fail = false; });
const view = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><ResearchReports /></MemoryRouter></QueryClientProvider>);

describe("research reports (task #804)", () => {
  it("reads the symbols and says how many figures were traced", () => {
    expect(symbolsOf("tcs, infy  wipro,tcs")).toEqual(["TCS", "INFY", "WIPRO"]);
    expect(auditLine({ figures: 49, found: 49, cut: 0, advice: 0 })).toBe("49 of 49 figures traced to the FinLit data this report read");
    expect(auditLine({ figures: 10, found: 9, cut: 1, advice: 0 })).toContain("1 line left out (figure not found)");
  });

  it("builds a company report and shows it with its audit line and disclaimer; a failure offers Try again", async () => {
    view();
    fireEvent.change(screen.getByLabelText("NSE symbol"), { target: { value: "reliance" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Build the report" })); });
    expect(api.sent[0]).toEqual(["POST", "/api/research", { kind: "company", symbols: ["RELIANCE"] }]);
    expect(await screen.findByRole("article", { name: REPORT.title })).toBeTruthy();
    expect(screen.getByText(/1 of 1 figures traced/)).toBeTruthy();
    // the owner's check (21 Dec 2026): numbered sections are drawn as headings, never raw "##" or "1." text
    const art = screen.getByRole("article", { name: REPORT.title });
    expect(art.textContent).not.toContain("##");
    expect(art.textContent).toContain("Overview");
    expect(art.textContent).toContain("Quarterly results");
    expect(art.querySelector("table")).toBeTruthy();
    const src = art.querySelector('a[href="https://nsearchives.nseindia.com/corporate/RIL_Q2.pdf#page=3"]');
    expect(src).toBeTruthy();                                    // P4: a figure's filing source opens at its page
    expect(screen.getByText(/not investment advice/)).toBeTruthy();
    api.fail = true;
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Build the report" })); });
    expect(await screen.findByRole("button", { name: "Try again" })).toBeTruthy();
  });

  it("a comparison needs 2 to 4 symbols; an industry is chosen from the list", async () => {
    view();
    fireEvent.click(screen.getByRole("radio", { name: "Compare companies" }));
    fireEvent.change(screen.getByLabelText("2 to 4 NSE symbols"), { target: { value: "TCS" } });
    expect((screen.getByRole("button", { name: "Build the report" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: "An industry" }));
    fireEvent.change(screen.getByLabelText("Industry"), { target: { value: "cement" } });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Build the report" })); });
    expect(api.sent[0]).toEqual(["POST", "/api/research", { kind: "industry", industry: "cement" }]);
  });
});
