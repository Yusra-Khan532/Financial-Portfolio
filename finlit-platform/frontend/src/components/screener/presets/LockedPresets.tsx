// What the plans below Gold see on the upgrade page: the screens in their groups with a lock, no counts and no companies.
import { Icon } from "../../../lib/icons";
import { orderGroups, usePresetList } from "../../../lib/presets";
import { LockTier } from "../../Gate";
import "../../../styles/presets.css";

export function LockedPresets() {
  const q = usePresetList();
  const groups = orderGroups(q.data?.groups ?? []);
  if (!groups.length) return null;
  return (
    <section className="card psx-locked" aria-label="Ready-made screens in Gold">
      {/* task #542 follow-up (9): the same plan tag with a lock as the page header, not plain grey text */}
      <h2>Ready-made screens <LockTier tier="gold" /></h2>{/* task #659 (N16): the page's one name for them */}
      <p className="muted">Ready-made screens for the questions investors ask most, each with its rules in plain words. A screen narrows a list. It is not a recommendation.</p>
      <div className="psx-lg">{groups.map((g) => (
        <div key={g.id} className="psx-lgi"><h3>{g.name}</h3>
          <ul>{g.presets.map((p) => <li key={p.id}><Icon name="lock" /><span>{p.name}{p.status === "blocked" && <small> (coming soon)</small>}</span></li>)}</ul></div>))}
      </div>
      {/* task #659 (N16): "Unlock with Gold" once on the page, in the example's card above */}
    </section>);
}
