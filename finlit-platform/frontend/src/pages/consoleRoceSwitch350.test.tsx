// @vitest-environment jsdom
// FinLit's own ROCE (migration 350): Console > Feature switches shows how far the rows are beside the roce_finlit switch, and why the server
// refuses it until they are ready; other switches carry no such line.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Features } from "./Console";

const api = vi.hoisted(() => ({ body: null as unknown }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => api.body, apiSend: async () => ({}) }));
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => {} }) }));
afterEach(() => { cleanup(); });

const flag = (name: string, enabled: boolean) => ({ name, enabled, updatedAt: "2026-12-27T03:00:00Z", updatedBy: null });
const show = () => render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><Features /></QueryClientProvider></MemoryRouter>);
const base = { on: false, counted: true, out: 12, needShare: 0.95, needCShare: 0.8, aboveCr: 1000 };

describe("the ROCE switch row", () => {
  it("says how far the rows are and why it can't be switched on yet", async () => {
    api.body = { features: [flag("roce_finlit", false), flag("ask_explain", false)],
      roceSwitch: { ...base, share: 0.6, cShare: 0.1, alertsBasis: false, allowed: false, reason: "FinLit's ROCE is held for 60.0% of companies above ₹1,000 Cr; 95% are needed." } };
    show();
    const line = await screen.findByTestId("roce-ready");
    expect(line.textContent).toContain("with FinLit's ROCE: 60.0% (needs 95.0%)");
    expect(line.textContent).toContain("on the last four quarters: 10.0% (needs 80.0%)");
    expect(line.textContent).toContain("alerts remember the basis: not yet");
    expect(line.textContent).toContain("95% are needed.");
    expect(screen.getAllByTestId("roce-ready")).toHaveLength(1);
  });
  it("says it is ready once the rows are", async () => {
    api.body = { features: [flag("roce_finlit", false)], roceSwitch: { ...base, share: 0.97, cShare: 0.85, alertsBasis: true, allowed: true, reason: null } };
    show();
    expect((await screen.findByTestId("roce-ready")).textContent).toContain("Ready to switch on.");
  });
  it("waits for the screener when this server has not loaded it", async () => {
    api.body = { features: [flag("roce_finlit", false)], roceSwitch: { on: false, counted: false } };
    show();
    expect(await screen.findByText(/shows once the screener has loaded/)).toBeTruthy();
  });
});
