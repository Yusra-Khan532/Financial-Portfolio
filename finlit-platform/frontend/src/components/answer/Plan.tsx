import { Link } from "react-router";
import type { Plan as P } from "../../lib/answerDoc";
import { Words } from "./Words";

/** One quiet line: a part of the answer is on a plan ("Titan Company's P/E at its past year ends is part of the Gold and Platinum plans"),
 *  with the plans' page, as the site's other plan lines (GlobalLinks' "Plan … See the plans"). */
export function Plan({ b }: { b: P }) {
  return <p className="ans-plan"><span className="ans-plan-lab">{b.plan === "platinum" ? "Platinum" : b.plan === "silver" ? "Silver" : "Gold"}</span> <Words l={b.text} /> <Link className="ans-a" to="/plans">See the plans</Link></p>;
}
