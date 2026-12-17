// Task #710 (pack 04_data_rules_and_formats.md): the number formats, the Result cell's cases and the table cells, as pure rules.
import { describe, expect, it } from "vitest";
import { cellOf, inGroup, marks, metLine, money, noneLine, pct, plain, pts, resultOf, rupee, epsText, profitGrowth, coLines, type Row } from "./format";

const row = (o: Partial<Row> = {}): Row => ({
  date: "2026-12-10", symbol: "TCS", name: "Tata Consultancy Services", sector: "Information Technology", industry: "IT - Software", marketCap: 1240000, cap: "Large", indices: [],
  confirmed: true, periodEnd: "2026-09-30", loadedPeriodEnd: "2026-09-30", status: "declared", awaiting: false, hasNumbers: true, locked: false,
  revenue: 64259, revenueYoY: 5.4, revenueQoQ: 1.2, operatingProfit: 17000, opYoY: 6.1, opQoQ: 0.5, opYoYWhy: null, opQoQWhy: null, opm: 26.4,
  netProfit: 12040, profitYoY: 8.2, profitQoQ: 2.1, npm: 18.7, npmChange: 0.4, eps: 33.25, gap: 2.8, flagged: false, loss: false, verdict: "Good", ...o,
});

describe("formats (04 §1)", () => {
  it("groups digits the Indian way and writes minus as U+2212", () => {
    expect(inGroup(121401)).toBe("1,21,401");
    expect(inGroup(12345678)).toBe("1,23,45,678");
    expect(inGroup(-1500)).toBe("−1,500");
    expect(inGroup(999)).toBe("999");
  });
  it("₹ crore: whole from 100, one decimal from 10, two under 10; a dash without a figure", () => {
    expect([money(64259), money(45.67), money(4.5), money(-250), money(null)]).toEqual(["64,259", "45.7", "4.50", "−250", "–"]);
    expect(rupee(120145.5)).toBe("1,20,145.50");
    expect(epsText(-3.1)).toBe("−3.10");
  });
  it("growth carries its sign, caps beyond ±999%, and zero has no sign", () => {
    expect([pct(5.44), pct(-12.06), pct(0), pct(1500), pct(-2000), pct(1234.5 - 400)]).toEqual(["+5.4%", "−12.1%", "0.0%", ">+999%", "<−999%", "+834.5%"]);
  });
  it("margins beyond ±100% are n.m.; margin change is in points and blank beyond 100", () => {
    expect([plain(18.74), plain(-4.2), plain(140), plain(-250)]).toEqual(["18.7%", "−4.2%", "n.m.", "n.m."]);
    expect([pts(5.3), pts(-25.4), pts(150), pts(null)]).toEqual(["▲ 5.3 pts", "▼ 25.4 pts", "", ""]);
  });
});

describe("the Result cell (04 §2)", () => {
  it("a judged row shows its label and the flag", () => {
    expect(resultOf(row({ verdict: "Strong", flagged: true }))).toEqual({ kind: "judged", label: "Strong", flag: true });
  });
  it("Not judged gives the reason: the server's, else the missing year-ago figure", () => {
    expect(resultOf(row({ verdict: null, notJudgedWhy: "Bank: no operating profit" }))).toEqual({ kind: "nj", why: "Bank: no operating profit" });
    expect(resultOf(row({ verdict: null, revenueYoY: null }))).toEqual({ kind: "nj", why: "No year-ago figures" });
    expect(resultOf(row({ verdict: null }))).toEqual({ kind: "nj", why: "No year-ago profit" });
  });
  it("without figures: Figures not out yet after the meeting, Due before it", () => {
    const out = resultOf(row({ hasNumbers: false, verdict: null }));
    expect(out).toMatchObject({ kind: "none", text: "Figures not out yet", short: "Not out yet" });
    expect(resultOf(row({ hasNumbers: false, status: "due", date: "2026-12-18" }))).toMatchObject({ kind: "none", text: "Due 18 Dec" });
    expect(noneLine(row({ hasNumbers: false }))).toBe("Figures not out yet · board meeting 10 Dec");
    expect(resultOf(row({ locked: true }))).toEqual({ kind: "locked" });
  });
  it("three marks in fixed slots, a dash where a check has no figure", () => {
    expect(marks({ rev: "up", profit: "loss" }).map((m) => m.m)).toEqual(["▲", "✕", "–"]);
    expect(marks(null).map((m) => m.t)).toEqual(["Rev", "Profit", "Margin"]);
  });
});

