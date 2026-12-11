// Task #630 (points 6, 7 and 15): the P/E, EPS & PEG calculator prints every figure one way (lib/epsFormat).
import { describe, expect, it } from "vitest";
import { multText, numText, rateText, ratioText, rupees, supText } from "./epsFormat";

describe("epsFormat (task #630)", () => {
  it("6. under 1: 4 significant digits, so ₹0.09995 is not shown as ₹0.10", () => {
    expect(rupees(100 / 1000.5)).toBe("₹0.09995");
    expect(numText(0.5)).toBe("0.5000");
    expect(numText(0.0001)).toBe("0.0001000");
    expect(rupees(-0.25)).toBe("−₹0.2500");
    expect(rupees(0)).toBe("₹0.00");
  });
  it("7. en-IN grouping up to 1 lakh, then compact: lakh, cr, lakh cr (₹1.76 lakh cr)", () => {
    expect(rupees(12345.678)).toBe("₹12,345.68");
    expect(rupees(99999.99)).toBe("₹99,999.99");
    expect(rupees(123456)).toBe("₹1.23 lakh");
    expect(rupees(17623416831982)).toBe("₹17.62 lakh cr");
    expect(rupees(1762341683198.2)).toBe("₹1.76 lakh cr");
    expect(rupees(25_000_000)).toBe("₹2.50 cr");
    expect(numText(-1_000_000)).toBe("−10.00 lakh");
  });
  it("7. a positive ratio that would round to 0.00 reads <0.01; a multiple takes x, PEG does not", () => {
    expect(ratioText(300 / 99999999999.9)).toBe("<0.01");
    expect(multText(300 / 99999999999.9)).toBe("<0.01x");
    expect(multText(30)).toBe("30.00x");
    expect(multText(3001.5)).toBe("3,001.50x");
    expect(ratioText(2.5)).toBe("2.50");
    expect(multText(250000)).toBe("2.50 lakh x");
    expect([rupees(null), multText(NaN), ratioText(undefined)]).toEqual(["—", "—", "—"]);
  });
  it("15. the working's growth uses the same 2 decimals as the other figures; exponents are superscripts", () => {
    expect(rateText(12.3)).toBe("12.30");
    expect(rateText(12)).toBe("12.00");
    expect(rateText(-5)).toBe("−5.00");
    expect(supText("Implied future price = Current EPS × (1 + g)^n × Target P/E")).toBe("Implied future price = Current EPS × (1 + g)ⁿ × Target P/E");
    expect(supText("EPS × (1 + growth)^5")).toBe("EPS × (1 + growth)⁵");
    expect(supText("no exponent")).toBe("no exponent");
  });
});
