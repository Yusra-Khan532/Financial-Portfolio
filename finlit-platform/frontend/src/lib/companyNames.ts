// Task #660 (M14; the owner, 29 Dec 2026: "company names without Ltd or Limited", on the whole site; it replaces SW-15): a company is shown by its name
// without the legal ending. The names come from the server with it ("Reliance Industries Ltd"), in some eighty places, so it is taken off once, where
// every answer comes in (lib/api.ts), and only from the fields that name a company. A client of a deal, a filing's own words, the site's registered
// company and the legal pages keep what they say.

const ENDING = /[\s,]+(?:\(?(?:private|pvt)\.?\)?[\s,]+)?(?:limited|ltd)\.?\s*$/i;

/** "Reliance Industries Ltd" → "Reliance Industries"; "NSE Data & Analytics Private Limited" → "NSE Data & Analytics". Only at the end of a name. */
export const withoutLtd = (name: string): string => name.replace(ENDING, "") || name;

/** The fields that hold a company's name. "client" and "clientKey" of a deal are not among them: they are the filing's words, and the key of a filter. */
const NAME_FIELD = /^(?:name|names|company|companies|companyName|company_name|coName|fullName|shortName|longName|issuer|holding|holdings|leader|laggard|top|peers?|label)$/;

/** Takes the ending off the company names of an answer, in place, and gives the answer back. */
export function plainNames<T>(data: T): T {
  walk(data, "");
  return data;
}
function walk(node: unknown, field: string): void {
  if (!node || typeof node !== "object") return;
  if (Array.isArray(node)) {
    const named = NAME_FIELD.test(field) || field === "rows";      // "rows" of the company list are plain lists: [code, name, ...]
    for (let i = 0; i < node.length; i++) {
      const v: unknown = node[i];
      if (typeof v === "string") { if (named && v.length < 120 && ENDING.test(v)) node[i] = withoutLtd(v); }
      else walk(v, field);
    }
    return;
  }
  const o = node as Record<string, unknown>;
  for (const k of Object.keys(o)) {
    const v = o[k];
    if (typeof v === "string") { if (NAME_FIELD.test(k) && v.length < 120 && ENDING.test(v)) o[k] = withoutLtd(v); }
    else if (v && typeof v === "object") walk(v, k);
  }
}
