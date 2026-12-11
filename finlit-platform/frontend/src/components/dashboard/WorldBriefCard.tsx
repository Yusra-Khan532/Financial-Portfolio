// Dashboard card: the India pre-open brief (Global Desk Part 11, docs/WORLD.md D89-D92, task #641). The latest edition's headline lines (at most
// four, each with its source), its name, day and "Automated brief", and a link to /world/brief. The Dashboard leaves the card out while the Global
// Desk is closed to this reader; with no edition stored yet it shows the one-line reason. Describes; never advises.
import { Link } from "react-router";
import { dateFormat } from "../../lib/format";
import { DAY_KIND, useWorldBrief } from "../../lib/worldBrief";
import { Card, Rows } from "./parts";
import "../../styles/world-brief.css";

const dayShort = (iso: string) => dateFormat({ weekday: "short", day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(iso + "T00:00:00Z")).replace(",", "");
export const BRIEF_CARD_LINES = 4;

export function WorldBriefCard() {
  const q = useWorldBrief(true), v = q.data;
  const sub = v && !v.empty ? [v.editionName, dayShort(v.day), DAY_KIND[v.dayKind], v.label].filter(Boolean).join(" · ") : "Automated brief";
  return (
    <Card id="worldbrief" title="India pre-open brief" sub={sub} page={{ to: "/world/brief", label: "Open the brief →" }}>
      {q.isLoading ? <Rows n={3} h={22} />
        : q.isError || !v ? <p className="dsh-note">The brief could not be loaded right now.</p>
        : v.empty ? <p className="dsh-note">{v.why}</p>
        : <>
          <ul className="wbr-card">{v.headlines.slice(0, BRIEF_CARD_LINES).map((h) => (
            <li key={h.id}><span className="wbr-head-t">{h.title}</span><p>{h.text}</p>{h.source && <small>{h.source}</small>}</li>))}</ul>
          <Link className="dsh-link foot" to="/world/brief">{v.full ? "Read the full brief" : "Read the brief"} →</Link>
        </>}
    </Card>
  );
}
