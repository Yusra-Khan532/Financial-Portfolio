// Task #610 (owner, 7 Dec 2026: "why the links are been showing into chat ... seems too bad"): a web source in an AI answer arrives as a Markdown link,
// often in brackets ("([federalreserve.gov](https://www.federalreserve.gov/...))", the ChatGPT engine's citations), or as a bare address. The answer panel
// draws each as a small source label that opens the page (components/AnswerText.tsx); Copy gives "site (address)". Only http and https addresses are links.
/** A Markdown link, with the brackets some engines put around it, or a bare web address. Groups: 1 the label, 2 the address of a Markdown link. */
export const LINK = /\(?\s*\[([^\]\n]{1,120})\]\((https?:\/\/[^\s()]+(?:\([^\s()]*\)[^\s()]*)*)\)\s*\)?|\bhttps?:\/\/[^\s<>()[\]"']+[^\s<>()[\]"'.,;:!?]/g;

/** What the label shows: the link's own words, or the site's name when the words are only the address. */
export function linkLabel(label: string | undefined, url: string): string {
  const l = (label || "").trim();
  if (l && !/^https?:\/\//i.test(l) && !/^www\./i.test(l)) return l;
  try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return l || url; }
}

/** The answer as plain text for Copy: each link as "site (address)", without the brackets around it. */
export function plainLinks(text: string): string {
  return text.replace(LINK, (m, label: string | undefined, url: string | undefined) => {
    const href = url || m.trim();
    return ` ${linkLabel(label, href)} (${href})`;
  }).replace(/[ \t]{2,}/g, " ").replace(/ +([.,;:])/g, "$1");
}
