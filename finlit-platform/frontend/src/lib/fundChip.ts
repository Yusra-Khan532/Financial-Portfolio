import { dateIN } from "./format";

/** Task #656: the data status chip, "NAVs of 11 Dec 2026 for all 8,385 live schemes · AUM: Nov 2026 month-end", from the filters answer. Live schemes only: a
 *  scheme that stopped publishing keeps its last NAV. When some fund houses have not published the day's NAV yet, it says how many have. */
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const monthYear = (iso: string) => `${MONTHS[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
export function dataChip(f?: { dataDate?: string | null; navLate?: number; totals?: { active: number }; aumAsOf?: string | null; aumKind?: string | null } | null): string | null {
  if (!f?.dataDate) return null;
  const live = f.totals?.active, late = f.navLate ?? 0;
  const navs = live == null ? `NAVs of ${dateIN(f.dataDate)}` : late > 0 ? `NAVs of ${dateIN(f.dataDate)} for ${(live - late).toLocaleString("en-IN")} of ${live.toLocaleString("en-IN")} live schemes`
    : `NAVs of ${dateIN(f.dataDate)} for all ${live.toLocaleString("en-IN")} live schemes`;
  const aum = f.aumAsOf ? ` · AUM: ${f.aumKind === "q" ? `AMFI quarterly average to ${monthYear(f.aumAsOf)}` : `${monthYear(f.aumAsOf)} month-end`}` : "";
  return navs + aum;
}
