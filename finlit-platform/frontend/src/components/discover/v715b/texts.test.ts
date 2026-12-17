// Task #715 part B: the i texts of 02_i_button_texts.md, word for word, read from the pack's own file when it is there.
import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { TIPS, aboutLabel, callsTip, rotcTip, tipOf } from "./texts";

const PACK = "/tmp/claude-0/s/035806070710/scratchpad/t715/pack/FinLit_Discover_page_dev_pack_13Dec2026/02_i_button_texts.md";
const KEYS: Record<string, string> = { stage: "stage", filings: "filings", sector: "sector", place: "place", prism: "prism", st: "st", lt: "lt", r3m: "r3m", r1y: "r1y",
  high: "high", mc: "mc", tone: "tone", srot: "srot", peers: "peers", views: "views", gold: "gold" };

describe("i texts (02)", () => {
  it("each text is as written, with no buy/sell words", () => {
    expect(TIPS.views.b).toBe("Filters you can switch on together. The number on each is how many companies it would leave, given the other filters.");
    expect(TIPS.high.b).toBe("How far the last close is below the highest close of the last 52 weeks. “At the high” means within 0.05%.");
    expect(TIPS.peers.b).toBe("Where the company stands in its NSE peer group in the latest weekly comparison: Leader, In line or Laggard, with its rank.");
    for (const t of Object.values(TIPS)) expect(t.b).not.toMatch(/\b(buy|sell|hold|accumulate|target|best|tag)\b/i);
  });
  it("calls and rotc carry the live counts around the pack's wording", () => {
    expect(callsTip(400, 8, 87).b).toContain("in the last 400 days, first 80 pages, matched against 8 topics (87 keywords).");
    expect(rotcTip(null).b).toBe("Where the industry sits in FinLit’s Sector Rotation and Sector Pulse in the latest weekly reading. This week there is no reading, so it shows “No reading”.");
    expect(rotcTip("13 Dec 2026").b).toContain("The latest reading is of 13 Dec 2026.");
  });
  it("each i is named “About <name>”", () => {
    expect(aboutLabel("high")).toBe("About below 52-week high");
    expect(aboutLabel("calls")).toBe("About earnings calls");
    expect(tipOf("rotc").t).toBe("Sector Rotation · Pulse");
  });
  it.runIf(existsSync(PACK))("matches the pack's file word for word", () => {
    const md = readFileSync(PACK, "utf8");
    for (const [k, ref] of Object.entries(KEYS)) {
      const m = new RegExp("\\*Key in reference code:\\* `" + ref + "`\\s*\\n\\s*\\n([^\\n]+)").exec(md);
      expect(m, k).toBeTruthy();
      expect(TIPS[k as keyof typeof TIPS].b, k).toBe(m![1].trim());
    }
    const calls = /`calls`\s*\n\s*\n([^\n]+)/.exec(md)![1].trim();
    expect(callsTip(400, 8, 87).b).toBe(calls);
    const rotc = /`rotc`\s*\n\s*\n([^\n]+)/.exec(md)![1].trim();
    expect(rotcTip(null).b).toBe(rotc);
  });
});
