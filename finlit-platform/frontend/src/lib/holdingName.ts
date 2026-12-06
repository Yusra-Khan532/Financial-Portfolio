// Task #389 PR B (developer file 32, Mix & overlap 2 and 9, Words W22/W23, fault 10 on the page side): the ONE place the MF (and ETF) pages turn the
// name sent with a holding inside a fund into what the page shows. The server sends `name` for each stock inside a fund: today the fund house's own
// text ("ITC LTD", "EQ - BHARTI AIRTEL LTD.", "HDFC Bank Limited"); once the backend sends the listed-company master's name (task #389 PR C, fault 10)
// that same field carries "ITC Ltd". Both go through here, so nothing else on the page changes when the backend does.
//   holdingName   the full name for titles and tooltips: no "EQ - " prefix, words in capitals written in name case, abbreviations kept in capitals
//                 (ITC, NTPC, NHPC, SRF, ONGC, SAIL, TCS, HPCL …), "of", "and", "the" lower case inside a name.
//   holdingShort  the short name for chips, tables and sentences (shortCo: no Ltd/Limited, long names cut to two or three words), with the few
//                 well-known short forms the market uses (Oil & Natural Gas Corporation → ONGC).
import { shortCo } from "../portfolio/shared/words";
import { displayName } from "./displayName";

/** Words that are abbreviations: the one list of lib/displayName (task #542 item 12), which this file used to keep for itself. */
export { ABBREV } from "./displayName";

/** Names whose usual short form is not their first words (the preview's map, keyed in lower case without Ltd/Limited). */
const SHORT_FORM: Record<string, string> = {
  "oil & natural gas corporation": "ONGC", "oil and natural gas corporation": "ONGC", "krishna institute of medical sciences": "KIMS",
  "adani ports & special economic zone": "Adani Ports", "adani ports and special economic zone": "Adani Ports", "hindustan petroleum corporation": "HPCL",
  "bharat petroleum corporation": "BPCL", "indian oil corporation": "Indian Oil", "godrej consumer products": "Godrej Consumer",
  "kalpataru projects international": "Kalpataru Projects", "honeywell automation india": "Honeywell Automation", "sun pharmaceutical industries": "Sun Pharma",
  "dr. reddy's laboratories": "Dr. Reddy's", "go digit general insurance": "Go Digit", "cholamandalam investment and finance": "Cholamandalam Finance",
  "cholamandalam investment & finance": "Cholamandalam Finance", "navin fluorine international": "Navin Fluorine", "tata consultancy services": "TCS",
  "info edge (india)": "Info Edge", "colgate palmolive (india)": "Colgate-Palmolive", "steel authority of india": "SAIL", "larsen & toubro": "Larsen & Toubro",
  "amazon com inc": "Amazon", "alphabet inc a": "Alphabet", "alphabet inc": "Alphabet", "microsoft corp": "Microsoft", "netflix inc": "Netflix",
};

/** The full name, cleaned: "EQ - BHARTI AIRTEL LTD." → "Bharti Airtel Ltd"; "Itc Limited" → "ITC Limited"; "Bank Of Baroda" → "Bank of Baroda".
 *  The case is lib/displayName's (task #542 item 12); this adds only what a fund file puts round a name (the "EQ - " prefix, a closing full stop). */
export function holdingName(raw: string | null | undefined): string {
  return displayName(String(raw ?? "").replace(/\s+/g, " ").trim().replace(/^EQ\s*-\s*/i, "").replace(/\.$/, "").trim());
}

/** The short name for a chip, a table row or a sentence: "HDFC Bank Limited" → "HDFC Bank"; "OIL AND NATURAL GAS CORPORATION LTD" → "ONGC". */
export function holdingShort(raw: string | null | undefined, symbol = ""): string {
  const full = holdingName(raw);
  if (!full) return symbol;
  const key = full.replace(/[\s,]+(Ltd\.?|Limited|Company)$/i, "").trim().toLowerCase();
  if (SHORT_FORM[key]) return SHORT_FORM[key];
  let s = shortCo(full.replace(/\s+(Inc|Corp|Plc)\.?(\s+[A-Z])?$/, ""), symbol);
  // a name cut short at the source ("ADANI PORTS AND SPECIAL ECONO") never ends on a joining word
  while (/\s(and|of|the|for|&)$/i.test(s)) s = s.replace(/\s\S+$/, "");
  return s || symbol;
}
