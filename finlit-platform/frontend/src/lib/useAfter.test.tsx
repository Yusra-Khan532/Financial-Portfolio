// @vitest-environment jsdom
// Task #660 (A1b, 03-6): the Equity portfolio asked for Discover's board (0.9 MB, 2 to 7 s) at the same moment as its own boxes; now it waits for them.
import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useAfter } from "./useAfter";

afterEach(() => vi.useRealTimers());
describe("useAfter", () => {
  it("stays off while the page's own boxes load and turns on when they settle (the board used to be asked at once)", () => {
    vi.useFakeTimers();
    const { result, rerender } = renderHook(({ busy }) => useAfter(busy, 8000), { initialProps: { busy: true } });
    expect(result.current).toBe(false);
    act(() => { vi.advanceTimersByTime(3000); });
    expect(result.current).toBe(false);
    rerender({ busy: false });
    expect(result.current).toBe(true);
    rerender({ busy: true });                       // a later refetch does not take it back
    expect(result.current).toBe(true);
  });
  it("turns on after the time limit even if a box never settles", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useAfter(true, 8000));
    act(() => { vi.advanceTimersByTime(7999); });
    expect(result.current).toBe(false);
    act(() => { vi.advanceTimersByTime(1); });
    expect(result.current).toBe(true);
  });
});
