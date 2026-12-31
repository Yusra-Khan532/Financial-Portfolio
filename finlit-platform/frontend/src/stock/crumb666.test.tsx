// @vitest-environment jsdom
// Task #666: the company's code in the breadcrumb waits, unseen, for the sector before it, but never for good.
import { onlineManager, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { CRUMB_WAIT_MS, CrumbEnd } from "./Hero";

let answer: (r: Response) => void = () => undefined;
const f = vi.fn(() => new Promise<Response>((done) => { answer = done; }));
beforeEach(() => { vi.useFakeTimers(); vi.stubGlobal("fetch", f); });
afterEach(() => { cleanup(); onlineManager.setOnline(true); vi.unstubAllGlobals(); vi.useRealTimers(); f.mockClear(); });
const show = () => render(<QueryClientProvider client={new QueryClient()}><CrumbEnd symbol="TCS" code="TCS" /></QueryClientProvider>);
const seen = () => screen.getByText("TCS").style.visibility !== "hidden";
const pass = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

it("shows with the sector, in its place", async () => {
  show();
  await pass(100);
  expect([f.mock.calls.length, seen()]).toEqual([1, false]);
  answer(new Response(JSON.stringify({ macro_sector: "Information Technology" }), { status: 200 }));
  await pass(10);
  expect([seen(), screen.getByText("TCS").parentElement!.textContent]).toEqual([true, "Information Technology›TCS"]);
});
it("a request that is held up: after 2 s, and the sector still comes when it can", async () => {
  show();
  await pass(CRUMB_WAIT_MS - 1);
  expect(seen()).toBe(false);
  await pass(1);
  expect(seen()).toBe(true);
  answer(new Response(JSON.stringify({ macro_sector: "Information Technology" }), { status: 200 }));
  await pass(10);
  expect(screen.getByText("Information Technology")).toBeTruthy();
});
it("a request that fails, and one that waits for a connection: at once", async () => {
  show();
  answer(new Response("{}", { status: 500 }));
  await pass(10);
  expect(seen()).toBe(true);
  cleanup(); f.mockClear();
  onlineManager.setOnline(false);
  show();
  await pass(10);
  expect([f.mock.calls.length, seen()]).toEqual([0, true]);
});
