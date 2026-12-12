// Task #656 (team review, 12 Dec 2026): "every scheme still publishing must show the latest NAV date"; "If a live scheme's NAV is older than the latest
// date, show the date in amber with a tooltip ("Fund house has not published today's NAV yet")". One piece for /funds, the Mutual Fund Screener and the
// fund page. `latest` is the NAV in use (the day most live schemes' NAV is for: the list's dataDate, the fund page's navLatest). A scheme that stopped
// publishing keeps its last date in the usual grey.
import { dateIN } from "../lib/format";
import "../styles/navdate656.css";

export const NAV_LATE = "Fund house has not published today's NAV yet";

/** True for a scheme still publishing whose NAV is older than the NAV in use. Dates are ISO (yyyy-mm-dd), so they compare as text. */
export function navLate(navDate: string | null | undefined, latest: string | null | undefined, active: boolean | undefined): boolean {
  return active !== false && !!navDate && !!latest && navDate < latest;
}

/** The late wording for a tooltip: the reason, the scheme's NAV day and the day most schemes are on. */
export function navLateTip(navDate: string, latest: string): string {
  return `${NAV_LATE}. This NAV is for ${dateIN(navDate)}; most schemes have ${dateIN(latest)}.`;
}

type Props = { date: string; latest?: string | null; active?: boolean; opts?: Intl.DateTimeFormatOptions; as?: "small" | "span"; className?: string };

/** A NAV's date: grey as usual, amber with the reason on hover (and for screen readers) when a live scheme has not published the latest NAV. */
export function NavDate({ date, latest, active, opts, as = "small", className = "" }: Props) {
  const Tag = as;
  const late = navLate(date, latest, active);
  const text = dateIN(date, opts);
  if (!late) return <Tag className={className || undefined}>{text}</Tag>;
  const tip = navLateTip(date, latest!);
  return <Tag className={`${className} mf-navlate`.trim()} title={tip} data-late="1">{text}<span className="mf-navlate-sr">. {NAV_LATE}</span></Tag>;
}
