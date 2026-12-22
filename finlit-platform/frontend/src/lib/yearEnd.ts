// #899 (22 Dec 2026, the coordinator's decision): the server names a year by the calendar year it ends in, as the company names it (the year to
// Sep 2026 is FY26; to Mar 2026 is FY26 as before). Beside every year that does not end in March the page shows its end ("year to Sep 2026"),
// so a reader comparing with March-year peers sees that the two FY26s are not the same twelve months.
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function parts(end?: string | null): [number, number] | null {
  const m = /^(\d{4})-(\d{2})-\d{2}/.exec(String(end ?? ""));
  if (!m) return null;
  const month = Number(m[2]);
  return month >= 1 && month <= 12 ? [Number(m[1]), month] : null;
}

/** "Sep 2026" for a year that ends in a month other than March; null for March or no date. */
export function yearEndOf(end?: string | null): string | null {
  const p = parts(end);
  return p && p[1] !== 3 ? `${MON[p[1] - 1]} ${p[0]}` : null;
}

/** One "year to <Mon YYYY>" per column, or null when every year ends in March (nothing is added then). A moved year end names every column. */
export function yearEnds(ends?: (string | null | undefined)[] | null): string[] | null {
  if (!ends || !ends.some((e) => yearEndOf(e))) return null;
  return ends.map((e) => { const p = parts(e); return p ? `year to ${MON[p[1] - 1]} ${p[0]}` : ""; });
}

/** One line under a section of yearly figures when the company's latest year does not end in March; null otherwise. */
export function yearEndNote(periods: string[], ends?: (string | null | undefined)[] | null): string | null {
  const last = (ends || []).length - 1;
  const p = last >= 0 ? parts((ends || [])[last]) : null;
  if (!p || p[1] === 3 || !periods[last]) return null;
  return `This company's financial year ends in ${MONTH[p[1] - 1]}, not March: each year is named by the year it ends in (${periods[last]} is the year to ${MON[p[1] - 1]} ${p[0]}).`;
}
