// @vitest-environment jsdom
// Task #660 part R, Markets today (/markets): 20-i1 (the shared i on India VIX), 20-i2 (on FII & DII), 20-i3 (on the index tiles' day range) and 20-1 /
// 20-ph1 (an index name is never cut with "…": it wraps; the exchanges' capitals are written the one way, "Nifty Midcap 100").
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { InfoProvider } from "../components/Info";

const item = (code: string, name: string, close: number) => ({ code, name, close, changePct: 0.2, high: close * 1.01, low: close * 0.99, date: "2026-12-04" });
vi.mock("../lib/sectors", async (orig) => ({ ...(await orig<typeof import("../lib/sectors")>()), useSectorsOpen: () => false, useSectorBoard: () => ({ isLoading: false, data: null }) }));
vi.mock("../lib/indices", async (orig) => ({ ...(await orig<typeof import("../lib/indices")>()), useIndices: () => ({ data: { asOf: "2026-12-04", marketOpen: false, key: ["NIF50", "NIFMID100", "NIFSMCP100", "INDVIX"],
  items: [item("NIF50", "NIFTY 50", 25698.9), item("NIFMID100", "NIFTY MIDCAP 100", 59000), item("NIFSMCP100", "NIFTY Smallcap 100", 18000), item("INDVIX", "INDIA VIX", 11.2)] }, isLoading: false, isError: false }) }));
vi.mock("../lib/markets", () => ({ useLevels: () => ({ data: { rows: [] }, isLoading: false }) }));
vi.mock("../lib/flows", () => ({ useFlows: () => ({ isLoading: false, data: null }) }));
vi.mock("../lib/ipo", () => ({ useIpos: () => ({ isLoading: false, data: [] }) }));
vi.mock("../lib/resultsCalendar", () => ({ useResultsCalendar: () => ({ isLoading: false, data: { days: [] } }) }));
vi.mock("../lib/feed", () => ({ useFeed: () => ({ isLoading: false, data: [] }) }));
import { MarketsToday } from "./MarketsToday";

const css = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
beforeEach(() => { vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ rows: [] }), { status: 200, headers: { "content-type": "application/json" } }))); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const draw = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/markets"]}><InfoProvider><MarketsToday /></InfoProvider></MemoryRouter></QueryClientProvider>);
const tip = (name: string) => { fireEvent.click(screen.getByRole("button", { name })); return screen.getByRole("tooltip").textContent; };

describe("task #660 R: Markets today", () => {
  it("20-i1, 20-i3: India VIX and the tiles' day range each carry the shared i with the row's words", () => {
    draw();
    const vix = within(screen.getByRole("list", { name: "Indices" })).getAllByRole("listitem").find((x) => x.textContent!.startsWith("India VIX"))!;
    expect(vix.querySelector("button.info")).not.toBeNull();
    expect(tip("What is India VIX?")).toContain("India's fear gauge: expected Nifty swing over the next 30 days.");
    expect(tip("What is the index tile range bar?")).toContain("Where the index sits between its low and high for the period shown.");
  });
  it("20-i2: the FII & DII block carries the shared i", () => {
    draw();
    const h = screen.getByRole("heading", { name: /^Money in and out/ });
    expect(within(h).getByRole("button", { name: "What is FII & DII?" })).toBeTruthy();
    expect(tip("What is FII & DII?")).toContain("Foreign and Indian institutional buying/selling in the cash market.");
  });
  it("20-1: index names are written one way and wrap rather than end in an ellipsis", () => {
    draw();
    const names = [...document.querySelectorAll(".mkt-ix small")].map((s) => s.textContent);
    expect(names).toEqual(["Nifty Midcap 100", "Nifty Smallcap 100", "India VIXi"]);
    const rule = css("styles/markets-today.css").match(/\.mkt-ix small \{[^}]*\}/)![0];
    expect(rule).not.toMatch(/text-overflow: ellipsis/);
    expect(rule).toMatch(/white-space: normal/);
  });
});
