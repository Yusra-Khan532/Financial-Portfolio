// Global Desk Part 5 (task #579, docs/WORLD.md): the one small daily-count line of the desk, reused by later parts (the desk's side rail in Part 6,
// driver pages in Part 9, the terminal layout in Part 21). One bar a day, the last day solid and the rest lighter, a day with nothing drawn as a
// thin line rather than left out; the first and last dates under it, and the same figures in the label for screen readers. Styles: styles/world.css
// (wd-spark-*).
import { dayText } from "../../lib/world";

export type SparkPoint = readonly [day: string, value: number, ...rest: unknown[]];

const nf = (n: number) => n.toLocaleString("en-IN");

/** Nothing for fewer than two days (one bar is not a line). `unit` names what is counted in the label ("articles"). */
export function Sparkline({ points, label, unit = "", className = "" }: { points: readonly SparkPoint[]; label: string; unit?: string; className?: string }) {
  if (points.length < 2) return null;
  const w = 240, h = 40, gap = 2;
  const max = Math.max(1, ...points.map((p) => p[1]));
  const bw = Math.max(1, (w - gap * (points.length - 1)) / points.length);
  const first = points[0], last = points[points.length - 1];
  const u = unit ? ` ${unit}` : "";
  const aria = `${label}: ${points.length} days from ${dayText(first[0])} to ${dayText(last[0])}; ${nf(last[1])}${u} on the last day, the most ${nf(max)}${u} a day.`;
  return (
    <figure className={`wd-spark ${className}`.trim()}>
      <svg viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none" role="img" aria-label={aria}>
        {points.map(([d, n], i) => {
          const bh = n > 0 ? Math.max(2, (n / max) * (h - 2)) : 1;
          return <rect key={d} x={i * (bw + gap)} y={h - bh} width={bw} height={bh} className={i === points.length - 1 ? "wd-spark-last" : n > 0 ? "wd-spark-bar" : "wd-spark-0"} />;
        })}
      </svg>
      <figcaption><span>{dayText(first[0])}</span><span>{label}</span><span>{dayText(last[0])}</span></figcaption>
    </figure>
  );
}
