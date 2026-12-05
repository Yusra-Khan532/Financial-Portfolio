// @vitest-environment jsdom
// Task #542 (M70): the screener said 5,852 companies and Company report 5,857. Both read one count now: the universe's `listed` (the screener's own,
// a company listed under its NSE symbol and its BSE code counted once), not the number of rows.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

const row = (symbol: string) => ({ symbol, name: symbol, price: 100, market_cap: 1000, change_pct: 1 });
vi.stubGlobal("fetch", vi.fn(async (url: string) => String(url).includes("/api/screener/universe")
  ? new Response(JSON.stringify({ rows: [row("AAA"), row("BBB"), row("500001")], as_of: null, prism: null, listed: 2 }))
  : new Response("{}")));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "basic", upgrade: vi.fn(), has: () => false }) }));
vi.mock("../lib/planScore", async (orig) => ({ ...(await orig<typeof import("../lib/planScore")>()), usePlanModel: () => null }));
afterEach(cleanup);

describe("Company report counts the companies the screener counts", () => {
  it("shows the universe's listed count, not its rows", async () => {
    const { Research } = await import("./Research");
    const { container, findAllByText } = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Research onSearch={() => undefined} /></MemoryRouter></QueryClientProvider>);
    await findAllByText("2");
    expect(container.textContent).toMatch(/for 2 listed Indian companies/);
    expect(container.textContent).not.toMatch(/3 listed Indian companies/);
  });
});
