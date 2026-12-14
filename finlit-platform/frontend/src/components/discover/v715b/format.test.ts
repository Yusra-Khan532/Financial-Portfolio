// Task #715 part B: the formats of 04 §2.
import { describe, expect, it } from "vitest";
import { MINUS, belowHigh, count, crore, dLong, dShort, inGroup, pct, pe, roce, shown, sign, slug, toneText, toneWord } from "./format";

describe("formats (04 §2)", () => {
  it("groups digits the Indian way and uses the true minus", () => {
    expect(inGroup(135101)).toBe("1,35,101");
    expect(inGroup(1483)).toBe("1,483");
    expect(inGroup(155954)).toBe("1,55,954");
    expect(inGroup(12345678)).toBe("1,23,45,678");
    expect(inGroup(-1483)).toBe(MINUS + "1,483");
    expect(count(1106)).toBe("1,106");
  });
  it("percent moves: one decimal, sign, U+2212, >+999%; a missing one is the em dash, never a minus (C7)", () => {
    expect(pct(48.5)).toBe("+48.5%");
    expect(pct(-23.7)).toBe("−23.7%");
    expect(pct(-23.7).charCodeAt(0)).toBe(0x2212);
    expect(pct(0.9)).toBe("+0.9%");
    expect(pct(0)).toBe("0.0%");
    expect(pct(-0.04)).toBe("0.0%");
    expect(pct(1234.5)).toBe(">+999%");
    expect(pct(-1234.5)).toBe("−1,234.5%");
    expect(pct(null)).toBe("—");
    expect(pct(undefined)).toBe("—");
    expect(pct(NaN)).toBe("—");
    expect(sign(3)).toBe("up"); expect(sign(-3)).toBe("dn"); expect(sign(null)).toBe(""); expect(sign(0.01)).toBe("");
  });
  it("market cap in ₹ crore with no decimals", () => {
    expect(crore(155954.4)).toBe("₹1,55,954 Cr");
    expect(crore(60)).toBe("₹60 Cr");
    expect(crore(null)).toBe("—");
  });
  it("below the 52-week high: no sign, one decimal, At the high under 0.05%", () => {
    expect(belowHigh(23.74)).toBe("23.7%");
    expect(belowHigh(0.04)).toBe("At the high");
    expect(belowHigh(0)).toBe("At the high");
    expect(belowHigh(-7.1)).toBe("7.1%");
    expect(belowHigh(null)).toBe("—");
  });
  it("P/E one decimal; ROCE n.m. beyond ±999% (E17)", () => {
    expect(pe(51.63)).toBe("51.6");
    expect(pe(-12.3)).toBe("−12.3");
    expect(pe(null)).toBe("—");
    expect(roce(22.6)).toBe("22.6%");
    expect(roce(161292.5)).toBe("n.m.");
    expect(roce(-1000)).toBe("n.m.");
    expect(roce(999)).toBe("999.0%");
    expect(roce(-8.2)).toBe("−8.2%");
    expect(roce(null)).toBe("—");
  });
  it("tone words and the score with its sign", () => {
    expect(toneWord(0.6)).toBe("Very positive");
    expect(toneWord(0.2)).toBe("Positive");
    expect(toneWord(-0.19)).toBe("Neutral");
    expect(toneWord(-0.2)).toBe("Negative");
    expect(toneText(0.89)).toBe("Very positive · +0.89");
    expect(toneText(-0.35)).toBe("Negative · −0.35");
    expect(toneText(null)).toBe("—");
  });
  it("dates short and long; names without Ltd", () => {
    expect(dShort("2026-11-13")).toBe("13 Nov");
    expect(dLong("2026-11-14")).toBe("14 Nov 2026");
    expect(dLong(null)).toBe("");
    expect(shown("Tata Technologies Ltd")).toBe("Tata Technologies");
    expect(shown("Infosys Limited")).toBe("Infosys");
    expect(slug("Management Guidance & Outlook")).toBe("management-guidance-and-outlook");
  });
});
