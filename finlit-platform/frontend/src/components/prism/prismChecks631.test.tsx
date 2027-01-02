// @vitest-environment jsdom
// Task #631 P1: the Prism report showed every member "Data checks recorded while loading (5)", the data loader's own record (an internal diagnostic).
// Only an admin who sees everything gets it now; members and an admin previewing a plan do not.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PrismReport } from "../../lib/prism";

const who = vi.hoisted(() => ({ value: null as null | { isAdmin: boolean; seesAll: boolean } }));
vi.mock("../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../lib/auth")>()), useAuthMaybe: () => who.value }));
import { Notes } from "./pzr/Health";

afterEach(cleanup);
const WARNINGS = ["No model group matched the industry label; the manufacturing default was used only to compute the inputs."];
// 25 Dec 2026: the report itself no longer carries the record; it comes with the administrators' own answer
const report = { id: "a".repeat(32), rating: { status: "RATED" }, warnings: [] } as unknown as PrismReport;

describe("Prism report notes: the loader's checks are for admins only (task #631 P1)", () => {
  it("a member, a visitor or an admin previewing a plan does not see them", () => {
    for (const w of [null, { isAdmin: false, seesAll: false }, { isAdmin: true, seesAll: false }]) {
      who.value = w;
      const v = render(<Notes report={report} notes={["A review note"]} />);
      expect(screen.queryByText(/Data checks recorded while loading/)).toBeNull();
      expect(screen.queryByText(/manufacturing default/)).toBeNull();
      expect(screen.getByText("Review notes and how to read this report.")).toBeTruthy();
      expect(screen.getByText("A review note")).toBeTruthy();
      v.unmount();
    }
  });
  it("an admin who sees everything gets them from the administrators' own answer, marked as admins only", async () => {
    who.value = { isAdmin: true, seesAll: true };
    const fetch = vi.fn(async (_url: string) => new Response(JSON.stringify({ id: report.id, parts: [], group: null, figures: [], warnings: WARNINGS }), { headers: { "Content-Type": "application/json" } }));
    vi.stubGlobal("fetch", fetch);
    render(<QueryClientProvider client={new QueryClient()}><Notes report={report} notes={[]} /></QueryClientProvider>);
    expect(await screen.findByText(/Data checks recorded while loading \(admins only\)/)).toBeTruthy();
    expect(screen.getByText(/manufacturing default/)).toBeTruthy();
    expect(String(fetch.mock.calls[0][0])).toContain(`/api/prism/private?report=${report.id}`);
    vi.unstubAllGlobals();
  });
});
