import type { Scope as S } from "../../lib/answerDoc";
import { Words } from "./Words";

/** What the figures are, in one quiet line. */
export function Scope({ b }: { b: S }) {
  return <p className="ans-scope"><Words l={b.text} /></p>;
}
