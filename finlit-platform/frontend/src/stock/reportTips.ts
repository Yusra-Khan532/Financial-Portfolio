// Task #660 (13 Dec v2 pack, rows 13-i1, 13-i2, 13-i3, 13-i5): the company report's short explanations behind the shared i button (components/Info.tsx
// Info), for figures that had only a hover title or nothing. Describes, never advises.
import type { Glossary } from "../lib/api";
import { SIZE_RULE_TEXT } from "../lib/capBuckets";

/** 52W high / 52W low (the price box). The figure is NSE's 52-week high and low (or the highest and lowest close when NSE sends none). */
export const TIP_52W: Glossary = { key: "range52", label: "52W high and low", what: "The highest and lowest price of the share in the last 52 weeks." };
/** Market cap in the header: the size band it is put in (lib/capBuckets, the one source of the four sizes). */
export const TIP_CAP: Glossary = { key: "cap-size", label: "market cap size", what: `FinLit's four sizes: ${SIZE_RULE_TEXT}.` };
/** The Macro sector › Sector › Industry › Basic industry path. */
export const TIP_CLASS: Glossary = { key: "nse-class", label: "NSE classification", what: "NSE's own classification of the company: macro sector, sector, industry and basic industry." };
/** "Flags · n" over the results tables. */
export const TIP_FLAGS: Glossary = { key: "pl-flags", label: "flags", what: "Revenue or profit comparisons worth a closer look." };
