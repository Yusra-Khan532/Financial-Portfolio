import { describe, expect, it } from "vitest";
import { brandOf, cardErrors, cvvLength, formatExpiry, formatNumber, luhn } from "./card";

const NOW = new Date(2027, 0, 15);
const good = { number: "4100 2800 0000 1007", name: "Asha Rao", expiry: "08 / 29", cvv: "123" };
describe("the card form's checks", () => {
  it("accepts Razorpay's own Indian test cards", () => {
    for (const [n, b] of [["4100280000001007", "Visa"], ["5555510000081006", "Mastercard"], ["5180287200091001", "Mastercard"], ["6527658900001005", "RuPay"], ["36082800091007", "Diners Club"], ["340256000401007", "American Express"]] as const) {
      expect([n, brandOf(n), luhn(n)]).toEqual([n, b, true]);
      expect(cardErrors({ ...good, number: n, cvv: "1".repeat(cvvLength(n)) }, NOW)).toEqual({});
    }
  });
  it("groups the number as it is printed and never takes more digits than the card has", () => {
    expect(formatNumber("41002800000010079999999")).toBe("4100 2800 0000 1007 999");
    expect(formatNumber("5555510000081006777")).toBe("5555 5100 0008 1006");
    expect(formatNumber("3402560004010079")).toBe("3402 560004 01007");
    expect(formatNumber("4100-2800")).toBe("4100 2800");
  });
  it("reads an expiry however it is typed or filled in, and lets it be deleted", () => {
    expect(["1", "12", "7", "1229", "12/2029", "8/29"].map((x) => formatExpiry(x))).toEqual(["1", "12 / ", "07 / ", "12 / 29", "12 / 29", "08 / 29"]);
    expect(formatExpiry("12 /", "12 / ")).toBe("12");
  });
  it("names each mistake", () => {
    expect(cardErrors({ number: "", name: "", expiry: "", cvv: "" }, NOW)).toEqual({ number: "Enter your card number.", expiry: "Enter the month and year, like 08 / 29.", cvv: "Enter the 3-digit CVV.", name: "Enter the name on the card." });
    expect(cardErrors({ ...good, number: "4100 2800 0000 1008" }, NOW).number).toMatch(/not right/);
    expect(cardErrors({ ...good, expiry: "12 / 26" }, NOW).expiry).toMatch(/expired/);
    expect(cardErrors({ ...good, expiry: "01 / 27" }, NOW)).toEqual({});
    expect(cardErrors({ ...good, expiry: "13 / 29" }, NOW).expiry).toBeTruthy();
  });
});
