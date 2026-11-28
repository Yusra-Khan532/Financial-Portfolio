// Task #432 (rework, 29 Nov 2026): the page references an AI summary point may end with, read the same way on the page (chips) and in the PDF
// (held on one line). The backend's citation check (concall/api.py PAGE_REF) accepts the same forms:
//   "(p. 5)", "(pp. 5, 7)", "(pp. 5-7)", "(p. 5, p. 10)", "(p. 10 and p. 47)", "(pp. 5, 7 and 9)".
// The founder's check found "(p. 5, p. 10)" shown as plain text: the old pattern allowed only one "p." at the start.

const ITEM = String.raw`(?:pp?\.\s*)?\d+(?:\s*[-–]\s*\d+)?`;
const SEP = String.raw`\s*(?:,|and|&amp;|&)\s*`;
/** A whole reference in brackets: one or more page items, the first with "p." or "pp.". */
export const PAGE_REF = new RegExp(String.raw`\((pp?\.\s*\d+(?:\s*[-–]\s*\d+)?(?:${SEP}${ITEM})*)\)`, "g");

/** The pages of a reference's inside, each as its own label: "p. 5, p. 10" -> ["p. 5", "p. 10"]; "pp. 5-7" -> ["pp. 5–7"]; "pp. 5, 7" -> ["p. 5", "p. 7"]. */
export function pageItems(inner: string): string[] {
  const out: string[] = [];
  for (const m of inner.matchAll(/(\d+)(?:\s*[-–]\s*(\d+))?/g)) out.push(m[2] ? `pp. ${m[1]}–${m[2]}` : `p. ${m[1]}`);
  return out;
}
