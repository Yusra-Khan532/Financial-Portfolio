// A member's name as the site shows it (task #660). Kept on its own so the header can use it without loading the Dashboard's helpers.
const cap = (s: string) => (s ? s[0].toLocaleUpperCase("en-IN") + s.slice(1) : s);

/** Task #660 (N-13, SW-20): a member's name as typed, with each word capitalised when it was typed all in lower case ("pranjal jain" ->
 *  "Pranjal Jain"); a name with any capital in it ("D'Souza", "deSilva") is left as the member wrote it. */
export function personName(name?: string | null): string {
  const n = (name || "").trim().replace(/\s+/g, " ");
  return n && n === n.toLocaleLowerCase("en-IN") ? n.split(" ").map(cap).join(" ") : n;
}
