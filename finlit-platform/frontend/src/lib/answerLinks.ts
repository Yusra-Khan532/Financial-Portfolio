// Task #610 (owner, 7 Dec 2026: "why the links are been showing into chat ... seems too bad"): a web source in an AI answer arrives as a Markdown link,
// often in brackets ("([federalreserve.gov](https://www.federalreserve.gov/...))", the ChatGPT engine's citations), or as a bare address. The answer panel
// draws each as the source's name, a link that opens the page (components/AnswerText.tsx); Copy gives "name (address)". Only http and https addresses are links.
/** A Markdown link, with the brackets some engines put around it, or a bare web address. Groups: 1 the label, 2 the address of a Markdown link. */
export const LINK = /\(?\s*\[([^\]\n]{1,120})\]\((https?:\/\/[^\s()]+(?:\([^\s()]*\)[^\s()]*)*)\)\s*\)?|\bhttps?:\/\/[^\s<>()[\]"']+[^\s<>()[\]"'.,;:!?]/g;

// Owner, 7 Dec 2026: "don't show website link directly, we can only show the source name as hyperlink". So the label is the source's name
// ("Federal Reserve"), never its address or domain; the address shows only when the reader points at or opens the link.
const NAMES: Record<string, string> = {
  "federalreserve.gov": "Federal Reserve", "newyorkfed.org": "New York Fed", "ecb.europa.eu": "ECB", "bankofengland.co.uk": "Bank of England",
  "boj.or.jp": "Bank of Japan", "imf.org": "IMF", "worldbank.org": "World Bank", "bis.org": "BIS", "oecd.org": "OECD", "bls.gov": "US BLS",
  "bea.gov": "US BEA", "treasury.gov": "US Treasury", "sec.gov": "US SEC", "cmegroup.com": "CME Group", "rbi.org.in": "RBI", "sebi.gov.in": "SEBI",
  "nseindia.com": "NSE", "bseindia.com": "BSE", "amfiindia.com": "AMFI", "mospi.gov.in": "MoSPI", "pib.gov.in": "PIB", "incometax.gov.in": "Income Tax Dept",
  "indiabudget.gov.in": "Union Budget", "finmin.nic.in": "Finance Ministry", "gst.gov.in": "GST Portal", "npscra.nsdl.co.in": "NPS", "pfrda.org.in": "PFRDA",
  "irdai.gov.in": "IRDAI", "epfindia.gov.in": "EPFO", "economictimes.indiatimes.com": "Economic Times", "timesofindia.indiatimes.com": "Times of India",
  "livemint.com": "Mint", "business-standard.com": "Business Standard", "thehindubusinessline.com": "BusinessLine", "financialexpress.com": "Financial Express",
  "moneycontrol.com": "Moneycontrol", "ndtvprofit.com": "NDTV Profit", "cnbctv18.com": "CNBC-TV18", "thehindu.com": "The Hindu",
  "hindustantimes.com": "Hindustan Times", "indianexpress.com": "Indian Express", "reuters.com": "Reuters", "bloomberg.com": "Bloomberg",
  "ft.com": "Financial Times", "wsj.com": "WSJ", "cnbc.com": "CNBC", "apnews.com": "AP", "bbc.com": "BBC", "bbc.co.uk": "BBC", "nytimes.com": "NYT",
  "economist.com": "The Economist", "forbes.com": "Forbes", "investopedia.com": "Investopedia", "morningstar.com": "Morningstar",
  "morningstar.in": "Morningstar", "valueresearchonline.com": "Value Research", "screener.in": "Screener", "tradingeconomics.com": "Trading Economics",
  "wikipedia.org": "Wikipedia", "en.wikipedia.org": "Wikipedia", "finance.yahoo.com": "Yahoo Finance", "marketwatch.com": "MarketWatch",
};
const SUFFIX = new Set(["www", "com", "org", "net", "gov", "in", "co", "edu", "io", "uk", "nic", "ac", "info", "us", "int", "eu", "or", "jp", "au", "res"]);

/** The source's name for a web address: a known name, else the site's own name from its address ("moneycontrol.com" gives "Moneycontrol"). */
export function sourceName(url: string): string {
  let host = "";
  try { host = new URL(/^https?:\/\//i.test(url) ? url : `https://${url}`).hostname.toLowerCase().replace(/^www\./, ""); } catch { return "Source"; }
  for (let h = host; h.includes("."); h = h.slice(h.indexOf(".") + 1)) if (NAMES[h]) return NAMES[h];
  const parts = host.split(".").filter((p) => p && !SUFFIX.has(p));
  const word = parts[parts.length - 1] || "";
  if (!word) return "Source";
  return word.length <= 4 ? word.toUpperCase() : word.charAt(0).toUpperCase() + word.slice(1);
}

/** What the label shows: the link's own words when they name the source, else the source's name; never an address or a domain. */
export function linkLabel(label: string | undefined, url: string): string {
  const l = (label || "").trim();
  if (l && !/^(https?:\/\/|www\.)/i.test(l) && !/^[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(l)) return l;
  return sourceName(url);
}

/** The address a link may open: only an http or https page, normalised by the browser's URL parser, with no HTML meta-characters left in it;
 *  anything else gives null and stays plain text. */
export function safeHref(raw: string): string | null {
  let u: URL;
  try { u = new URL(raw); } catch { return null; }
  if (u.protocol !== "https:" && u.protocol !== "http:") return null;
  return u.href.replace(/[<>"'`\s]/g, "");
}

/** The answer as plain text for Copy: each link as "site (address)", without the brackets around it. */
export function plainLinks(text: string): string {
  return text.replace(LINK, (m, label: string | undefined, url: string | undefined) => {
    const href = url || m.trim();
    return ` ${linkLabel(label, href)} (${href})`;
  }).replace(/[ \t]{2,}/g, " ").replace(/ +([.,;:])/g, "$1");
}
