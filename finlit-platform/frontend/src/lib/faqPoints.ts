// Task #445 (the team, 28 Nov 2026: "why in the answers provided so much blank space is there; make the answers in bullet points and use the blank space for
// every faq that is present across all the pages"): an answer's own sentences, one point each, for every Questions box on the site. Nothing is reworded,
// added or dropped: the points joined back with spaces are the answer as written.

/** Words that end in a full stop without ending the sentence ("e.g. the Nifty 50", "Rs. 500", "p. 5"). */
const ABBR = /(?:^|[\s(])(?:e\.g|i\.e|etc|vs|Rs|approx|incl|excl|p|pp|ltd|pvt|co|inc|st|mr|mrs|ms|dr|fig|cf|al|est|avg|max|min|govt|dept|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\.$/i;
/** A point shorter than this many words ("No.", "Yes.", "Gold only.") stays with the sentence after it, so a point always says something on its own. */
const MIN_WORDS = 3;

/** The answer's sentences, in order. A sentence ends at ".", "!" or "?" (with any closing quote or bracket after it) followed by a space and a capital
 *  letter, a digit or an opening quote, bracket or rupee sign; never inside a decimal ("1.5%"), after a known abbreviation, or before a lower-case word. */
export function sentencesOf(text: string): string[] {
  const t = text.replace(/\s+/g, " ").trim();
  if (!t) return [];
  const out: string[] = [];
  let start = 0;
  const re = /[.!?][”"’')\]]*(?= +[A-Z0-9“"‘(₹])/g;
  for (let m = re.exec(t); m; m = re.exec(t)) {
    const end = m.index + m[0].length;
    const head = t.slice(start, end);
    if (m[0][0] === "." && ABBR.test(head.slice(0, head.length - (m[0].length - 1)))) continue;
    out.push(head.trim());
    start = end;
  }
  out.push(t.slice(start).trim());
  return out.filter(Boolean);
}

const words = (s: string) => s.split(/\s+/).filter(Boolean).length;

/** The points of one answer: its sentences, a very short one joined to the next ("No. It shows what companies report." stays one point). One sentence
 *  gives one point: the caller shows it as a plain line. */
export function faqPoints(answer: string): string[] {
  const out: string[] = [];
  let carry = "";
  for (const s of sentencesOf(answer)) {
    const p = carry ? `${carry} ${s}` : s;
    if (words(p) < MIN_WORDS) { carry = p; continue; }
    out.push(p);
    carry = "";
  }
  if (carry) { if (out.length) out[out.length - 1] += " " + carry; else out.push(carry); }
  return out;
}
