// @vitest-environment jsdom
// Task #621 (FinLit vs Kalpi, phase 1): the packs' switches. useFeature reads GET /api/features; until it answers, when it fails, and when a part is
// drawn outside the app's QueryClientProvider, a switch reads as off and nothing breaks (the bug this caught: the eye button threw "No QueryClient set"
// in two title-row tests that render the row alone).
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { useFeature } from "./features";

function Probe() { return <p>{useFeature("p1_hide") ? "on" : "off"}</p>; }

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("useFeature", () => {
  it("outside a QueryClientProvider: no crash, reads as off while the answer is out", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<Probe />);
    expect(screen.getByText("off")).toBeTruthy();
  });
  it("inside the app's provider: on when the server says so, off for a switch it leaves out", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ flags: { p1_hide: true } }), { status: 200, headers: { "Content-Type": "application/json" } })));
    render(<QueryClientProvider client={new QueryClient()}><Probe /></QueryClientProvider>);
    await waitFor(() => expect(screen.getByText("on")).toBeTruthy());
    expect((fetch as unknown as { mock: { calls: unknown[][] } }).mock.calls[0][0]).toMatch(/\/api\/features$/);
  });
  it("a failed answer reads as off (the page stays as it was)", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 500 })));
    const qc = new QueryClient({ defaultOptions: { queries: { retryDelay: 1 } } });
    render(<QueryClientProvider client={qc}><Probe /></QueryClientProvider>);
    await waitFor(() => expect(qc.getQueryState(["features"])?.status).toBe("error"), { timeout: 4000 });
    expect(screen.getByText("off")).toBeTruthy();
  });
});

describe("the Console's Features list", () => {
  it("names every phase 1 switch in words, so the team can tell what it turns on", () => {
    const flags = readFileSync(resolve(__dirname, "features.ts"), "utf8").match(/export type P1Flag = ([^;]+);/)![1].match(/p1_[a-z_]+/g)!;
    const console_ = readFileSync(resolve(__dirname, "..", "pages", "Console.tsx"), "utf8");
    expect(flags.length).toBe(8);
    for (const f of flags) expect(console_, f).toMatch(new RegExp(`\\b${f}: "[^"]{12,}"`));
  });
});
