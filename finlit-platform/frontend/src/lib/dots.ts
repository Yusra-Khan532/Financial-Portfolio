// Task #599: every part of a list that comes after a " · " starts with a capital letter ("200+ Ratios free · Baskets from Equity Portfolio · Custom
// ratios from Gold"), across the site. Fixed wording is written that way; parts made while the page runs go through capFirst (or afterDot, for a list
// about to be joined with " · ") so the text after each dot starts with a capital.
/** The text with its first letter in capitals (only a lowercase a-z is changed, so numbers, symbols and names stay as they are); null and undefined give "". */
export const capFirst = (x: unknown): string => (x == null || x === false ? "" : String(x).replace(/^(\s*)([a-z])/, (_, s: string, c: string) => s + c.toUpperCase()));
/** For list.map(afterDot).join(" · "): every part after the first gets a capital first letter; the first part is left exactly as it was. */
export const afterDot = (x: unknown, i: number): unknown => (i ? capFirst(x) : x);
