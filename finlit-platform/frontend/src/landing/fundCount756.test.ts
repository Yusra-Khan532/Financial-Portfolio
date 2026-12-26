// Task #756 (P5-B brand report, 17 Dec 2026): the home page said "8,500+" mutual funds while FinLit lists 8,400 plans (/api/mf?option=All on
// 18 Dec 2026, every plan and option still publishing a NAV) and the platform directory already says 8,300+. The home page, its tool cards and
// the blog's fund tile now use the same floor, and the fund score lines use the score's own count (1,200+ funds scored, as on its tool card).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { FIGURE, STATS } from "../lib/platformTools";
import { withFigures } from "./r926/figures";

const read = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
const files = ["landing/r926/page.html", "landing/r926/articles.json", "landing/goliveData.js", "content/blog594/gold-silver-etf-inflows-2026.html", "content/blog594/what-is-repo-rate.html"];

describe("one fund count across the home page, the tool cards and the blog", () => {
  it("never claims 8,500+ funds", () => {
    for (const f of files) expect(read(f)).not.toContain("8,500");
  });

  it("the home panel shows the same figure as the platform directory", () => {
    const fig = STATS.find((s) => s.label === "Mutual funds")!.value;
    expect(fig).toBe("8,300+");
    expect(withFigures(read("landing/r926/page.html"), { TOUR_SRC: "", TOUR_POSTER: "", V: "" })).toContain(`<dd>${fig}</dd><dt>Mutual funds</dt>`);
    expect(FIGURE["mutual-funds"][0]).toBe(fig);
  });

  it("the fund score is claimed only for the funds it scores", () => {
    const data = read("landing/goliveData.js");
    expect(FIGURE["fund-health-score"]).toEqual(["1,200+", "funds scored"]);
    expect(data.match(/score[^"\n]*for 1,200\+ funds/gi)?.length).toBe(3);
  });
});
