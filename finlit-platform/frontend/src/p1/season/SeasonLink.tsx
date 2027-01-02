// Task #621, pack 03: the one new link to Seasonality and cycles, on Markets today under its header. Behind p1_season: off, nothing is drawn.
import { Link } from "react-router";
import { useFeature } from "../../lib/features";
import "../p1.css";
import "./season.css";
import { NewTag } from "../../components/NewTag";

export function SeasonLink() {
  const on = useFeature("p1_season");
  if (!on) return null;
  return <div className="p1-root" data-p1="season">
    <Link className="p1sn-door" to="/markets/seasonality"><b>Seasonality and cycles <NewTag of="seasonality" className="p1-new" /></b>
      <span>How each index and sector has done month by month, and which sectors led in which years</span><i aria-hidden="true">→</i></Link>
  </div>;
}
