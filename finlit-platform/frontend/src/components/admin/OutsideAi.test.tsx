// @vitest-environment jsdom
// Console > FinLit AI > Outside AI by feature (task #780, plan F0).
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { money, OutsideAiCard, type OutsideAi } from "./OutsideAi";

const data: OutsideAi = { today: "2026-12-18", totalUsd: { today: 0.5, week: 3, month: 12 }, note: "FinLit AI's own answers are counted elsewhere.",
  features: [{ feature: "doc-articles", label: "Filing articles", providers: ["claude"], models: ["claude-haiku-4-5"], today: { calls: 40, costUsd: 0.4 },
    week: { calls: 280, costUsd: 2.8, failed: 3 }, month: { calls: 1200, costUsd: 11, inputTokens: 2400000, outputTokens: 300000, secondsPerCall: 6.2 }, updatedAt: null }] };
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async () => data }));
afterEach(cleanup);

describe("Outside AI by feature", () => {
  it("shows each feature's calls, failures and cost", async () => {
    render(<QueryClientProvider client={new QueryClient()}><OutsideAiCard /></QueryClientProvider>);
    const row = (await screen.findByText("Filing articles")).closest("tr")!;
    expect(row.textContent).toContain("40 calls");
    expect(row.querySelector(".oai-fail")!.textContent).toContain("3 failed");
    expect(row.textContent).toContain("24,00,000 in");
    expect(row.textContent).toContain("6.2 s a call");
  });
  it("writes money in rupees with the dollars", () => {
    expect(money(0.1234)).toMatch(/^₹.* \(\$0\.1234\)$/);
    expect(money(12)).toMatch(/\(\$12\.00\)$/);
  });
});
