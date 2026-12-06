// @vitest-environment jsdom
// Task #542 (R1, found by the live scan of every public table): the Gold-locked Sectors pages show an example table behind the lock card; its
// Industry column is a name column, so it reads from the left, header and rows (fp-l), and the three figure columns stay as they are.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SectorAccess } from "../../lib/sectorAccess";
import { UIProvider } from "../../lib/ui";
import { SectorGoldOnly } from "./SectorGoldOnly";

vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()),
  useAuth: () => ({ ready: true, user: null, plan: "basic", limits: {}, isAdmin: false, seesAll: false, showcase: [], prismReportsPerDay: null, refresh: async () => {}, signOut: async () => {} }) }));
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);

describe("SectorGoldOnly locked example", () => {
  it("the Industry column reads from the left, header and every row (fp-l); the figure columns do not", () => {
    const { container } = render(
      <MemoryRouter>
        <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><UIProvider>
          <SectorAccess.Provider value={false}>
            <SectorGoldOnly title="Sector Pulse" description="Every industry and sector."><p>open page</p></SectorGoldOnly>
          </SectorAccess.Provider>
        </UIProvider></QueryClientProvider>
      </MemoryRouter>,
    );
    expect(container.textContent).not.toContain("open page");
    const t = container.querySelector('[data-testid="sector-locked"] table') as HTMLTableElement;
    const heads = [...t.querySelectorAll("thead th")];
    expect(heads.map((h) => h.textContent)).toEqual(["Industry", "Reading", "Stocks rising", "Stocks"]);
    expect(heads.map((h) => h.classList.contains("fp-l"))).toEqual([true, false, false, false]);
    const names = [...t.querySelectorAll("tbody th[scope=row]")];
    expect(names.length).toBe(4);
    expect(names.every((th) => th.classList.contains("fp-l"))).toBe(true);
  });
});
