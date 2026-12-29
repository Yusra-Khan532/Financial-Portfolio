// @vitest-environment jsdom
// 27 Dec 2026: a stored report's ratio group listed a ratio without a figure (Vodafone Idea: cash_conversion_cycle, taken out as over ten
// years of days), and "All ratios today" failed on it, so the whole ratios section showed its error box. The page now draws it.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { Ratios } from "../lib/api";
import { RatiosSection } from "./Sections3";
import IDEA from "./__fixtures__/idea-ratios-27dec2026.json";

vi.mock("../lib/auth", async (orig) => {
  const real = await orig<typeof import("../lib/auth")>();
  const auth = () => ({ user: null, planKey: "gold", isAdmin: false, ready: true, plan: "gold", limits: real.LIMITS.gold, seesAll: true, features: [], signOut: async () => undefined });
  return { ...real, useAuth: auth, useAuthMaybe: auth };
});
vi.mock("../lib/ui", async (orig) => {
  const ui = () => ({ theme: "light", toggleTheme: () => undefined, plan: "gold", setPlan: () => undefined, has: () => true, upgrade: () => undefined });
  return { ...(await orig<typeof import("../lib/ui")>()), useUI: ui, useUIMaybe: ui };
});
vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
afterEach(cleanup);

describe("All ratios today with a group listing a ratio without a figure", () => {
  it("Vodafone Idea's stored report (live, 27 Dec 2026) draws the section, every ratio that has a figure in its group", () => {
    const r = IDEA as unknown as Ratios;
    expect(r.groups.find((g) => g.id === "efficiency")!.keys).toContain("cash_conversion_cycle");   // the fault as stored
    expect(r.latest.cash_conversion_cycle).toBeUndefined();
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><RatiosSection r={r} /></MemoryRouter></QueryClientProvider>);
    fireEvent.click(screen.getByRole("tab", { name: /All ratios today/ }));
    const eff = [...document.querySelectorAll(".rg")].find((x) => x.textContent?.includes("Efficiency"));
    expect(eff).toBeTruthy();
    const shown = r.groups.find((g) => g.id === "efficiency")!.keys.filter((k) => r.latest[k]);
    expect(eff!.querySelectorAll(".mrow")).toHaveLength(shown.length);
  });
});
