// @vitest-environment jsdom
// Task #472 (the team, 28 Nov 2026: "remove the red box from the mutual fund score section no need of it and it shall be the same everywhere"): the
// grey Poor / Weak / Average / Healthy / Strong strip under the ring and the parts of the Mutual Fund Score is gone, for a rated fund and for one with
// no score, and no other place draws it. The score's word, the parts and the reasons ("What lifts it", "What to watch") stay. Task #483 later removed
// the small "Why this score" label above the two lists (the team, 29 Nov 2026: "remove this"), so this test now asks for the lists, not the label.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { ScoreBody } from "./ScoreCard";

afterEach(cleanup);

const pillars = (["performance", "risk", "cost", "quality"] as const).map((key, i) => ({ key, name: key[0].toUpperCase() + key.slice(1), points: [43.7, 87.2, 71.5, 41][i], reading: ["Weak", "Strong", "Strong", "Weak"][i] }));
const rated = {
  locked: false, group: "EQ-FLEXI", groupName: "Flexi Cap", status: "RATED", final: 60.4, label: "Average", disclaimer: "", method: "", model: "", months: 63,
  peers: { kind: "grp", n: 35, text: "" }, pillars, rank: { n: 14, of: 36, percentile: 63 },
  reasons: { strengths: [{ title: "Biggest fall against similar funds", text: "Smaller than the median." }], watchouts: [{ title: "Fund size", text: "Outside the range." }], gaps: [], notApplicable: [], substitutions: [] },
  metrics: [], categoryMedian: { performance: "Weak", risk: "Fair", cost: "Fair", quality: "Strong", final: 53.5, n: 36, plan: "Direct", categoryLabel: "Flexi Cap" },
} as never;
const unrated = { ...(rated as object), status: "NOT RATED", final: null, label: null, reason: "Fewer than 36 months of NAV history", reasons: null } as never;

const BANDS = "Poor|Weak|Average|Healthy|Strong";
/** Any element whose children read the five band words in order: the strip, whatever its class. */
const strips = (root: ParentNode) => [...root.querySelectorAll("*")].filter((el) => el.children.length === 5 && [...el.children].map((k) => k.textContent!.trim()).join("|") === BANDS);

describe("task #472: no band strip in the Mutual Fund Score section", () => {
  it("a rated fund shows no strip, and keeps its word, its parts and its reasons (What lifts it, What to watch)", () => {
    const { container } = render(<MemoryRouter><ScoreBody s={rated} /></MemoryRouter>);
    expect(strips(container)).toEqual([]);
    expect(container.querySelector(".mfs-scale")).toBeNull();
    expect(container.querySelector(".mfs-label")!.textContent).toBe("Average");
    expect(container.querySelectorAll(".mfs-pillars li")).toHaveLength(4);
    expect(screen.getByText("What lifts it")).toBeTruthy();
    expect(screen.getByText("What to watch")).toBeTruthy();
    expect(container.querySelectorAll(".mfs-why li")).toHaveLength(2);
    expect(screen.queryByText("Why this score")).toBeNull();   // task #483: the label is gone, the lists stay
  });
  it("a fund with no score shows no strip either", () => {
    const { container } = render(<MemoryRouter><ScoreBody s={unrated} /></MemoryRouter>);
    expect(strips(container)).toEqual([]);
    expect(container.querySelector(".mfs-scale")).toBeNull();
    expect(container.querySelector(".mfs-nr")).toBeTruthy();
  });
  it("is the same everywhere: no source file draws or styles the strip", () => {
    const hits: string[] = [];
    // withFileTypes: the entry's own type, no separate stat() before the read (no check-then-use on the file).
    const walk = (dir: string) => { for (const e of readdirSync(dir, { withFileTypes: true })) { const p = join(dir, e.name);
      if (e.isDirectory()) walk(p); else if (e.isFile() && /\.(tsx?|jsx?|css)$/.test(e.name) && !/\.test\./.test(e.name) && readFileSync(p, "utf8").includes("mfs-scale")) hits.push(p); } };
    walk(join(__dirname, ".."));
    expect(hits).toEqual([]);
  });
});
