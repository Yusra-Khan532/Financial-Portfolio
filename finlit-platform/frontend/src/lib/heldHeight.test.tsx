// @vitest-environment jsdom
// Task #660 (M9): a dashboard section keeps its room while it loads on a phone.
import { cleanup, render } from "@testing-library/react";
import { useRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { FIRST, readHeights, startHeight, useHeldHeight } from "./heldHeight";

const Box = ({ on = true }) => { const r = useRef<HTMLElement>(null); useHeldHeight(r, "market", on); return <section ref={r} data-testid="s" />; };
const phone = (yes: boolean) => vi.stubGlobal("matchMedia", () => ({ matches: yes }));
beforeEach(() => { vi.useFakeTimers(); localStorage.clear(); });
afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); });

describe("M9: the dashboard does not jump while it loads", () => {
  it("starts with the measured height, then gives it up and remembers its own", () => {
    phone(true); const s = render(<Box />).getByTestId("s");
    expect(s.style.minHeight).toBe(`${FIRST.market}px`);
    Object.defineProperty(s, "offsetHeight", { value: 900 }); vi.advanceTimersByTime(6100);
    expect(s.style.minHeight).toBe(""); expect(readHeights()).toEqual({ market: 900 });
    cleanup(); expect(render(<Box />).getByTestId("s").style.minHeight).toBe("900px");
  });
  it("holds nothing on a wide screen or while folded", () => {
    phone(false); expect(render(<Box />).getByTestId("s").style.minHeight).toBe(""); cleanup();
    phone(true); expect(render(<Box on={false} />).getByTestId("s").style.minHeight).toBe("");
  });
  it("a stored figure that cannot be right is not used", () => {
    expect([startHeight("market", { market: 9e9 }), startHeight("market", { market: 700 }), startHeight("heat", {})]).toEqual([FIRST.market, 700, 0]);
    localStorage.setItem("finlit.dash.heights", "x{"); expect(readHeights()).toEqual({});
  });
});
