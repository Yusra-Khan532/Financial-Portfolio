import { describe, expect, it, vi } from "vitest";
import { dropFreshMark, freshReload } from "./freshReload";

const at = (pathname: string, search = "", hash = "") => ({ pathname, search, hash, reload: vi.fn(), replace: vi.fn() });

describe("freshReload (task #673)", () => {
  it("asks for the same page with a mark, so a kept copy is never the answer", () => {
    const loc = at("/stocks/TCS", "", "#peers"); freshReload(loc as unknown as Location);
    expect(loc.replace).toHaveBeenCalledTimes(1); expect(loc.replace.mock.calls[0][0]).toMatch(/^\/stocks\/TCS\?_fresh=[a-z0-9]+#peers$/); expect(loc.reload).not.toHaveBeenCalled();
  });
  it("reloads an address that has a query as it is", () => {
    const loc = at("/screener", "?pe=10"); freshReload(loc as unknown as Location);
    expect(loc.reload).toHaveBeenCalledTimes(1); expect(loc.replace).not.toHaveBeenCalled();
  });
  it("takes the mark off again, and touches no other address", () => {
    const hist = { state: { a: 1 }, replaceState: vi.fn() };
    dropFreshMark(at("/stocks/TCS", "?_fresh=abc1", "#peers") as unknown as Location, hist as unknown as History);
    expect(hist.replaceState).toHaveBeenCalledWith({ a: 1 }, "", "/stocks/TCS#peers");
    hist.replaceState.mockClear();
    for (const q of ["", "?pe=10", "?_fresh=a&pe=1", "?x_fresh=a"]) dropFreshMark(at("/x", q) as unknown as Location, hist as unknown as History);
    expect(hist.replaceState).not.toHaveBeenCalled();
  });
});
