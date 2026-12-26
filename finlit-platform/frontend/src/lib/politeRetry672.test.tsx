// @vitest-environment jsdom
// 23 Dec 2026 (task #672): ten calls were answered 503 with "Retry-After: 5" while the server was short of memory, and the page asked again after 1 to 1.5 s.
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { act, cleanup, render } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError, retryDelayMs, shouldRetry } from "./api";
import { LONGEST_WAIT_S, politeDelay } from "./retryRules";
import { useLearnEntity } from "../learn/learnApi";

const e = (status: number, retryAfter?: number) => new ApiError(status, { status: "busy", retryAfter });
beforeEach(() => { vi.useFakeTimers(); vi.spyOn(Math, "random").mockReturnValue(0.5); });
afterEach(() => { cleanup(); vi.useRealTimers(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

describe("when a refused call is asked again", () => {
  it("waits as long as the server says, up to 10 s, and up to a second more by chance", () => {
    expect([politeDelay(0, e(503, 5)), politeDelay(1, e(503, 5)), politeDelay(0, e(429, 10))]).toEqual([5500, 5500, 10500]);
    expect(retryDelayMs(0, e(503, 5))).toBe(5500);
  });
  it("a longer wait, no wait given, or another kind of answer: as before", () => {
    expect(LONGEST_WAIT_S).toBe(10);
    expect([politeDelay(0, e(503, 60)), politeDelay(1, e(500)), politeDelay(2, new TypeError("network")), politeDelay(0, e(202, 3))]).toEqual([1000, 2000, 4000, 1000]);
    expect([retryDelayMs(0, e(503, 60)), retryDelayMs(0, e(500)), retryDelayMs(0, e(202, 3)), retryDelayMs(0, e(429, 15))]).toEqual([1500, 1500, 1000, 15000]);
  });
  it("the number of tries is not changed", () => {
    expect([0, 1, 2].map((n) => shouldRetry(n, e(503, 5)))).toEqual([true, true, false]);
  });
  it("is the site's default, and a block is asked again once, after the server's wait, then never", async () => {
    expect(readFileSync(join(__dirname, "../main.tsx"), "utf8")).toMatch(/new QueryClient\(\{ defaultOptions: \{ queries: \{[^}]*retryDelay: politeDelay/);
    const ask = vi.fn(() => Promise.reject(e(503, 5)));
    const Block = () => { const q = useQuery({ queryKey: ["b"], queryFn: ask, retry: 1 }); return <p>{q.status}</p>; };
    const { container } = render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retryDelay: politeDelay } } })}><Block /></QueryClientProvider>);
    await act(() => vi.advanceTimersByTimeAsync(5400)); expect(ask).toHaveBeenCalledTimes(1);
    await act(() => vi.advanceTimersByTimeAsync(200)); expect(ask).toHaveBeenCalledTimes(2);
    await act(() => vi.advanceTimersByTimeAsync(120_000)); expect(ask).toHaveBeenCalledTimes(2); expect(container.textContent).toBe("error");
  });
});

describe("the link to a company's Learn doc", () => {
  const show = (...answers: Response[]) => {
    const f = vi.fn(() => Promise.resolve(answers.shift()!)); vi.stubGlobal("fetch", f);
    const Link = () => { const q = useLearnEntity({ symbol: "TCS" }); return <p>{q.status}:{JSON.stringify(q.data ?? null)}</p>; };
    const { container } = render(<QueryClientProvider client={new QueryClient()}><Link /></QueryClientProvider>);
    return { f, container };
  };
  const json = (status: number, body: unknown, headers: Record<string, string> = {}) => new Response(JSON.stringify(body), { status, headers });
  it("a busy server is asked once more after its wait", async () => {
    const { f, container } = show(json(503, { status: "busy" }, { "Retry-After": "5" }), json(200, { slug: "x" }));
    await act(() => vi.advanceTimersByTimeAsync(5000)); expect(f).toHaveBeenCalledTimes(1);
    await act(() => vi.advanceTimersByTimeAsync(1000)); expect(f).toHaveBeenCalledTimes(2); expect(container.textContent).toBe('success:{"slug":"x"}');
  });
  it("no doc (404) is an answer and is never asked again", async () => {
    const { f, container } = show(json(404, { detail: "none" }));
    await act(() => vi.advanceTimersByTimeAsync(60_000)); expect(f).toHaveBeenCalledTimes(1); expect(container.textContent).toBe("success:null");
  });
});
