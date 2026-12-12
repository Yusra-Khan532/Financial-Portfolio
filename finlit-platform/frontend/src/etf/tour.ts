import type { TourStepDef } from "../components/PageTour";

// Task #656 ("Tour position"): the ETF page's tour, on the same placement code as SIP Pulse's. Each step describes what is there; a step whose part
// is not shown for this ETF is left out. It starts only from "Take the tour", at the right end of the section strip.
export const ETF_TOUR: TourStepDef[] = [
  { sel: "#etf-p-overview .etf-quote", title: "Price today", text: "The last closing price, the change from the previous close, and the date of that close." },
  { sel: "#etf-p-overview .etf-hchart", title: "Price chart", text: "Pick a range. Closing prices only: dividends are not included." },
  { sel: "#etf-strip", title: "Parts of this page", text: "Jump to any part. This strip stays with you while you scroll." },
  { sel: "#etf-p-key", title: "Key numbers", text: "The main numbers for this ETF in one place." },
  { sel: "#etf-p-returns", title: "Returns", text: "Price returns to the date of the last close. Payouts are not counted." },
  { sel: "#etf-p-risk .etf-grid3", title: "Risk, in plain words", text: "How much the price swings, its largest falls, and where it sits in its 52-week range." },
  { sel: "#h-nav", title: "NAV and premium", text: "The fund's NAV beside the exchange price, and how far apart the two are on the same day." },
  { sel: "#h-facts", title: "Key facts and data", text: "The ETF's facts, with each one's source where we have it. The disclaimer below gives the data's date and source." },
];
/** The bottom of what is sticky at the top for a target: the site header, plus the section strip for anything below the strip. */
export function etfTourInset(el: Element): number {
  const page = el.closest(".etf-detail") ?? document.querySelector(".etf-detail");
  const top = (page && parseFloat(getComputedStyle(page).getPropertyValue("--etf-top"))) || 64;
  const strip = document.getElementById("etf-strip");
  if (!strip || el === strip || !(strip.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)) return top;
  return top + strip.offsetHeight;
}
