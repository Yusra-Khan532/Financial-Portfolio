// Task #492 (section 4, compare page only): one information button for every term on the page. It is the site's own (i) button and popover
// (components/Info.tsx: hover, focus and tap open it; Escape closes it; the popover is opaque and placed clear of the field it explains), with the page's
// plain-language text and a short example. Its look on this page (size, stroke, mint ring) is set in styles/fundcompare492.css under .fcx only.
import { Info } from "../../components/Info";

export type TipText = { label: string; what: string; eg?: string };

/** Plain words for each term on the compare page, each with a short example. */
export const TIPS = {
  nav: { label: "Latest NAV", what: "Net asset value: the price of one unit of the scheme, published by AMFI after each working day.", eg: "Example: a NAV of ₹96.51 means one unit costs about ₹96.51." },
  plan: { label: "plan and option", what: "Direct plans are bought from the fund house and cost less; Regular plans pay a distributor. Growth keeps gains in the NAV; IDCW pays some out.", eg: "Compare Direct with Direct and Regular with Regular." },
  history: { label: "NAV history", what: "Where the past NAVs used for the returns and the chart come from.", eg: "AMFI is the official source; a mirror is a copy of AMFI's data checked against it." },
  d1: { label: "1 day", what: "The change of the latest NAV against the NAV before it.", eg: "Example: −0.08% means ₹100 became ₹99.92 in a day." },
  y1: { label: "1-year return", what: "The total change in NAV over one year. Not a yearly rate.", eg: "Example: +1.85% means ₹100 became ₹101.85 over the year." },
  y5: { label: "5-year return, per year (CAGR)", what: "The steady yearly rate that turns the NAV of five years ago into today's NAV. Not the five-year total.", eg: "Example: 12% a year for 5 years is about +76% in total." },
  vol1y: { label: "volatility (1 year)", what: "How much the NAV moves from day to day, shown as a yearly figure. Higher means a bumpier ride.", eg: "Example: 10% is calmer than 15%." },
  vol3y: { label: "volatility (3 years)", what: "The same day-to-day swing measured over three years, as a yearly figure.", eg: "Example: 9.97% is calmer than 13.70%." },
  fall: { label: "largest fall", what: "The deepest drop of the NAV from a peak to a later low, on the full history the page has.", eg: "Example: −31% means ₹100 at the peak fell to ₹69 at the low." },
  score: { label: "Mutual Fund Score", what: "A 0 to 100 reading of the fund's past NAVs, costs and holdings against funds of the same category and plan. It describes the past; it is not a forecast.", eg: "A higher score does not mean higher future returns." },
  part: { label: "a part of the score", what: "Performance, Risk, Cost and Quality, each read against funds of the same category and plan. On every part a higher figure is better: on Risk it means a calmer ride, on Cost lower costs.", eg: "Example: Risk 81 (Strong) means smaller falls than most similar funds." },
  rank: { label: "rank in its category", what: "Where the fund's score places it among the scored funds of the same category and plan.", eg: "Example: 14 of 36 means 13 scored funds of that kind have a higher score." },
  aum: { label: "fund size (AUM)", what: "The money the scheme manages, all plans together, from AMFI's latest quarterly report.", eg: "Size is not a measure of quality." },
  ter: { label: "expense ratio", what: "The yearly cost taken from the scheme's assets, as a percent. It is already inside the NAV.", eg: "Example: 1% a year on ₹1,00,000 is about ₹1,000 a year." },
  overlap: { label: "overlap", what: "How much of two funds' money sits in the same stocks: for each stock both hold, the smaller of the two weights, added up.", eg: "Example: 40% overlap means 40% of each fund is in the same stocks at the same weights." },
  start: { label: "the ₹100 start", what: "Every scheme starts at ₹100 on the same date, so the lines show growth side by side whatever each NAV was.", eg: "Example: a line at ₹103 means ₹100 grew to ₹103." },
} satisfies Record<string, TipText>;

/** The (i) for a term: the site's popover with the page's own words. */
export function Tip({ t }: { t: TipText }) {
  return <Info g={{ key: "fcx-" + t.label, label: t.label, what: t.what, read: t.eg }} />;
}
