import type { Scope as S } from "../../lib/answerDoc";

/** What the figures are, in one quiet line: company · period · basis · as of. */
export function Scope({ b }: { b: S }) {
  const bits = [b.company, b.period, b.basis, b.asOf && `as of ${b.asOf}`, b.method].filter(Boolean) as string[];
  return <p className="ans-scope">{bits.map((x, i) => <span key={i}>{x}</span>)}</p>;
}
