// B3's launch pass (23 Dec 2026, the coordinator's step 2): since task #875 every answer a member on Combined, Gold or Platinum is given counts
// as one of the month's FinLit AI questions (answer cards and FinLit's data answers too, backend ask/api.count_delivered), and the plans page
// sells "500 questions a month". So the counter, the account page and the re-ask note say questions, never "written answers", which a card is not.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const src = (p: string) => readFileSync(resolve(__dirname, p), "utf8");
// what can reach the page: the source without its comments
const code = (p: string) => src(p).replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'`])\/\/.*$/gm, "$1");

describe("the month's FinLit AI allowance is counted in questions wherever a member reads it", () => {
  it("the panel's counter, the account page's plan line and the re-ask note", () => {
    for (const f of ["./Assistant.tsx", "../pages/Account.tsx", "../lib/askChats.ts"]) {
      expect(code(f), f).not.toMatch(/written answers? (left|a month)|answers left|this month's written answers/i);
    }
    expect(code("../pages/Account.tsx")).toMatch(/FinLit AI questions a month/);
    expect(code("../lib/askChats.ts")).toMatch(/it uses one of this month's FinLit AI questions/);
  });
});
