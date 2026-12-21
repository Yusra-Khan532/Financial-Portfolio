// Task #847: one promise on how fast the team replies, and Terms that stay true across the data-source cut-over of 20 Dec 2026.
// Every channel (the Contact form, Raise a Query, the enquiry form, the Global Desk's mail boxes, all reaching the team's inbox) says the same:
// a person reads every message and the team usually replies within one working day. The Terms name no single market data provider.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = "src";
const read = (f: string) => readFileSync(join(SRC, f), "utf8");
const files = (d: string): string[] => readdirSync(d).flatMap((n) => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : [p]; });
const shipped = files(SRC).filter((f) => /\.(tsx?|json)$/.test(f) && !/\.test\.tsx?$/.test(f));

describe("task #847: the reply promise is the same everywhere", () => {
  it("every reply box says usually within one working day", () => {
    for (const f of ["pages/Contact.tsx", "components/PageFeedback.tsx", "components/Enquiry.tsx", "content/site.ts", "pages/WorldMarkets.tsx", "pages/WorldGauges.tsx", "pages/WorldSources.tsx"]) {
      expect(read(f), f).toMatch(/usually (?:reply )?within one working day/);
    }
    for (const f of ["pages/WorldMarkets.tsx", "pages/WorldGauges.tsx", "pages/WorldSources.tsx"]) {
      expect(read(f), f).toContain("A person reads every message; we usually reply within one working day.");
    }
  });

  it("the Contact art's chip says the same, in its 21 characters (the chip's width fits the art)", () => {
    expect(read("components/PageArt.tsx")).toContain('chip(300, 72, "Usually 1 working day"');
  });

  it("no shipped text promises another reply time", () => {
    const off = shipped.filter((f) => /(?:reply|replies|respond\w*) within (?!one working day)\w+ (?:working |business )?(?:day|days|hours?)/i.test(readFileSync(f, "utf8")));
    expect(off).toEqual([]);
  });
});

describe("task #847: the Terms stay true before and after the data-source cut-over", () => {
  it("the Accuracy term names market data providers, not one provider", () => {
    const legal = read("pages/Legal.tsx");
    const accuracy = legal.split('["Accuracy", "')[1].split('"]')[0];
    expect(accuracy.startsWith("Figures come from company filings and market data providers.")).toBe(true);
    expect(accuracy).not.toMatch(/FinEdge|Upstox|Dhan|Data Platform/);
  });
});
