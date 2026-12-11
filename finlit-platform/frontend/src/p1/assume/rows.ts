// Task #621, pack 05 (What this number assumes): the rows for Profit and revenue forecasting and Reverse valuation. Every figure is taken from the
// same state the page draws (the estimate the page shows; the inputs and the solved answer of Reverse valuation) and formatted with the page's own
// formatters, so a panel figure always equals the page's. Values the member typed are marked "(your input)". (Stress Lab builds its rows inside
// stress/stressLab.js, from the same run its result shows.) None of them names a weight, a cut-off or a look-back length (FORBIDDEN, assume.ts).
import { KIND_LABEL, signedPct, type Outlook } from "../../lib/outlook";
import { fmtCr } from "../../lib/outlookChart";
import { LEAVES_OUT, YOURS, type Row } from "./assume";

/** Profit and revenue forecasting: null while there is no estimate to describe (the page says why on its own). */
export function outlookRows(d: Outlook): Row[] | null {
  const f = d.forecast, rate = d.rate.ratePct;
  if (!f.available || !f.base || !f.years.length || rate == null) return null;
  const what = d.kind === "profit" ? "net profit" : "revenue", y0 = f.years[0], yN = f.years[f.years.length - 1], many = f.years.length > 1;
  const rateTxt = signedPct(rate, 2), name = d.name || d.symbol;
  const from = d.mode === "custom" ? `Your growth rates ${YOURS}` : d.kind === "profit" ? "The company’s own past growth, its sector’s and its profit margin trend" : "The company’s own past growth and its sector’s";
  return [
    { label: "Starts from", value: `${name}’s reported ${what} for ${f.base.period}, ${String(d.statement || "consolidated").toLowerCase()} statements: ${fmtCr(f.base.valueCr)}.` },
    { label: "Changes", value: `${from}, combined into one yearly growth rate of ${rateTxt}, applied to each year from ${y0.period}${many ? ` to ${yN.period}` : ""}: ${fmtCr(y0.valueCr)} for ${y0.period}${many ? `, ${fmtCr(yN.valueCr)} for ${yN.period}` : ""}.` },
    { label: "Holds the same", value: `That rate in every estimate year (${rateTxt}), and the company’s businesses as reported for ${f.base.period}.` },
    { label: "Leaves out", value: LEAVES_OUT.outlook },
    { label: "Data to", value: `Latest reported year ${d.asOf.yearly ?? f.base.period} · ${KIND_LABEL[d.kind].toLowerCase()} estimate` },
  ];
}

/** Reverse valuation: what the page holds once today's price is solved (the inputs as used, the answer, and which inputs the member changed). */
export type ReverseState = {
  name: string; price: number; priceAsOf: string | null; marketCap: number | null; netDebt: number; netDebtPeriod: string | null; shares: number;
  period: string; mode: "growth" | "margin" | "multiple" | "return"; need: number; reqLabel: string; reqUnit: string;
  /** the inputs with the solved one filled in (solvedInputs) */
  s: { rev0: number; margin0: number; marginN: number; g: number; exitMultiple: number; r: number; years: number; taxPct: number; depPct: number; capexPct: number; nwcPct: number };
  terminal: "multiple" | "perpetuity"; termG: string; growthPath: "steady" | "fade"; marginPath: "straight" | "scurve";
  /** inputs the member set away from the company's own figures and the page's defaults */
  yours: Partial<Record<"rev0" | "margin0" | "marginN" | "g" | "exitMultiple" | "r" | "years" | "taxPct" | "depPct" | "capexPct" | "nwcPct", boolean>>;
  /** the page's own formatters */
  f1: (v: number | null | undefined, d?: number) => string; rs: (v: number | null | undefined, d?: number) => string; day: (iso: string) => string;
};

export function reverseRows(x: ReverseState): Row[] {
  const { s, f1, rs } = x, N = s.years;
  const solvedField = { growth: "g", margin: "marginN", multiple: "exitMultiple", return: "r" }[x.mode];
  const mark = (k: keyof ReverseState["yours"]) => (k === solvedField ? " (solved)" : x.yours[k] ? ` ${YOURS}` : "");
  const after = x.terminal === "multiple" ? `valued at ${f1(s.exitMultiple)}x EBITDA after year ${N}${mark("exitMultiple")}` : `growing ${x.termG}% a year for good after year ${N} ${YOURS}`;
  return [
    { label: "Starts from", value: `${x.name}’s reported revenue for ${x.period}, ${rs(s.rev0)} Cr${mark("rev0")}, at an EBITDA margin of ${f1(s.margin0)}%${mark("margin0")}; today’s price ${rs(x.price, 2)} (market value ${rs(x.marketCap)} Cr).` },
    { label: "Changes", value: `Revenue grows ${f1(s.g)}% a year${mark("g")} for ${N} years${mark("years")}${x.growthPath === "fade" ? ", fading" : ""}; the EBITDA margin moves to ${f1(s.marginN)}%${mark("marginN")}${x.marginPath === "scurve" ? " along an S-curve" : ""}; the business is ${after}; future cash is discounted at ${f1(s.r)}% a year${mark("r")}. ${x.reqLabel}: ${f1(x.need)}${x.reqUnit}.` },
    { label: "Holds the same", value: `The share count (${f1(x.shares, 2)} crore), net debt (${rs(x.netDebt)} Cr), tax on operating profit ${f1(s.taxPct, 0)}%${mark("taxPct")}, depreciation ${f1(s.depPct, 0)}%${mark("depPct")} and capital spending ${f1(s.capexPct, 0)}%${mark("capexPct")} of revenue, and working capital ${f1(s.nwcPct, 0)}%${mark("nwcPct")} of each extra rupee of revenue, in every year.` },
    { label: "Leaves out", value: LEAVES_OUT.reverse },
    { label: "Data to", value: `${x.priceAsOf ? `Price of ${x.day(x.priceAsOf.slice(0, 10))} · reported` : "Reported"} figures to ${x.period}${x.netDebtPeriod ? ` · net debt ${x.netDebtPeriod}` : ""}` },
  ];
}
