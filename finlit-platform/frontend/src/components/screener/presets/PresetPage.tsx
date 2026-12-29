// The page while a prebuilt screen is open: the screen view beside (or, on a phone, above) the list of screens, so another screen is one tap away.
import type { ReactNode } from "react";
import { Link } from "react-router";
import { PresetPanel } from "./PresetPanel";
import { ScreensStrip } from "./ScreensStrip";
import { ADVANCED_DESC, ScreenerHead } from "../ScreenerHead";
import { ScreenView } from "./ScreenView";
import { LoadingRows } from "./LoadingRows";
import "../../../styles/screener659p7.css";
import type { PresetRoute } from "./usePresetRoute";
import { PLAN_FOR_PRISM } from "../../../lib/planGates";
import { useScreenerDateLine } from "../../../lib/proscreen";
import { dateIN } from "../../../lib/format";
import "../../../styles/presets.css";
import { useFeature } from "../../../lib/features";

/** Task #659 (fault 8, 29 Dec 2026): the header's dates with the trend scores' own day when it is behind the lists' prices: trends of 23 Dec stood beside
 *  prices of 28 Dec and the page did not say so. Nothing is added when they are of the same day, or when either day is not known. */
export function withTrendDate(line: string | null, trend: string | null | undefined, lists: string | null | undefined): string | null {
  if (!trend || !lists || trend.slice(0, 10) >= lists.slice(0, 10)) return line;
  return [line, `Trend scores ${dateIN(trend.slice(0, 10))}`].filter(Boolean).join(" · ");
}

export function PresetPage({ route, basics }: { route: PresetRoute; basics?: ReactNode }) {
  const date = withTrendDate(useScreenerDateLine(), route.list.data?.trendAsOf, route.list.data?.asOf);   // task #542 (item 18): the screener family's one date line
  const track = useFeature("p1_track");  // task #621 (pack 01): the Track record and Changes views, and the one-line group hints
  return (
    <div className="wrap scr-wrap sx-root" style={{ paddingTop: 22 }}>
      {/* task #243 (pack H): the same page header as the screener it belongs to, with the way back to all filters in its head bar */}
      <ScreenerHead title="Advanced stock screener" tier={PLAN_FOR_PRISM} desc={ADVANCED_DESC} date={date}>
        <Link to="/advanced-score-screener?all=1" className="sp-link xsh-link">Back to all filters →</Link>
      </ScreenerHead>
      <ScreensStrip route={route} oneLine={track} />
      {basics && <PresetPanel route={route} hideGroups basics={basics} basicsActive={false} />}
      <div className="psx-main">{route.id ? <ScreenView key={route.id} route={route} track={track} /> : <section className="psx-screen card"><LoadingRows /></section>}</div>
    </div>);
}
