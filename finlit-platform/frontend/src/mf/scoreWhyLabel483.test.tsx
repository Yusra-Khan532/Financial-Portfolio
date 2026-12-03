// @vitest-environment jsdom
// Task #483 (the team, 29 Nov 2026: "remove this", a red box round the small uppercase "WHY THIS SCORE" label in the Mutual Fund Score card of a
// fund report, taken as Platinum): the label is gone wherever the card is drawn (a rated fund, an ETF-style score, the locked view), while
// "What lifts it", "What to watch", "Gaps and notes" and the rest of the card stay exactly as they were. No source file of the fund pages draws it.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

const scoreData: { current: unknown } = { current: null };
vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ has: () => false, upgrade: vi.fn() }) }));
vi.mock("../lib/mfScore", async (orig) => ({ ...(await orig<typeof import("../lib/mfScore")>()), useFundScore: () => ({ data: scoreData.current, isLoading: false, isError: false }) }));
import { FundScoreCard, ScoreBody } from "./ScoreCard";

afterEach(cleanup);

const pillars = (["performance", "risk", "cost", "quality"] as const).map((key, i) => ({ key, name: key[0].toUpperCase() + key.slice(1), points: [42.9, 87.8, 63.5, 41][i], reading: ["Weak", "Strong", "Fair", "Weak"][i] }));
const line = (id: string, label: string, text: string) => ({ id, label, text });
const rated = {
  locked: false, kind: "mf", group: "EQ-BROAD", groupName: "Equity: Broad", status: "RATED", final: 59.1, label: "Average", disclaimer: "", method: "", model: "", months: 63,
  peers: { kind: "sub", n: 35, text: "funds in the same category and plan" }, pillars, rank: { rank: 14, of: 36, percentile: 63, categoryLabel: "Flexi Cap", plan: "Direct" },
  reasons: {
    strengths: [line("DD_RATIO", "Biggest fall against similar funds", "Its biggest month-end fall, 10.0%, is smaller than the similar-fund median of 16.4%"),
      line("DOWN_CAPTURE", "How it behaved when similar funds fell", "It fell by 46% of their fall")],
    watchouts: [line("AUM_FIT", "Fund size", "Its fund size is outside the range the model treats as steady for this kind of fund")],
    gaps: [line("TER_TREND", "Cost trend", "Fewer than 12 months of cost history")], notApplicable: [], substitutions: [],
  },
  metrics: [],
} as never;
const etf = { ...(rated as object), kind: "etf", reasons: { ...(rated as { reasons: object }).reasons, watchouts: [line("ETF_PREMIUM", "Price against NAV", "Its price sat close to its NAV")] } } as never;

const WHY = /why this score/i;

describe("task #483: no 'Why this score' label in the Mutual Fund Score card", () => {
  it("a rated fund: the label is gone; What lifts it, What to watch and Gaps and notes stay, in that order and with every line", () => {
    const { container } = render(<MemoryRouter><ScoreBody s={rated} /></MemoryRouter>);
    expect(screen.queryByText(WHY)).toBeNull();
    expect(container.textContent).not.toMatch(WHY);
    const box = container.querySelector(".mfs-reasons")!;
    // the lists are now the first thing in the reasons block: no heading of any level sits above them
    expect(box.firstElementChild!.className).toBe("mfs-cols");
    expect(box.querySelector("h1, h2, h3")).toBeNull();
    expect([...box.querySelectorAll(".mfs-why h4")].map((h) => h.textContent)).toEqual(["What lifts it", "What to watch"]);
    expect(within(box.querySelector(".mfs-why.good") as HTMLElement).getAllByRole("listitem")).toHaveLength(2);
    expect(within(box.querySelector(".mfs-why.watch") as HTMLElement).getAllByRole("listitem")).toHaveLength(1);
    expect(box.querySelector(".mfs-why.good li")!.textContent).toContain("Biggest fall against similar funds.");
    expect(box.querySelector(".mfs-gaps summary")!.textContent).toBe("Gaps and notes (1)");
    expect(box.querySelector(".mfs-gaps li")!.textContent).toBe("Cost trend: Fewer than 12 months of cost history. The group value was used.");
    // the rest of the card is untouched: the sentence, the ring's word, the four parts, the facts and the method link
    expect(container.querySelector(".mfs-one")!.textContent).toMatch(/59\.1, Average/);
    expect(container.querySelectorAll(".mfs-pillars li")).toHaveLength(4);
    expect(container.querySelector(".mfs-dl")!.textContent).toContain("Rank in its group");
    expect(screen.getByRole("link", { name: "What the score means" })).toBeTruthy();
  });
  it("an ETF score: no label either, and the ETF measure keeps its tag in What to watch", () => {
    const { container } = render(<MemoryRouter><ScoreBody s={etf} /></MemoryRouter>);
    expect(container.textContent).not.toMatch(WHY);
    expect(container.querySelector(".mfs-why.watch li")!.textContent).toContain("ETF measure");
  });
  it("a fund with nothing standing out keeps its plain line, with no label above it", () => {
    const quiet = { ...(rated as object), reasons: { strengths: [], watchouts: [], gaps: [], notApplicable: [], substitutions: [] } } as never;
    const { container } = render(<MemoryRouter><ScoreBody s={quiet} /></MemoryRouter>);
    expect(container.textContent).not.toMatch(WHY);
    expect(container.querySelector(".mfs-reasons")!.textContent).toBe("No single measure stands out from the typical fund of this group.");
  });
  it("the locked view (a plan without the score) shows its lock card and never the label", () => {
    scoreData.current = { ...(rated as object), locked: true, final: null, label: null, reasons: null };
    const { container } = render(<MemoryRouter><FundScoreCard code={122639} /></MemoryRouter>);
    expect(container.querySelector(".gate")).toBeTruthy();
    expect(container.querySelector(".lock-card")!.textContent).toContain("The strongest points and the watch-outs, in plain words");
    expect(container.textContent).not.toMatch(WHY);
  });
  it("the whole card, as a member with the score sees it, has no label", () => {
    scoreData.current = { ...(rated as object), final: null, status: "NOT RATED", label: null, reason: "Fewer than 36 months of NAV history", reasons: null };
    const { container } = render(<MemoryRouter><FundScoreCard code={122639} /></MemoryRouter>);
    expect(container.querySelector(".mfs-nr")).toBeTruthy();
    expect(container.textContent).not.toMatch(WHY);
  });
  it("is the same everywhere: no fund, ETF or score source file draws the label (the company report's own filing-score button is a different card)", () => {
    const hits: string[] = [];
    const root = join(__dirname, "..");
    for (const dir of ["mf", "etf", "pages", "lib", "components", "content"]) {
      const walk = (d: string) => { for (const e of readdirSync(d, { withFileTypes: true })) { const p = join(d, e.name);
        if (e.isDirectory()) walk(p); else if (e.isFile() && /\.(tsx?|jsx?|json|css)$/.test(e.name) && !/\.test\./.test(e.name) && WHY.test(readFileSync(p, "utf8"))) hits.push(p.replace(root, "")); } };
      walk(join(root, dir));
    }
    expect(hits).toEqual([]);
  });
});
