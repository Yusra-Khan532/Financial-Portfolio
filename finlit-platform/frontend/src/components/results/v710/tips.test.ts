// Task #710 (pack 02_i_button_texts.md): the i texts word for word, and the built ones.
import { describe, expect, it } from "vitest";
import { TIPS, beatTip, proTip, revTip } from "./tips";

const ADVICE = /\b(buy|sell|hold|reduce|avoid|accumulate|target|best)\b/i;

describe("the i texts", () => {
  it("keeps the pack's words", () => {
    expect(TIPS.flag.b).toBe("Shows companies whose revenue growth and profit growth are 15 percentage points or more apart, for example sales +5% but profit +40%. Worth a closer look at what drove the gap.");
    expect(TIPS.how.t).toBe("How we judge a result");
    expect(TIPS.signs.rows.map((r) => r[0])).toEqual(["–", "n.m.", ">+999%", "QoQ line", "▲ ● ▼ ✕", "⚑"]);
  });
  it("the signs i has no preview foot", () => {
    expect((TIPS.signs as { foot?: string }).foot).toBeUndefined();
  });
  it("never advises", () => {
    for (const t of Object.values(TIPS)) expect(JSON.stringify(t)).not.toMatch(ADVICE);
  });
  it("revenue and profit i's: size rows, the earlier quarter, and a note when it was only partly loaded", () => {
    const sizes = [{ name: "Large", v: 8.2 }, { name: "Mid", v: -1.5 }];
    const t = revTip(3659, sizes, { fiscal: "Q1 FY27", v: 6.1, loaded: 1643, now: 4156 });
    expect(t.b).toContain("middle company of the 3,659");
    expect(t.rows).toEqual([["Large", "+8.2%"], ["Mid", "−1.5%"], ["Q1 FY27", "+6.1%"]]);
    expect(t.foot).toBe("Q1 FY27 had only 1,643 companies loaded, so the comparison is a guide, not exact.");
    expect(proTip(10, null, { fiscal: "Q1 FY27", v: null, loaded: 4000, now: 4100 })).toMatchObject({ rows: [["By size", "Reading…"], ["Q1 FY27", "Not available"]], foot: undefined });
  });
  it("beat i lists each label's count", () => {
    expect(beatTip(null, null, { Strong: 10, Good: 1200 }).foot).toBe("Strong 10 · Good 1,200 · In line 0 · Weak 0 · Poor 0 · Loss 0.");
  });
});
