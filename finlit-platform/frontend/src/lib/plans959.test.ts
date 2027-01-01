// Task #959 (1 Jan 2027, "remove these plans from everywhere"): Equity Portfolio and Combined are no longer offered. No page, menu, lock or sentence
// names them, the gates they opened name Gold, and a member who already has one keeps the plan's name and everything it opens.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import * as data from "../landing/goliveData.js";
import { plansFrom as menuPlans } from "../components/header/plansMenu";
import { wantedPlan } from "../pages/Account";
import { plansDescription, plansLede } from "../pages/Plans";
import { gateName, gateTag, memberPlanName, OFF_SALE, partOf, PLAN_LIST, planName, plansFrom, tierPlansText } from "./planNames";
import { planIncludes, planOffers } from "./planOffer";
import { passes, TIER } from "./ui";

const SRC = join(__dirname, "..");
const files = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? (e.name === "__fixtures__" ? [] : files(join(d, e.name))) : [join(d, e.name)]);
/** the file without its comments (a comment may still say how things were) */
const code = (f: string) => readFileSync(f, "utf8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[\s;{},)])\/\/[^\n]*/g, "$1");

describe("task #959: Equity Portfolio and Combined are no longer offered", () => {
  it("the lists, the account page's offers and the header menu hold the four plans", () => {
    expect(PLAN_LIST.map((p) => p.id)).toEqual(["free", "mfetf", "gold", "platinum"]);
    expect(planOffers().map((o) => o.key)).toEqual(["free", "mfetf", "gold", "platinum"]);
    const m = menuPlans(data as never);
    expect([...m.standard, ...m.oneNeed].map((r) => r.key)).toEqual(["free", "gold", "platinum", "mfetf"]);
  });
  it("what the two plans opened names Gold: the locks, their tags, the sentences and an old ?want= link", () => {
    for (const g of ["equity", "combined"] as const) {
      expect([gateName(g), gateTag(g), TIER[g].n]).toEqual(["Gold", "Gold", "Gold"]);
      expect(partOf(g)).toBe("the Gold and Platinum plans");
      expect(wantedPlan(g)).toBe("gold");
    }
    for (const g of ["basic", "silver", "gold", "platinum", "equity", "mfetf", "combined"]) expect(plansFrom(g).join()).not.toMatch(/Equity Portfolio|Combined/);
    expect(tierPlansText("silver")).toBe("Mutual Fund + ETF");
    expect(plansLede() + plansDescription()).not.toMatch(/Equity Portfolio|ombined/);
  });
  it("a member who already has one keeps its name and all it opens", () => {
    expect(OFF_SALE.map((p) => planName(p.id))).toEqual(["Equity Portfolio", "Combined"]);
    expect(memberPlanName("equity", "silver")).toBe("Equity Portfolio");
    expect([passes("equity", "silver", "equity"), passes("mfetf", "silver", "equity"), passes("combined", "silver", "equity")]).toEqual([true, false, false]);
    expect([passes("equity", "silver", "combined"), passes("mfetf", "silver", "combined"), passes("combined", "silver", "combined")]).toEqual([true, true, true]);
    expect(planIncludes("combined", "mfetf")).toBe(true);
  });
  it("no text of the site names them", () => {
    const allowed = ["lib/planNames.ts", "landing/goliveData.js", "lib/platformTools.ts"];   // the names of members' plans; the plan data's own record; the tool called Equity Portfolio
    const bad = files(SRC).filter((f) => /\.(tsx?|js|json|html)$/.test(f) && !/\.test\.|pack\.json$|\.d\.ts$/.test(f))
      .filter((f) => !allowed.includes(f.slice(SRC.length + 1).replace(/\\/g, "/")))
      .filter((f) => /Equity Portfolio\b|\b[Cc]ombined plan\b|\b[Cc]ombined, Gold\b|one-area plan|both one-area|one-need plans|Plans for one need/.test(code(f)));
    expect(bad.map((f) => f.slice(SRC.length + 1))).toEqual([]);
    const g = code(join(SRC, "landing/goliveData.js"));
    expect(g.match(/Equity Portfolio/g)).toHaveLength(1);   // PLANS.P's own row
    expect(g).not.toMatch(/Combined/);
  });
});
