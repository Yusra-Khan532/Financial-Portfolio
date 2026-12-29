// Task #542 (dev pack 5.4.2, item 12): the ONE display helper for fund and company names that come from data in capitals ("SBI HEALTHCARE OPPORTUNITIES
// FUND", "ICICI PRUDENTIAL SILVER ETF", "LINDE INDIA", "ADANI PORTS AND SPECIAL ECO…"). It writes them in title case and keeps the short forms the market
// writes in capitals (SBI, ICICI, HDFC, UTI, IDFC, LIC, DSP, HSBC, PGIM, ETF, PSU, IT, ITC, NTPC …) and the two it writes in mixed case (FoF, BeES).
// "of", "and" and "the" inside a name read lower case (portfolio/shared nameCase, task #388). A name that already has lower-case letters is the company's
// or fund house's own spelling and is kept, except that a known short form written "Itc" or "Hdfc" is put back in capitals. Codes (SILVERBEES, TCS) are
// never passed through here: only names. Before, five helpers did this, each with its own list (lib/ipoCalendar titleCase, lib/dashboard titleCase,
// lib/mfKeyFigs tidyName, lib/holdingName, portfolio nameCase), and the fund and ETF lists printed the names as the data had them.
import { nameCase } from "../portfolio/shared/words";

/** Words that are short forms: they stay in capitals whatever case the data used. Fund houses, banks and index words first, then listed companies. */
export const ABBREV = new Set(("SBI ICICI HDFC UTI IDFC LIC DSP HSBC PGIM PPFAS JM WOC NJ BOI ETF ETFS PSU IT ITI ELSS IDCW FMCG ESG MNC US NRI CPSE PSE BFSI AMC " +
  "ITC NHPC NTPC SRF LNG ONGC GAIL IRCTC NMDC BHEL PI KPR CMS ABB MRF UPL ACC BEL BPCL HPCL IOC IGL MGL NCC RBL HCL TCS AU " +
  "ESAB RHI CG KEI JSW JK SKF ZF TTK EID GE TD T&D IPCA SBFC CSB PB DLF PVR IRB MOIL NBCC SJVN RVNL IRFC HUDCO REC PFC BSE CDSL MCX CAMS HAL BDL GRSE DCB IIFL LG " +
  "MIM BLW KFIN NSE CESC GMR IEX LTIM TVS DOMS PNB IDBI UCO BOB AIA VIP KNR PNC EPL PTC GHCL TTML ZEE NLC MMTC KIMS SAIL INOX ICRA CRISIL NIIT MTAR " +
  "LT BSES CCL GNFC GSFC GSPL KEC NOCIL PCBL RITES SIS TBO IREDA").split(" "));
/** Short forms the market writes in mixed case. */
const MIXED: Record<string, string> = { FOF: "FoF", BEES: "BeES" };
/** Short forms that are also ordinary words or name parts in mixed case ("It", "Au", "Ge"): a mixed-case name keeps them as written. */
const KEEP_IN_MIXED = /^(Ltd|It|Lt|Pi|Au|Ge|Cg|Jk|Lg|Pb|Td|Us|Aia|Vip|Zee)$/;

/** One word written in capitals in name case, unless it is a short form ("BANK" → "Bank", "(INDIA)" → "(India)", "AUTO-COMPONENTS" → "Auto-Components"). */
function wordCase(w: string): string {
  const bare = w.replace(/[().,]/g, "");
  if (MIXED[bare]) return w.replace(bare, MIXED[bare]);
  if (ABBREV.has(bare)) return w;
  return w.toLowerCase().replace(/(^|[-(&./])(\p{L})/gu, (_, p: string, c: string) => p + c.toUpperCase());
}

/** True when a name is written all in capitals (at least three capital letters in a row and no lower-case letter). */
export const isShouting = (s: string): boolean => s === s.toUpperCase() && /\p{Lu}{3}/u.test(s);

/** A fund or company name for display: "SBI HEALTHCARE OPPORTUNITIES FUND" → "SBI Healthcare Opportunities Fund", "ICICI PRUDENTIAL SILVER ETF" →
 *  "ICICI Prudential Silver ETF", "NIPPON INDIA ETF NIFTY BEES" → "Nippon India ETF Nifty BeES", "Bank Of Baroda" → "Bank of Baroda". */
export function displayName(raw: string | null | undefined): string {
  const n = String(raw ?? "").replace(/\s+/g, " ").trim();
  if (!n) return "";
  const shouting = isShouting(n);
  const out = n.split(" ").map((w) => {
    if (shouting) return wordCase(w);
    const up = w.toUpperCase();
    if (MIXED[up]) return MIXED[up];
    return ABBREV.has(up) && /^\p{Lu}\p{Ll}+$/u.test(w) && !KEEP_IN_MIXED.test(w) ? up : w;
  }).join(" ");
  return ltdName(nameCase(out));
}

/** Task #660 L (SW-15, "'Ltd' vs 'Limited'"): a company name ends in "Ltd", as the exchange lists it ("Reliance Industries Ltd"), also when the
 *  source (an IPO filing, an AMFI holdings file) wrote "Limited" or "Ltd.". Only the end of a name: words inside it and quoted filing text stay as filed. */
export const ltdName = (name: string): string => name.replace(/\s+(Limited|Ltd\.)$/i, " Ltd");

/** Task #660 (P17): a fund's name on a list, without AMFI's bracket about segregated portfolios ("(Existing Number of Segregated Portfolios - 1)"), which
 *  made one name six lines tall. The fund's own page keeps the full name. */
export const fundListName = (raw: string | null | undefined): string => displayName(String(raw ?? "").replace(/\s*[([][^()[\]]*segregated portfolio[^()[\]]*[)\]]/gi, ""));
