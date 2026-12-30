import { dateFormat } from "../lib/format";
/** "31 Dec 2026", in India's time whatever the browser's clock says. */
export const fmtDay = (d: string | Date): string => dateFormat({ day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }).format(new Date(d));
