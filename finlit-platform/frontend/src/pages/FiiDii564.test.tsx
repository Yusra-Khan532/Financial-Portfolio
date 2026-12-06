// Task #564: every FII/DII total says which source it adds up (NSE provisional or NSDL), that it is the cash market only, and its dates; a month
// that mixes the two says it matches neither publisher's own figure. The day table and the CSV name the source of each day.
import { describe, expect, it } from "vitest";
import { basisShort, monthSources, toCsv } from "../lib/flowsMath";
import type { Basis, Flows, FlowDay } from "../lib/flows";

const b = (fii: Basis["fii"]["sessions"], dii: Basis["dii"]["sessions"] = {}): Basis => ({ from: null, to: null, market: "cash", fii: { sessions: fii, text: "t" }, dii: { sessions: dii, text: "t" } });

describe("source and basis of flow totals (#564)", () => {
  it("names one source plainly and lists each source of a mixed total with its sessions", () => {
    expect(basisShort(b({ nse: 20 }).fii)).toBe("NSE provisional");
    expect(basisShort(b({ nsdl: 21 }).fii)).toBe("NSDL");
    expect(basisShort(b({ nse: 19, nsdl: 1 }).fii)).toBe("Mixed: NSE provisional 19, NSDL 1");
    expect(basisShort(b({}).fii)).toBeNull();
    expect(basisShort(undefined)).toBeNull();
  });

  it("runs months of one source together and keeps a mixed month on its own", () => {
    const monthly: Flows["monthly"] = [
      { m: "2026-08", fii: 1, dii: 1, days: 20, basis: b({ nsdl: 20 }, { nsdl: 20 }) },
      { m: "2026-09", fii: 1, dii: 1, days: 21, basis: b({ nsdl: 21 }, { nsdl: 21 }) },
      { m: "2026-10", fii: 1, dii: 1, days: 17, basis: b({ nsdl: 16, nse: 1 }, { nsdl: 17 }) },
      { m: "2026-11", fii: 1, dii: 1, days: 20, basis: b({ nse: 20 }, { nse: 20 }) },
      { m: "2026-12", fii: 1, dii: 1, days: 4, basis: b({ nse: 4 }, { nse: 4 }) },
      { m: "2026-07", fii: 1, dii: null, days: 23 },                       // an older payload without a basis is skipped, not guessed
    ];
    expect(monthSources(monthly, "fii")).toEqual([
      { from: "2026-08", to: "2026-09", label: "NSDL", mixed: false },
      { from: "2026-10", to: "2026-10", label: "Mixed: NSE provisional 1, NSDL 16", mixed: true },
      { from: "2026-11", to: "2026-12", label: "NSE provisional", mixed: false },
    ]);
    expect(monthSources(monthly, "dii").map((x) => x.label)).toEqual(["NSDL", "NSE provisional"]);
  });

  it("puts the source of each figure in the CSV", () => {
    const d: FlowDay = { d: "2026-11-30", fii: { buy: 10, sell: 4, net: 6, src: "nse" }, dii: { buy: 3, sell: 5, net: -2, src: "nsdl" } };
    const [head, line] = toCsv([d]).trim().split("\n");
    expect(head.endsWith(",FII source,DII source")).toBe(true);
    expect(line).toBe("2026-11-30,10,4,6,3,5,-2,4,NSE provisional,NSDL");
  });
});
