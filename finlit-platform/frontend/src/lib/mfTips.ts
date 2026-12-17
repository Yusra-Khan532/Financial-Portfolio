// Task #660 part S (the 13 Dec v2 pack, rows 29-i*, 30-i*, 31-i*, 34-i*): the short explanations behind the i buttons on the mutual fund pages' column
// headings and figures, written once so the Mutual funds list, the screener, the Mutual Fund Score screener and a fund's page say the same thing.
// Each one is short (the pack: an i text of 300 characters at most) and describes, never advises. They open in the shared popover (components/Info.tsx),
// on hover, keyboard focus and tap alike.
import type { Glossary } from "./api";
import { PART_HIGH, SCORE_BANDS } from "./mfScore";

/** The score's band words, low to high ("Poor, Weak, Average, Healthy or Strong"). */
const BANDS = SCORE_BANDS.map(([w]) => w);
const bandWords = `${BANDS.slice(0, -1).join(", ")} or ${BANDS[BANDS.length - 1]}`;

/** One line per part of the score, for the fund page's i (31-i1: "one line per part"). */
export const PART_LINE: Record<"performance" | "risk" | "cost" | "quality", string> = {
  performance: "returns against similar funds, over time",
  risk: "how bumpy the ride was and how deep the falls",
  cost: "the expense ratio and the exit load",
  quality: "age, size and how the portfolio is built",
};
const partName = { performance: "Performance", risk: "Risk", cost: "Cost", quality: "Quality" } as const;
type Part = keyof typeof PART_LINE;

const SCORE_WHAT = "0 to 100 from four parts (Performance, Risk, Cost and Quality), against funds of the same category and plan.";

export const MF_TIP = {
  /** The Mutual Fund Score column (29-i1, 30-i4, 34-i1). The band word beside it is its label (29-i3: the list has no Label column). */
  score: { key: "tip.mf.score", label: "Mutual Fund Score", what: SCORE_WHAT, lines: [`The word beside it is its label, the plain word for its band: ${bandWords}.`], note: "Describes the past; not a recommendation." },
  /** The fund page's score: the same words, then one line per part (31-i1). */
  scoreParts: { key: "tip.mf.score.parts", label: "Mutual Fund Score", what: "0 to 100 from four parts, against funds of the same category and plan:", lines: (Object.keys(PART_LINE) as Part[]).map((k) => `${partName[k]}: ${PART_LINE[k]}.`) },
  /** The band word today (31-i6). */
  label: { key: "tip.mf.label", label: "Label", what: `The plain word for today's score band: ${SCORE_BANDS.map(([w, a, b]) => `${w} ${a}${b === 100 ? "+" : "–" + b}`).join(", ")}.` },
  checklist: { key: "tip.mf.checklist", label: "Checklist", what: "Quick ticks against funds of the same category, such as low cost, steady returns and enough history.", read: "Shown as ticks passed out of those that could be worked out; tap the figure for each check." },
  vol3: { key: "tip.mf.vol3", label: "Volatility, 3 years", what: "How much the NAV swung over three years, month to month, as a yearly figure. Lower is calmer." },
  fall: { key: "tip.mf.fall", label: "Biggest fall", what: "The largest drop from a high in the last three years, between month-end NAVs." },
  rank3: { key: "tip.mf.rank3", label: "Rank, 3 years", what: "Position among funds of the same category and plan by 3-year return; 1 is the highest return." },
  plan: { key: "tip.mf.plan", label: "Plan", what: "Direct (bought from the fund house) or Regular (through a distributor, whose commission makes its expense ratio higher)." },
  aum: { key: "tip.mf.aum", label: "AUM", what: "Assets under management: the money the fund manages, all plans together, in rupees crore." },
  age: { key: "tip.mf.age", label: "Age", what: "Years since the fund was launched." },
  riskometer: { key: "tip.mf.riskometer", label: "Risk-o-meter", what: "SEBI's risk level for the fund, from Low to Very High, set by the fund house each month.", lines: ["Six levels: Low, Low to Moderate, Moderate, Moderately High, High, Very High."] },
  exitLoad: { key: "tip.mf.exitload", label: "Exit load", what: "A fee if you redeem before the stated period, as a percent of the amount taken out." },
  ter: { key: "tip.mf.ter", label: "Expense ratio", what: "The yearly fee as a percent of your money, taken from the NAV, so returns are already after it." },
  fundSize: { key: "tip.mf.fundsize", label: "Fund size (AUM)", what: "The total money the fund manages, all plans together." },
} satisfies Record<string, Glossary>;

/** A part of the score as a column heading (34-i1): the part's line and what a high figure means. */
export const partTip = (k: Part): Glossary => ({ key: `tip.mf.${k}`, label: partName[k], what: `${PART_LINE[k].charAt(0).toUpperCase()}${PART_LINE[k].slice(1)}, against similar funds.`, read: `Higher is better: ${PART_HIGH[k]}.` });

/** The characters the popover shows for a tip (heading and every part), for the length checks of the tests. */
export const tipLength = (g: Glossary) => [g.label, g.what, ...(g.lines || []).map((l) => (typeof l === "string" ? l : `${l.k} ${l.t}`)), g.read, g.formula, g.note].filter(Boolean).join(" ").length;
