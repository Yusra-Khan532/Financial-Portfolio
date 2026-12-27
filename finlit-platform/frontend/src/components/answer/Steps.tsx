import { Link } from "react-router";
import type { Steps as S } from "../../lib/answerDoc";

/** How to use FinLit: numbered steps, each with its page. */
export function Steps({ b, onLeave }: { b: S; onLeave?: () => void }) {
  return <ol className="ans-steps">{b.items.map((s, i) => <li key={i}>{s.text}{s.to && <> <Link to={s.to} onClick={onLeave}>{s.label || "Open"}</Link></>}</li>)}</ol>;
}
