// Task #616 (pack 13): 13 Learn and 14 Shortcuts. Learn (half): the term of the day from the glossary (the same word as the header's Word of the Day),
// its formula and where to find it on FinLit, and the next thing to learn for the member's persona. Shortcuts (off by default; every one is also in the
// top menu): Alerts, the screener, Stress Lab, the DCF calculator, Compare companies and the glossary, each with one real line. Describes; never advice.
import type { FdPerson } from "./fdLayout";

/** The next thing to learn for each persona: a page of the site's own Learn, named by its own title. A layout changed by hand ("own") takes the default's. */
export const NEXT: Record<FdPerson, { label: string; href: string }> = {
  start: { label: "What FinLit Prism measures", href: "/prism" },
  long: { label: "How to use Sector Pulse", href: "/learn/sector-signals" },
  daily: { label: "How to use Sector Rotation", href: "/learn/sector-rotation" },
  funds: { label: "FinLit Learn: sector, industry and economy docs", href: "/learn" },
  research: { label: "How to use Sector Pulse", href: "/learn/sector-signals" },
  income: { label: "FinLit Learn: sector, industry and economy docs", href: "/learn" },
};
export const nextFor = (person: string) => NEXT[(person in NEXT ? person : "long") as FdPerson];

/** "Private equity and buyouts" from the glossary's topic ("private equity and buyouts"). */
export const capFirst = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);

const n0 = (n: number) => n.toLocaleString("en-IN");
export type Tile = { icon: "bell" | "filter" | "shield" | "calculator" | "compare" | "book"; name: string; line: string; href: string };
/** The six shortcuts (pack 13's order), each with a line from the member's own data where there is one. */
export function tiles(own: { alerts: number | null; companies: number | null; terms: number | null }): Tile[] {
  return [
    { icon: "bell", name: "Alerts", href: "/alerts", line: own.alerts == null ? "Price, score and filing alerts" : own.alerts === 0 ? "None set by you yet" : `${n0(own.alerts)} set by you` },
    { icon: "filter", name: "Screener", href: "/screener", line: own.companies ? `Narrow ${n0(own.companies)} companies` : "Narrow every listed company" },
    { icon: "shield", name: "Stress Lab", href: "/research/stress-lab", line: "Crude, rupee and rate shocks" },
    { icon: "calculator", name: "DCF calculator", href: "/dcf-calculator", line: "Value from your assumptions" },
    { icon: "compare", name: "Compare companies", href: "/compare", line: "Side by side" },
    { icon: "book", name: "Glossary", href: "/glossary", line: own.terms ? `${n0(own.terms)} terms in plain words` : "Terms in plain words" },
  ];
}
