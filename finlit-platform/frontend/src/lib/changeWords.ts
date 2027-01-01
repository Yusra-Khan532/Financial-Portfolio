// 25 Dec 2026 (company report scan): a change between two figures where one of them is a loss. A percentage off a loss reads wrongly ("+27.2%" for a loss that
// got smaller, "fell 690.7%" for one that got bigger), so the words say what happened. One helper for every table and tile of the report.
export type Change = { text: string; tone: "up" | "down" | "flat"; pct: number | null };
type N = number | null | undefined;

export function lossWords(now: N, before: N): Change | null {
  if (now == null || before == null || !Number.isFinite(now) || !Number.isFinite(before)) return null;
  if (before > 0 && now >= 0) return null;                       // an ordinary percentage
  if (before >= 0 && now < 0) return { text: "Turned to a loss", tone: "down", pct: null };
  if (before < 0 && now >= 0) return { text: "Back to profit", tone: "up", pct: null };
  if (before < 0 && now < 0) return Math.abs(now - before) < 1e-9 ? { text: "Same loss", tone: "flat", pct: null }
    : now > before ? { text: "Loss narrowed", tone: "up", pct: null } : { text: "Loss widened", tone: "down", pct: null };
  return null;                                                    // from exactly zero: nothing to compare with
}
/** The lines that can turn into a loss. */
export const LOSS_ROWS = new Set(["operating_profit", "profit_before_tax", "net_profit", "eps", "net_cash_flow", "free_cash_flow", "operating"]);

/** Indian commas in a sentence that came with a bare number ("1539.34 Cr" → "1,539.34 Cr"); years and short numbers are left alone. */
export const indian = (t: string): string => t.replace(/(^|[^\d,.])(\d{4,})(\.\d+)?(?=\s?(?:Cr|crore|lakh|shares))/g, (_, a: string, n: string, d = "") => a + Number(n).toLocaleString("en-IN") + d);

/** A cash line that is below zero in one of the two years: words, never a percentage. */
export function cashWords(now: N, before: N): string | null {
  if (now == null || before == null || (before > 0 && now > 0)) return null;
  return before > 0 && now <= 0 ? "Turned negative" : before <= 0 && now > 0 ? "Turned positive" : now > before ? "Less negative" : now < before ? "More negative" : null;
}

/** "HBL Engineering's" but "Lenskart Solutions'": the possessive of a name, and the same repair for a sentence that came from the server ("Banks's"). */
export const own = (name: string): string => name + (/s$/i.test(name) ? "'" : "'s");
export const fixOwn = (t: string): string => t.replace(/(s)'s\b/g, "$1'");

/** A shareholder's name as people write it: "SBI Mutual Fund", not "Sbi Mutual Fund" or "SBI MUTUAL FUND". */
const CAPS = new Set("SBI HDFC ICICI LIC UTI DSP HSBC JM PGIM ITI BNP IDFC IDBI NPS AIA BOI LLP LP PLC II III IV UK US USA UAE GIC PPFAS QSIF ETF NV AG SA PTE FPI MF AMC LLC VI VII VIII IX XV YC DF GW".split(" ")), LOW = new Set("of and the for in on".split(" "));
export const holderName = (n: string): string => n.trim().split(/\s+/).map((w, i) => { const u = w.toUpperCase().replace(/[^A-Z]/g, ""); if (CAPS.has(u)) return w.toUpperCase(); if (i && LOW.has(w.toLowerCase())) return w.toLowerCase(); return w === w.toUpperCase() || w === w.toLowerCase() ? w.toLowerCase().replace(/(^|[-(.&])([a-z])/g, (_, a, b) => a + b.toUpperCase()) : w; }).join(" ");
/** 25 Dec 2026: "E-Retail/ E- Commerce" from the exchange's list reads "E-Retail / E-Commerce". */
export const tidyClass = (t: string): string => t.replace(/\bE- (?=[A-Z])/g, "E-").replace(/(\S)\/ (?=\S)/g, "$1 / ");
/** A company the data names in capitals ("ETERNAL Ltd") when the word is a name, not initials: six letters or more with vowels among them. */
export const calmCaps = (n: string): string => n.replace(/\b[A-Z]{6,}\b/g, (w) => (/[AEIOU].*[AEIOU]/.test(w) ? w[0] + w.slice(1).toLowerCase() : w));
/** "investor presentation (16 Dec), investor presentation (16 Dec)." says one thing once. */
export const onceEach = (t: string): string => t.replace(/([^:,.;]{12,}?)(?:, \1)+(?=[,.;]|$)/g, "$1").replace(/(: |, )([^,:;]{12,}), \2(?=[,.;]|$)/g, "$1$2");
/** A numbered list that lost its line breaks ("inter alia:1. approved", "2026; and2. passed"). */
export const listGaps = (t: string): string => t.replace(/([:;])(?=\d\. ?[a-zA-Z])/g, "$1 ").replace(/\band(?=\d\. )/g, "and ");
/** The words of the report, not the trade's short forms: FII and DII are "Foreign institutions" and "Domestic institutions" everywhere else on the page. */
export const plainWords = (t: string): string => t.replace(/\bFII holding\b/g, "Foreign institutions' holding").replace(/\bDII holding\b/g, "Domestic institutions' holding").replace(/\bFinEdge\b/g, (_w, i: number) => (i === 0 ? "The data provider" : "the data provider"));
/** A minus sign for a hyphen typed before a figure ("-82.1%" from the server reads "−82.1%"). A range ("2-3") or a word ("one-off") is left alone. */
export const minus = (t: string): string => t.replace(/(^|[\s(:,])-(?=₹?\d)/g, "$1\u2212");

/** The same names inside a sentence from the server ("Sbi Mutual Fund Schemes cut its stake"): only words that are nothing else in English. */
const INSIDE = /\b(Sbi|Hdfc|Icici|Lic|Uti|Dsp|Hsbc|Pgim|Bnp|Idfc|Idbi|Nps|Ppfas|Gic|Amc)\b/g;
export const fixCaps = (t: string): string => t.replace(INSIDE, (w) => w.toUpperCase());
