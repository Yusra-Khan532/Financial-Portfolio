// @vitest-environment jsdom
// Task #631 SS1: the status page said "Everything is up", with a green "Up" on every row, while News and filings had passed 87% of its last 100
// checks. A service that answers now but passed fewer than 99% of its recent checks is "Degraded", and the headline says so.
import { describe, it, expect, vi, afterEach } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { healthTone, healthWord, isDegraded } from "../lib/monitorText";

vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => null }));
const body = vi.hoisted(() => ({ value: null as unknown }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => body.value }));
import { headline, StatusPage, type PublicStatus } from "./Status";

const at = "2026-12-10T18:13:35Z";
const st = (rows: [string, boolean | null, number | null][], allUp: boolean, note: string | null = null): PublicStatus =>
  ({ checks: rows.map(([name, up, goodPct]) => ({ name, up, goodPct, checks: 100, checkedAt: at })), allUp, note, asOf: at });
const show = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><StatusPage /></QueryClientProvider>);

describe("Status page: Degraded below 99% good checks (task #631 SS1)", () => {
  afterEach(cleanup);
  it("names a check's state from whether it answers and its recent record", () => {
    expect(healthWord(true, 87, 100)).toBe("Degraded");
    expect(healthTone(true, 87, 100)).toBe("gold");
    expect(healthWord(true, 99, 100)).toBe("Up");
    expect(healthWord(true, 100, 100)).toBe("Up");
    expect(healthWord(false, 87, 100)).toBe("Down");          // down now is Down, whatever the record
    expect(healthWord(true, null, 0)).toBe("Up");             // no record yet: nothing to call degraded
    expect(isDegraded(null, 50, 100)).toBe(false);
  });
  it("the headline is 'Everything is up' only when every service is up with a clean record", () => {
    expect(headline(st([["News and filings", true, 87], ["Home page", true, 100]], true))).toBe("Some services are degraded");
    expect(headline(st([["News and filings", true, 99.5], ["Home page", true, 100]], true))).toBe("Everything is up");
    expect(headline(st([["News and filings", false, 84], ["Home page", true, 83]], false))).toBe("Something is down");
    expect(headline(st([], false, "The checker is not reachable."))).toBe("Status not available right now");
  });
  it("shows Degraded on the row and says what it means", async () => {
    body.value = st([["News and filings", true, 87], ["Home page", true, 100]], true);
    show();
    expect(await screen.findByText("Some services are degraded")).toBeTruthy();
    expect(screen.getByText("Degraded").className).toContain("ui-chip--gold");
    expect(screen.getByText("Up")).toBeTruthy();
    expect(screen.getByText(/fewer than 99% of its recent checks were good/)).toBeTruthy();
    expect(screen.queryByText("Everything is up")).toBeNull();
  });
});
