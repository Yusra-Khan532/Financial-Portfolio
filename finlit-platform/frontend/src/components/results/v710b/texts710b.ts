// Task #710 part B: the i texts of the Industries and Calendar views, word for word from the pack's 02_i_button_texts.md (§9, §15–§25, §32). The seven
// Industries heading texts and "Results vs share prices" are the live page's own wording.
import type { TipBody } from "./Tip710";

export const TIPS: Record<string, TipBody> = {
  perf: { t: "How its companies did", b: "Each bar is the share of the group’s companies whose revenue, net profit or net margin improved on a year ago; the line on the bar marks half. Typical is the middle (median) company in this group; Market is the middle company of all listed companies this quarter. Gap is the difference in percentage points." },
  big: { t: "Biggest companies that declared", b: "The 5 largest companies in this group by market value that have declared. Growth is on the same quarter a year ago. Click a name to open it in the Companies list." },
  i_vs: { t: "Vs market", b: "Ahead: its typical company grew revenue and profit faster than the typical listed company. Behind: both slower. In line: in between." },
  i_rg: { t: "Revenue growth", b: "The typical company’s revenue growth on a year ago." },
  i_pg: { t: "Profit growth", b: "The typical company’s net profit growth on a year ago." },
  i_beat: { t: "Beat their industry", b: "The share of its declared companies with a Strong or Good result against their industry." },
  i_rot: { t: "Sector Rotation", b: "Its box on Sector Rotation: its price strength over the last few months and in recent weeks, against the average industry." },
  i_pulse: { t: "Sector Pulse", b: "Its state on Sector Pulse: how many of its stocks are rising together." },
  i_rp: { t: "Results and prices", b: "Whether the results and the share prices point the same way: Agree, Prices lag, Prices run ahead or Mixed." },
  i_rp2: { t: "Results vs share prices", b: "How the group’s results compare with the market, set against where its share prices stand on Sector Rotation.",
    rows: [["Agree", "both point the same way"], ["Prices lag", "results ahead, prices behind"], ["Prices run ahead", "prices ahead, results behind"], ["Mixed", "results about average"]] },
  i_all: { t: "What the labels mean", b: "Vs market: Ahead when the group’s typical company grew revenue and profit faster than the typical listed company, Behind when both slower. Beat industry: share of its companies with a Strong or Good result. Sector Rotation: its price strength lately against the average industry. Sector Pulse: how many of its stocks are rising together. Results and prices: whether the two point the same way." },
  cal: { t: "Results calendar", b: "Board-meeting dates for quarterly results, as announced to NSE and BSE. Select a day to see its companies.",
    rows: [["Green", "results out"], ["Amber", "meeting held, figures not out"], ["Blue", "meeting ahead"], ["Outline", "today"]] },
};
/** 02 §9: the title i; its first sentence ("42 industries and 5 sectors.") comes from the data. */
export const GROUPS_FOOT = "Reported figures from company filings to NSE; each group is compared with all listed companies this quarter.";
