// Task #961, fix 11: one estimate, said in the order that is honest about how unsure it is: the range, then how far this forecast missed in the past, then
// the middle figure, smaller. Net profit and EPS are worked out from the revenue forecast, so they have no growth rate of their own (three matching rates
// read as three forecasts); they say what they follow instead. Describes figures only; never advice.
import type { Row } from "./data";
import type { Metric, MetricKey } from "./format";

export const FOLLOWS: Record<MetricKey, string | null> = {
  rev: null,
  np: "Follows the revenue forecast, at the company’s recent net margin. It is not a separate forecast.",
  eps: "Follows the net profit forecast, with the share count unchanged. It is not a separate forecast.",
};
export const VERY_WIDE = "very wide";

export function Estimate({ X, k, row, from, rate, past, months }: { X: Metric; k: MetricKey; row: Row; from: string; rate: string | null; past: string | null; months: string }) {
  const lo = row[`${k}Lo` as const], hi = row[`${k}Hi` as const];
  return (<>
    <span className="fcs-mt-v fcs-rg961"><span className="fcs-num">{X.fmt(lo)} – {X.fmt(hi)}</span><span>80% range{row[`${k}Wide` as const] ? `, ${VERY_WIDE}` : ""}{row[`${k}Checked` as const] ? "" : ", not yet checked on later results"}</span></span>
    {past && <span className="fcs-mt-s fcs-past961">{past}</span>}
    <span className="fcs-num fcs-mt-s">Middle figure {X.fmt(row[k])}, from {from}{rate ? <> · <b>{rate}</b></> : ""}</span>
    {FOLLOWS[k] && <span className="fcs-mt-s">{FOLLOWS[k]}</span>}
    <span className="fcs-num fcs-mt-s">{months}</span>
  </>);
}
