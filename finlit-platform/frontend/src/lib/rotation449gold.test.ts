// Task #449, the Gold check of 29 Nov 2026: "Count by: Value" read 54% / 17% / 19% / 10% / 0.0% for a member whose shares have no quantities (names are kept
// as 1 share, not owned). Value now counts only a real quantity times a last close, says how many shares it counts, and is off with its reason when it can
// count none. The no-sector share is counted by its own value, or named as not known; never "0.0%".
import { describe, expect, it } from "vitest";
import type { RotationRow } from "./rotation";
import { valueBasis, valueNote, yourLead, yourParts } from "./rotation449";
import { allValued, forYou, yourLead as pulseLead, type HeldShare } from "./yourSectors";
import { sharesBody } from "./myInvest";

const groups = new Map([["AAA", "a"], ["BBB", "a"], ["CCC", "b"]]);       // DDD has no NSE sector
const price = new Map([["AAA", 100], ["BBB", 50], ["CCC", 200], ["DDD", 10]]);
const row = (slug: string, corner: RotationRow["corner"]) => ({ slug, corner, name: slug } as RotationRow);

describe("valueBasis and valueNote", () => {
  it("names without a quantity are not valued: Value is off and says why", () => {
    const b = valueBasis([{ symbol: "AAA", qty: null }, { symbol: "BBB", qty: null }, { symbol: "CCC", qty: null }, { symbol: "DDD", qty: null }], groups, price);
    expect(b.counted).toBe(0);
    expect(b.value.size).toBe(0);
    expect(b.none).toEqual({ value: 0, count: 1 });
    expect(valueNote(b, true)).toEqual({ off: true, text: "None of your 4 shares has a quantity yet: add quantities in My portfolio to count by value. Until then each share counts once." });
    expect(valueNote(valueBasis([{ symbol: "AAA", qty: null }], groups, price), true)?.text).toBe("Your share has no quantity yet: add quantities in My portfolio to count by value. Until then each share counts once.");
  });
  it("quantities but no last closes yet: off, waiting for the prices", () => {
    expect(valueNote(valueBasis([{ symbol: "AAA", qty: 3 }], groups, null), true)).toEqual({ off: true, text: "Value needs each share's last close; it is not loaded yet." });
  });
  it("some with a quantity: counts those, names the rest, and says the no-sector share's value is not known", () => {
    const b = valueBasis([{ symbol: "AAA", qty: 10 }, { symbol: "BBB", qty: null }, { symbol: "CCC", qty: 5 }, { symbol: "DDD", qty: null }], groups, price);
    expect(b.counted).toBe(2);
    expect(Object.fromEntries(b.value)).toEqual({ a: 1000, b: 1000 });
    expect(b.none).toEqual({ value: 0, count: 1 });
    expect(valueNote(b, true)).toEqual({ off: false, text: "Value counts 2 of your 4 shares, the ones with a quantity and a last close. The other 2 have no quantity yet (BBB and DDD), so they are left out. That includes the share with no NSE sector (DDD), so its value is not known." });
  });
  it("a quantity with no last close is named as such", () => {
    const b = valueBasis([{ symbol: "AAA", qty: 10 }, { symbol: "ZZZ", qty: 4 }], new Map([["AAA", "a"], ["ZZZ", "a"]]), price);
    expect(valueNote(b, false)?.text).toBe("Value counts 1 of your 2 shares, the ones with a quantity and a last close. The other 1 has no last close yet (ZZZ), so it is left out.");
  });
  it("every share with a quantity and a last close: no note, and the no-sector share counts by its own value", () => {
    const b = valueBasis([{ symbol: "AAA", qty: 10 }, { symbol: "DDD", qty: 1 }], groups, price);
    expect(valueNote(b, false)).toBeNull();
    expect(b.none).toEqual({ value: 10, count: 1 });
  });
  it("before membership loads, no share is taken as having no sector", () => {
    expect(valueBasis([{ symbol: "AAA", qty: null }], null, price).none).toEqual({ value: 0, count: 0 });
  });
});

describe("the leads", () => {
  it("Sector Rotation: 'the value counted' when not every share is counted, and 'under 0.1%' for a real but tiny part, never 0.0%", () => {
    const rows = [row("a", "ahead_gaining")];
    const parts = yourParts("value", rows, new Map([["a", 100000]]), new Map([["a", 1]]), { value: 1, count: 1 });
    expect(yourLead("value", rows, parts, true, false)).toEqual({ lead: "100% of the value counted is in sectors that are ahead and gaining.", rest: "The rest: under 0.1% with no NSE sector." });
    expect(yourLead("value", rows, parts, true)?.lead).toBe("100% of your portfolio value is in sectors that are ahead and gaining.");
  });
  it("Sector Pulse (same cause): allValued, and the lead and the For-you line say 'the value counted' when some shares have no quantity", () => {
    const held: HeldShare[] = [{ symbol: "AAA", qty: 10, price: 100, slug: "a" }, { symbol: "BBB", qty: 0, price: 50, slug: "a" }];
    expect(allValued(held)).toBe(false);
    expect(allValued(held.slice(0, 1))).toBe(true);
    const g = [{ row: { slug: "a" } as never, key: "rising" as const, was: "rising" as const, shares: held, value: 1000 }];
    expect(pulseLead(g, held, "value", "sector", false)?.b).toBe("100% of the value counted is in sectors rising together.");
    expect(forYou(g, held, "sector", false).value).toBe("100% of the value counted is in sectors rising together, against 100% a week ago.");
  });
});

describe("quantities are read as /my-investments reads them (lib/myInvest sharesBody)", () => {
  it("a name added without a quantity (qty 1, not owned) has no quantity; a share sold in full is left out", () => {
    const hs = [
      { id: "1", symbol: "NAME", qty: 1, price: 0 },                                             // added by name only
      { id: "2", symbol: "NAME2", qty: 1, price: 0, owned: false },
      { id: "3", symbol: "HELD", qty: 7, price: 100, owned: true },
      { id: "4", symbol: "GONE", qty: 5, price: 10, owned: true, date: "2026-01-01" }, { id: "5", symbol: "GONE", qty: 5, price: 12, owned: true, side: "sell" as const, date: "2026-02-01" },
    ];
    expect(sharesBody(hs).shares).toEqual([{ symbol: "NAME", qty: null }, { symbol: "NAME2", qty: null }, { symbol: "HELD", qty: 7 }]);
  });
});
