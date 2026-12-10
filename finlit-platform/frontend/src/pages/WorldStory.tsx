// One Global Desk story on its own page (/world/story/:id; Global Desk Part 6, docs/WORLD.md D69-D72, task #591): the reading pane as a page, with
// a way back to the desk. Behind the world_desk switch for members like the desk (403 desk_closed and the "not open yet" card); administrators
// always. Kept out of search until the desk opens (backend finlit/seo.py PRIVATE), and no NewsArticle markup: the story is grouped by FinLit from
// many outlets' headlines. Part 10 passes its "How this reaches India" card to ReadingPane's `impact` slot here and in the desk's pane.
import { Link, useParams } from "react-router";
import { ImpactCard } from "../components/world/ImpactCard";
import { ReadingPane } from "../components/world/ReadingPane";
import { useDocTitle } from "../lib/title";
import { useWorldStatus } from "../lib/world";
import { useDeskStory } from "../lib/worldDesk";
import "../styles/world-desk.css";

export function WorldStoryPage() {
  const { id: raw } = useParams();
  const id = Number(raw);
  const ok = Number.isInteger(id) && id > 0;
  const status = useWorldStatus();
  const open = status.isError || !!status.data?.desk;
  const q = useDeskStory(open && ok ? id : null);
  useDocTitle(q.data?.stories[0]?.title ? `${q.data.stories[0].title} · Global Desk` : "Global Desk story");
  const closed = (!!status.data && !status.data.desk) || q.error?.status === 403;
  return (
    <div className="wrap wdk wdk-page">
      <nav className="wdk-back" aria-label="Back"><Link to="/world">← Back to the Global Desk</Link></nav>
      {status.data?.adminOnly && <p className="wdk-admin" role="note">Administrators only: members see the desk once the Global Desk switch is on (Console › Data health › Feature switches).</p>}
      {status.isLoading ? <div className="skeleton" style={{ height: 420 }} />
        : closed ? (
          <section className="card wdk-closed"><h1 className="ui-title">The Global Desk is not open yet</h1>
            <p>Stories open with the rest of the Global Desk; the sources it will read are listed now.</p>
            <Link className="btn" to="/world/sources">See the Global Desk sources</Link></section>)
        : !ok || q.error?.status === 404 ? (
          <section className="card wdk-closed"><h1 className="ui-title">No such story</h1><p>It may have been merged into another story. <Link to="/world">Open the Global Desk</Link></p></section>)
        : <section className="card wdk-pagecard"><ReadingPane id={id} page headingId="wdk-story-h" impact={<ImpactCard storyId={id} heading={3} />} /></section>}
    </div>
  );
}
