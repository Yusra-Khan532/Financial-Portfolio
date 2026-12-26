// @vitest-environment jsdom
// Task #932: an old symbol opened inside the site (a saved list) is answered with the current company's report; the address follows it, once.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("../lib/auth", () => ({ useAuth: () => ({ showcase: [], user: null }) }));
const summary = vi.fn();
vi.mock("../lib/api", async (real) => ({ ...(await real<typeof import("../lib/api")>()), useSummary: (s: string) => summary(s) }));
vi.mock("../lib/liveQuote", async (real) => ({ ...(await real<object>()), useWithLatest: () => undefined }));
import { StockPage } from "./StockPage";

function Where() { const l = useLocation(); return <output>{l.pathname + l.search + l.hash}</output>; }
const open = async (at: string) => {
  vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 404 })));
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[at]}><Where /><Routes><Route path="/stocks/:symbol" element={<StockPage />} /></Routes></MemoryRouter></QueryClientProvider>);
  await act(async () => {});
  return screen.getByRole("status").textContent;
};
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("goes to the current symbol and keeps the rest of the address", async () => {
  summary.mockReturnValue({ data: { meta: { symbol: "NEW&CO", formerly: ["OLDCO"] }, profile: { name: "Made Up Ltd" } } });
  expect(await open("/stocks/oldco?tab=peers#ratios")).toBe("/stocks/NEW%26CO?tab=peers#ratios");
});
it("stays where it is for every other company", async () => {
  summary.mockReturnValue({ data: { meta: { symbol: "TCS" }, profile: { name: "Made Up Ltd" } } });
  expect(await open("/stocks/TCS?tab=peers")).toBe("/stocks/TCS?tab=peers");
});
