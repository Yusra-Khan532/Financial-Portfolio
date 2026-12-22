// A member's name as the site shows it (task #660). Kept on its own so the header can use it without loading the Dashboard's helpers.
const cap = (s: string) => (s ? s[0].toLocaleUpperCase("en-IN") + s.slice(1) : s);

/** Task #660 (N-13, SW-20): a member's name as typed, with each word capitalised when it was typed all in lower case ("pranjal jain" ->
 *  "Pranjal Jain"); a name with any capital in it ("D'Souza", "deSilva") is left as the member wrote it. */
export function personName(name?: string | null): string {
  const n = (name || "").trim().replace(/\s+/g, " ");
  return n && n === n.toLocaleLowerCase("en-IN") ? n.split(" ").map(cap).join(" ") : n;
}

/** The member's first name with a capital letter ("pranjal kumar" is "Pranjal"; the other letters stay as typed); the part of the email before the
 *  @ when no name was given; "" when neither exists. The Dashboard's greeting and the home page's phone door both use it (task #660, 01-6). */
export function firstName(name?: string | null, email?: string | null): string {
  const n = (name || "").trim().split(/\s+/)[0] || "";
  if (n) return cap(n);
  const e = (email || "").split("@")[0].split(/[._+-]/)[0].replace(/\d+/g, "");
  return cap(e);
}
