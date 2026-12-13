// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useAddressSync } from "./useAddressSync";

// Task #683: a tool page never rewrites its own address as it loads (Bing listed /sip-calculator as "a redirect" on 13 Dec 2026).
describe("useAddressSync", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("leaves the address alone while nothing has changed, plain or shared", () => {
    for (const opened of ["", "a=1&b=2"]) {
      const set = vi.fn();
      const { rerender } = renderHook(({ q }) => useAddressSync(q, set, 250), { initialProps: { q: opened } });
      rerender({ q: opened });
      act(() => { vi.advanceTimersByTime(1000); });
      expect(set).not.toHaveBeenCalled();
    }
  });

  it("writes the address once the visitor changes something, and keeps it in step after that, even back to the start", () => {
    const set = vi.fn();
    const { rerender } = renderHook(({ q }) => useAddressSync(q, set, 250), { initialProps: { q: "" } });
    rerender({ q: "amount=5000" });
    act(() => { vi.advanceTimersByTime(249); });
    expect(set).not.toHaveBeenCalled();
    act(() => { vi.advanceTimersByTime(1); });
    expect(set).toHaveBeenCalledTimes(1);
    expect(set.mock.calls[0][0].toString()).toBe("amount=5000");
    expect(set.mock.calls[0][1]).toEqual({ replace: true });
    rerender({ q: "" });
    act(() => { vi.advanceTimersByTime(250); });
    expect(set).toHaveBeenCalledTimes(2);
    expect(set.mock.calls[1][0].toString()).toBe("");
  });

  it("writes only the last of quick changes", () => {
    const set = vi.fn();
    const { rerender } = renderHook(({ q }) => useAddressSync(q, set, 300), { initialProps: { q: "" } });
    rerender({ q: "a=1" }); act(() => { vi.advanceTimersByTime(100); });
    rerender({ q: "a=12" }); act(() => { vi.advanceTimersByTime(100); });
    rerender({ q: "a=123" }); act(() => { vi.advanceTimersByTime(300); });
    expect(set).toHaveBeenCalledTimes(1);
    expect(set.mock.calls[0][0].toString()).toBe("a=123");
  });
});
