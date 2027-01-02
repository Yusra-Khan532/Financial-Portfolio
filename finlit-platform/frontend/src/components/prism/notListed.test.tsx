// @vitest-environment jsdom
// 25 Dec 2026: who sees what is counted but not listed. Made-up names on purpose: the real ones are never written in a file the browser loads.
import { render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PrismReport } from "../../lib/prism";
import { NotListed } from "./pzr/NotListed";

let auth: { isAdmin: boolean; seesAll: boolean } | null = null;
vi.mock("../../lib/auth", () => ({ useAuthMaybe: () => auth }));

const PRIVATE = {
  id: "a", group: "G", figures: [], warnings: ["a line of the loader's record"],
  parts: [{ key: "quality", rows: [{ label: "Made-up measure", value: "2.41x", reading: "Very strong", readingKey: "very_strong", status: "Company figure", note: "A made-up note." }] }],
  shortTerm: { available: 3, required: 3, note: null, rows: [{ label: "Made-up signal", reading: "Adverse", way: "adverse", detail: "At -2.0" }], settings: [{ label: "A listed signal", reading: "Neutral", way: "neutral", detail: "Setting 9 / 20" }] },
};
const report = { id: "a".repeat(32), company: { symbol: "TCS" } } as unknown as PrismReport;
const show = (at: { part: string } | { horizon: "shortTerm" | "longTerm" }) =>
  render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><NotListed report={report} at={at} note="They count in this score." /></QueryClientProvider>);
const answer = (status: number, body: unknown) => vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));

afterEach(() => { vi.unstubAllGlobals(); auth = null; });

describe("measures that are counted but not listed", () => {
  it("a visitor, a member and an administrator previewing a plan get two empty rows, and nothing is asked for", () => {
    const fetch = answer(200, PRIVATE);
    vi.stubGlobal("fetch", fetch);
    for (const who of [null, { isAdmin: false, seesAll: false }, { isAdmin: true, seesAll: false }, { isAdmin: false, seesAll: true }]) {
      auth = who;
      const { container, unmount } = show({ part: "quality" });
      expect(container.querySelectorAll(".pzr-lock-b > span")).toHaveLength(2);
      expect(container.querySelector(".pzr-lock-b")!.textContent).toBe("");
      expect(container.querySelector(".pzr-adm")).toBeNull();
      unmount();
    }
    expect(fetch).not.toHaveBeenCalled();
  });
  it("an administrator who sees everything gets the rows from the administrators' own answer; paper keeps the empty rows", async () => {
    auth = { isAdmin: true, seesAll: true };
    vi.stubGlobal("fetch", answer(200, PRIVATE));
    const { container } = show({ part: "quality" });
    expect(await screen.findByText("Made-up measure")).toBeTruthy();
    expect(screen.getByText("Administrators only")).toBeTruthy();
    expect(screen.getByText("2.41×")).toBeTruthy();
    expect(container.querySelector(".pzr-adm")!.classList.contains("pzr-noprint")).toBe(true);
    expect(container.querySelector(".pzr-adm-print .pzr-lock-b")).toBeTruthy();
  });
  it("the signals come with the settings behind the listed ones", async () => {
    auth = { isAdmin: true, seesAll: true };
    vi.stubGlobal("fetch", answer(200, PRIVATE));
    show({ horizon: "shortTerm" });
    expect(await screen.findByText("Made-up signal")).toBeTruthy();
    expect(screen.getByText("At −2.0")).toBeTruthy();
    expect(screen.getByText(/3 of 3 signals worked out/)).toBeTruthy();
    expect(screen.getByText("Setting 9 / 20")).toBeTruthy();
  });
  it("when the answer cannot be loaded, the administrator is told and the page stays whole", async () => {
    auth = { isAdmin: true, seesAll: true };
    vi.stubGlobal("fetch", answer(404, { detail: "Not Found" }));
    const { container } = show({ part: "quality" });
    await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/could not be loaded/), { timeout: 4000 });
    expect(container.querySelectorAll(".pzr-lock-b > span")).toHaveLength(2);
  });
});
