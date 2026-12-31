// The quarter a year earlier (and the quarter before), found by when it ended: never "four columns back". State Trading's quarters skip Sep 2025, so four
// columns back from Sep 2026 is Jun 2025. The twin of quarter_back in backend/finlit/normalize/common.py.
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function monthOf(end?: string | null, label?: string): number | null {
  const e = /^(\d{4})-(\d{2})/.exec(end || "");
  if (e) return Number(e[1]) * 12 + Number(e[2]) - 1;
  const l = /^([A-Z][a-z]{2}) (\d{4})$/.exec(label || ""), k = l ? MON.indexOf(l[1]) : -1;
  return l && k >= 0 ? Number(l[2]) * 12 + k : null;
}
/** The column of the quarter that ended `months` months before column `i`, by its end date or else its label ("Sep 2026"); -1 when it is not in the
 *  table. Only where the table does not date one of the two columns (older stored ones) is it counted by columns. */
export function quarterBack(labels: string[], ends: (string | null | undefined)[] | null | undefined, i: number, months = 12): number {
  const at = labels.map((l, k) => monthOf(ends?.[k], l));
  if (i < 0 || i >= at.length) return -1;
  const now = at[i], hit = now == null ? -1 : at.indexOf(now - months), j = i - months / 3;
  return hit >= 0 ? hit : j >= 0 && (now == null || at[j] == null) ? j : -1;
}
