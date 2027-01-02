// Task #716: every word of the IPO dashboard, from the team's pack (src/config/content.js), in one place. Rules kept from the pack and the site:
// information only (no buy, sell, "apply now" or recommendation wording, and no line that tells anyone to apply); GMP always labelled unofficial,
// with InvestorGain named; "IPO", never the plural (task #544). Where the pack's words had to change for those rules, the change is noted.
import type { Status, TabKey } from "./model";

export const STATUS: Record<Status | "listed", { label: string; color: string; tint: string }> = {
  upcoming: { label: "Upcoming", color: "var(--ipd-info)", tint: "var(--ipd-infoT)" },
  open: { label: "Open now", color: "var(--ipd-pos)", tint: "var(--ipd-posT)" },
  closed: { label: "Closed · listing soon", color: "var(--ipd-warn)", tint: "var(--ipd-warnT)" },
  listed: { label: "Listed", color: "var(--ipd-acc)", tint: "var(--ipd-accT)" },
};

// Titles: the pack's "Open IPOs" etc. read "IPO" (task #544: never "IPOs"). The Open blurb: the pack's "Apply through your broker or bank" told the
// reader to apply; it now says where applications go, which only describes.
export const TABS: { key: TabKey; label: string; title: string; blurb: string }[] = [
  { key: "open", label: "Open", title: "Open IPO", blurb: "Taking applications now. Applications go through a broker or bank; FinLit shows information only." },
  { key: "upcoming", label: "Upcoming", title: "Upcoming IPO", blurb: "Dates and price band are announced; bidding has not started." },
  { key: "closed", label: "Closed", title: "Closed IPO", blurb: "Bidding is over. Allotment comes first, then listing." },
  { key: "listed", label: "Listed", title: "Recently listed IPO", blurb: "Listed in the last 30 days, and how each one did on listing day." },
];

/** What an empty tab says when no filter is on: why it is empty, in plain words. */
export const EMPTY: Record<TabKey, string> = {
  open: "No IPO is open for bidding today (India time).",
  upcoming: "No IPO has announced dates that start after today yet.",
  closed: "No issue is between its closing day and its listing right now.",
  listed: "No IPO has listed in the last 30 days.",
};

export const GMP_NOTE = "GMP (grey-market premium) is as InvestorGain recorded it: an informal, unofficial price from the grey market, not an exchange or company figure. Describes; not a forecast or advice.";
export const GMP_BOX = "An informal grey-market price as InvestorGain recorded it. Not an exchange or company figure, and not a forecast.";

export const FAQ: [string, string][] = [
  ["What does this page show?", "Issues that are open now, coming up and recently listed, updated automatically from exchange data, with dates, price band, issue size and status. Every IPO since 2020 is under Listed."],
  ["What is the difference between Mainboard and SME?", "Mainboard issues list on the main NSE/BSE boards. SME issues are smaller companies on the SME platforms, with much bigger lot sizes — so the minimum amount is usually above ₹1 lakh."],
  ["What does “Subscribed 21.14x” mean?", "Investors bid for 21.14 times the shares on offer. 1x means every share on offer was bid for once."],
  ["What is GMP?", "Grey-market premium: an informal, unofficial price from the grey market, as InvestorGain recorded it. It is not an exchange or company figure, and it is not a forecast."],
  ["Can I apply for an IPO here?", "No. FinLit shows information only. Applications go through a broker or bank (ASBA/UPI)."],
];

export const DISCLAIMER = "Source: exchange data and the offer documents; issue facts from the data provider. GMP is as InvestorGain recorded it: informal and unofficial, not an exchange or company figure. Describes; not a forecast or advice. Information only, not investment advice.";
export const GMP_SOURCE_URL = "https://www.investorgain.com/";
