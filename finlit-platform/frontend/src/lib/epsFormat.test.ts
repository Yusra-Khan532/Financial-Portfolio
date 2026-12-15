// Task #630 (points 6, 7 and 15): the P/E, EPS & PEG calculator prints every figure one way (lib/epsFormat).
import { describe, expect, it } from "vitest";
import { multText, numText, rateText, ratioText, rupees, supText } from "./epsFormat";

describe("epsFormat (task #630)", () => {
  // Task #732 (the team's QA report, Q07 and "One standard for every calculator"): rupees under ₹1 have 3 decimals, under one paisa "< ₹0.01" (it printed
  // ₹0.000000009313); a plain input under 1 keeps 3 significant digits; lakh is "L" and lakh crore "lakh Cr", never "L Cr"
  it("6. under 1: rupees with 3 decimals, a tiny amount as < ₹0.01, a plain number with 3 significant digits", () => {
    expect(rupees(100 / 1000.5)).toBe("₹0.100");
    expect(rupees(0.3125)).toBe("₹0.313");
    expect(rupees(0.000000009313)).toBe("< ₹0.01");
    expect(rupees(-0.000000009313)).toBe("> −₹0.01");
    expect(numText(0.5)).toBe("0.500");
    expect(numText(0.0001)).toBe("0.000100");
    expect(rupees(-0.25)).toBe("−₹0.250");
    expect(rupees(0)).toBe("₹0.00");
  });
  it("7. en-IN grouping up to 1 lakh, then compact: L, Cr, lakh Cr; beyond ₹1,00,000 lakh crore a ceiling", () => {
    expect(rupees(12345.678)).toBe("₹12,345.68");
    expect(rupees(99999.99)).toBe("₹99,999.99");
    expect(rupees(123456)).toBe("₹1.23 L");
    expect(rupees(17623416831982)).toBe("₹17.62 lakh Cr");
    expect(rupees(1762341683198.2)).toBe("₹1.76 lakh Cr");
    expect(rupees(25_000_000)).toBe("₹2.50 Cr");
    expect(numText(-1_000_000)).toBe("−10.00 L");
    expect(rupees(2e17)).toBe("> ₹1,00,000 lakh Cr");
  });
  it("7. a positive ratio that would round to 0.00 reads <0.01; a multiple takes x, PEG does not", () => {
    expect(ratioText(300 / 99999999999.9)).toBe("<0.01");
    expect(multText(300 / 99999999999.9)).toBe("<0.01x");
    expect(multText(30)).toBe("30.00x");
    expect(multText(3001.5)).toBe("3,001.50x");
    expect(ratioText(2.5)).toBe("2.50");
    expect(multText(250000)).toBe("2.50 L x");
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
