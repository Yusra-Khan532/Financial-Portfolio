// Task #504 (developer file 45, S13): a row's rank on an open ready-made screen, in List + chart and on each chart card, the same number the Table's
// # column shows (page 2 starts at 26). Rows 1-10 of a Top 10 screen carry the Table's gold badge with the crown. A screen reader hears "Rank 2".
import { Shine } from "./ScreensStrip";

export function RankMark({ rank, top = false }: { rank: number; top?: boolean }) {
  return <span className="psx-lc-r"><span className="sr">Rank </span>{top ? <b className="psx-gold"><Shine size={11} /> {rank}</b> : rank}</span>;
}

/** The words of the line between the top rows and the rest: "Top 10 above · the other 24 that pass". */
export function restLine(top: number, count: number): string {
  const rest = Math.max(0, count - top);
  return `Top ${top} above · the other ${rest} ${rest === 1 ? "that passes" : "that pass"}`;
}
