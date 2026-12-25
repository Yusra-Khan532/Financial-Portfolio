// Task #701: the Silver and Basic plans were retired on 21 Nov 2026 (task #410: Free, Mutual Fund + ETF, Equity Portfolio, Combined, Gold, Platinum), yet
// lock notes, buttons and tags still named them. Every such line now names the plans that really open the feature, read from lib/planNames (a Silver
// gate is open on every paid plan, as the server words it: entitlements.part_of). This file keeps it that way: the helpers match the server, and no
// source file the site ships may word a retired plan again. Silver ETFs and silver as a commodity are not plan names and are not matched.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { PLAN_KEYS, tierOf } from "./auth";
import { TIER_PLANS, gateTag, partOf, plansFromText, tierPlansText } from "./planNames";
import { BOARD_NAME, BOARD_PLANS_TEXT } from "./forum";

const SRC = join(__dirname, "..");
const ENTITLEMENTS = join(__dirname, "../../../backend/finlit/auth/entitlements.py");

/** Plan wording only: "Silver shows", "part of Silver", "Unlock with Silver", "(Silver and Gold)", a `"Gold" : "Silver"` tag. Not "Silver ETF", not "Basic EPS". */
const RETIRED = /\b(Silver|Basic) (plan|members?|shows|holds|follows|lists|sees|gets|is free)\b|\bpart of (the )?(Silver|Basic)\b|\b(See|with|on) Silver\b|"Gold" : "Silver"|>Silver<|\((Basic, )?Silver and Gold\)|Basic, Silver and Gold/;
/** Comments may still tell the history (the old tier names are the gates' names); only what a reader can see is checked. */
const stripComments = (s: string) => s.replace(/\{\/\*[\s\S]*?\*\/\}/g, "").replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'`\\])\/\/.*$/gm, "$1");

describe("task #701: plan names in words", () => {
  it("partOf says what the server says for every gate", () => {
    const py = readFileSync(ENTITLEMENTS, "utf8");
    const block = py.slice(py.indexOf("_PART_OF = {"), py.indexOf("}", py.indexOf("_PART_OF = {")));
    const pairs = [...block.matchAll(/"(\w+)": "([^"]+)"/g)].map((m) => [m[1], m[2]]);
    expect(pairs.length).toBeGreaterThanOrEqual(8);
    for (const [gate, words] of pairs) expect(partOf(gate), gate).toBe(words);
  });
  it("a Silver gate reads every paid plan in a sentence and Paid plans on a tag; a Gold gate Gold and Platinum", () => {
    expect(partOf("silver")).toBe("every paid plan");
    expect(partOf("gold")).toBe("the Gold and Platinum plans");
    expect(partOf("equity")).toBe("the Equity Portfolio, Combined, Gold and Platinum plans");
    expect(partOf("basic")).toBe("the Free plan");
    expect(gateTag("silver")).toBe("Paid plans");
    expect(gateTag("gold")).toBe("Gold");
    expect(gateTag("basic")).toBe("Free");
    expect(plansFromText("gold")).toBe("Gold and Platinum");
  });
  it("TIER_PLANS lists the plans on each tier exactly as auth's tierOf (and the server's TIER_OF) places them", () => {
    for (const t of ["basic", "silver", "gold"] as const) expect([...TIER_PLANS[t]], t).toEqual(PLAN_KEYS.filter((k) => tierOf(k) === t));
    expect(tierPlansText("silver")).toBe("Mutual Fund + ETF, Equity Portfolio and Combined");
  });
  it("the forum's three boards are named with the plans on each", () => {
    expect(BOARD_PLANS_TEXT).toBe("one for Free members, one for Mutual Fund + ETF, Equity Portfolio and Combined members and one for Gold and Platinum members");
    expect(BOARD_PLANS_TEXT).toContain(BOARD_NAME.gold);
  });
  it("no file the site ships words a retired plan (Silver or Basic) to a reader", () => {
    const found: string[] = [];
    for (const f of readdirSync(SRC, { recursive: true }) as string[]) {
      if (!/\.(tsx?|jsx?|json)$/.test(f) || /\.test\.|fixture|\.d\.ts$|glossary\.json$/.test(f)) continue;
      stripComments(readFileSync(join(SRC, f), "utf8")).split("\n").forEach((line, i) => {
        const m = line.match(RETIRED);
        if (m) found.push(`${f}:${i + 1} "${m[0]}"`);
      });
    }
    expect(found).toEqual([]);
  });
  it("the guard catches the old lines it replaced", () => {
    for (const old of ["Silver holds up to 30 stocks; Gold holds up to 1,000.", "Silver follows up to 30 stocks; Gold follows up to 1,000.", "Watchlists are part of Silver.", "<b>Basic shows who declared and when.</b>",
      "Unlock with Silver", '{m.tier === "gold" ? "Gold" : "Silver"}', "{lock && <em>Silver</em>}", "(Silver and Gold)", "Basic, Silver and Gold members"])
      expect(old, old).toMatch(RETIRED);
    for (const fine of ['{ id: "silver", label: "Silver", say: "ETFs that hold physical silver." }', "Basic industry", "Choose Basic or Diluted EPS."])
      expect(fine, fine).not.toMatch(RETIRED);
  });
  it("two stale lines: the Concall monitor menu says what the page has, and the extension page no fixed glossary count", () => {
    const want = "Earnings call investor presentations, AI summaries and upcoming result meets";
    for (const f of ["lib/nav.ts", "components/header/header-menus.pack.json"]) {
      const s = readFileSync(join(SRC, f), "utf8");
      expect(s, f).toContain(want);
      expect(s, f).not.toMatch(/recordings, transcripts/);
    }
    const ext = readFileSync(join(SRC, "pages/BrowserExtension.tsx"), "utf8");
    expect(ext).not.toMatch(/\d\+ (\w+ )?terms/);
    expect(ext).toContain("for every term in the FinLit glossary");
  });
});