describe("the table cells (04 §3)", () => {
  it("growth with its QoQ line; a very large change capped", () => {
    const c = cellOf(row({ revenueYoY: 2400 }), "revY");
    expect(c.v).toBe(">+999%");
    expect(c.sub).toEqual({ pre: "QoQ ", v: "+1.2%", c: "up" });
  });
  it("a loss without a year-ago growth reads Loss in red", () => {
    const r = row({ netProfit: -120, profitYoY: null });
    expect(cellOf(r, "prY")).toMatchObject({ v: "Loss", c: "n g dn" });
    expect(profitGrowth(r)).toBe("Loss");
  });
  it("n.m. margins say why in the title", () => {
    expect(cellOf(row({ npm: 450 }), "npm")).toMatchObject({ v: "n.m.", t: "Not meaningful: revenue is too small next to profit", sub: null });
    expect(cellOf(row({ opm: -300 }), "opm")).toMatchObject({ v: "n.m." });
  });
  it("rows without figures show dashes, but the date, size and price stay", () => {
    const r = row({ hasNumbers: false, price: 3409 });
    expect(cellOf(r, "rev").v).toBe("–");
    expect(cellOf(r, "mcap").v).toBe("12,40,000");
    expect(cellOf(r, "price").v).toBe("3,409.00");
    expect(cellOf(r, "date").v).toBe("10 Dec");
  });
  it("the 52-week cell names its band; the all-time high says No data when not loaded", () => {
    expect(cellOf(row({ below52: 12.3, high52: 4100 }), "below52")).toMatchObject({ v: "12.3%", band: "10–15%", s: "High ₹4,100.00" });
    expect(cellOf(row({ belowAth: null }), "ath")).toMatchObject({ v: "–", s: "No data" });
  });
  it("every company leads with its name (send-back of 17 Dec, point 8, as in #246); the code goes on the small line", () => {
    expect(coLines(row({ symbol: "543210", name: "Small Co Ltd" }))).toMatchObject({ title: "Small Co", full: "Small Co Ltd", sub: "BSE 543210 · IT - Software" });
    expect(coLines(row())).toMatchObject({ title: "Tata Consultancy Services", sub: "TCS · IT - Software" });
    expect(coLines(row({ symbol: "CRYSTALCP", name: "Crystal Crop Protection Ltd", industry: "Fertilizers & Agrochemicals" }))).toMatchObject({ title: "Crystal Crop Protection", sub: "CRYSTALCP · Fertilizers & Agrochemicals" });
    expect(coLines(row({ symbol: "MASON", name: "" }))).toMatchObject({ title: "MASON", sub: "IT - Software" });   // no stored name: the code is the title, never twice
  });
  it("a board meeting whose date has passed says Board met (send-back of 17 Dec, point 7)", () => {
    const wait = row({ hasNumbers: false, status: "awaiting", date: "2026-12-14", verdict: null });
    expect(metLine(wait, "2026-12-18")).toBe("Board met 14 Dec · figures not filed yet");
    expect(noneLine(wait, "2026-12-18")).toBe("Board met 14 Dec · figures not filed yet");
    expect(metLine(wait, "2026-12-14")).toBeNull();   // the meeting day itself: the figures may still come that day
    expect(noneLine(wait, "2026-12-14")).toBe("Figures not out yet · board meeting 14 Dec");
    expect(metLine({ ...wait, status: "due" }, "2026-12-10")).toBeNull();
    expect(metLine({ ...wait, hasNumbers: true, status: "declared" }, "2026-12-18")).toBeNull();
    expect(metLine({ ...wait, status: "missing" }, "2026-12-18")).toBeNull();   // figures moved on to a later quarter: not "not filed"
  });
});
