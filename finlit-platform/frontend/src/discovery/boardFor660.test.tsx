// @vitest-environment jsdom
// Task #660 (A1b, 01_WHY_STILL_OPEN "Equity portfolio: remove the /api/discovery/board call"): the Equity portfolio reads its themes from
// POST /api/discovery/board/mine (the board cut to the member's companies), never the whole board, and only once its own boxes have settled.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";

const calls = vi.hoisted(() => ({ get: [] as string[], send: [] as unknown[][] }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => { calls.get.push(p); return {}; }),
  apiSend: vi.fn(async (...a: unknown[]) => { calls.send.push(a); return { rows: [], themes: [], updated: null }; }) }));
import { useBoardFor, type Board } from "./model";
import { themeView } from "../portfolio/pack/EqThemes";

const wrap = ({ children }: { children: React.ReactNode }) => <QueryClientProvider client={new QueryClient()}>{children}</QueryClientProvider>;

describe("the Equity portfolio's themes read (task #660 A1b)", () => {
  it("posts the list, upper-cased, de-duplicated and sorted, in the body; never asks for the whole board", async () => {
    const { result } = renderHook(() => useBoardFor(["tcs", "INFY", "TCS"]), { wrapper: wrap });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(calls.send).toEqual([["POST", "/api/discovery/board/mine", { symbols: ["INFY", "TCS"] }]]);
    expect(calls.get).toEqual([]);
  });
  it("asks nothing while it is held back", async () => {
    calls.send = [];
    renderHook(() => useBoardFor(["TCS"], false), { wrapper: wrap });
    await new Promise((r) => setTimeout(r, 30));
    expect(calls.send).toEqual([]);
  });
  it("the Equity portfolio page uses it and no longer reads the whole board", () => {
    const src = readFileSync(resolve(__dirname, "../pages/Holdings.tsx"), "utf8");
    expect(src).toMatch(/useBoardFor\(themeSyms, useAfter\(ownBusy, BOARD_AFTER_MS\)\)/);
    expect(src).not.toMatch(/\buseBoard\(/);
    expect(src).not.toMatch(/["'`]\/api\/discovery\/board["'`]/);
  });
  it("Your themes reads the same from the cut answer as from the whole board (the server's cut, board_for())", () => {
    const row = (s: string, th: string, sec: string[] = [], st = "Operating") => ({ s, n: s + " Ltd", th, sec, st, tone: null, fc: 0, ev: {}, mac: null, ind: null, dd: null, pg: null, grp: null });
    const whole = { updated: "2026-12-12", companies: 6, read: 9, days: 90, efil: { order: [] }, thfil: {}, events: [], eventsTracked: [], caution: "", method: "",
      rows: [row("AAA", "AI & GenAI", ["Semiconductors"]), row("BBB", "AI & GenAI"), row("CCC", "Semiconductors", [], "Planned"), row("DDD", "Defence & Aerospace"),
        row("EEE", "Defence & Aerospace", ["AI & GenAI"]), row("FFF", "Semiconductors")],
      themes: [{ name: "AI & GenAI", short: "AI", n: 2, also: 1 }, { name: "Semiconductors", short: "Chips", n: 2, also: 1 }, { name: "Defence & Aerospace", short: "Defence", n: 2, also: 0 }] } as unknown as Board;
    const uni = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"].map((s, i) => ({ symbol: s, ret_3m: [4, -2, 9, 1, 6, -5][i], prism_lt: i % 2 ? "Uptrend" : "Downtrend" })) as never;
    const mine = ["AAA", "CCC", "ZZZ"];
    const main = new Set(whole.rows.filter((r) => mine.includes(r.s)).map((r) => r.th));
    const cut = { ...whole, efil: {}, thfil: {}, rows: whole.rows.filter((r) => mine.includes(r.s) || main.has(r.th)).map((r) => (mine.includes(r.s) ? r : { s: r.s, th: r.th, sec: [] })) } as unknown as Board;
    expect(cut.rows.length).toBe(4);                                     // DDD and EEE (another theme) are not sent
    expect(themeView(cut, uni, mine)).toEqual(themeView(whole, uni, mine));
  });
});
