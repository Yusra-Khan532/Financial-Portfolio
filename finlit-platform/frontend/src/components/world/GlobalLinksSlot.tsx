// Where a page puts Global links (Global Desk Part 18, task #647, D113): nothing at all while the Global Desk is closed to this reader (members
// until the owner turns the world_desk switch on), so the page never shows a block it cannot fill and its first paint never waits for it; once
// the desk is open (administrators always, marked "Administrators only"), the block's own code is fetched on its own (React.lazy) and asks its
// own cached route. Pages place it inside a section that is already drawn only near the screen (the company report's Defer), so the request
// starts only when the reader scrolls there.
import { lazy, Suspense } from "react";
import { useWorldStatus } from "../../lib/world";
import type { LinksKind } from "../../lib/worldLinks";

const GlobalLinks = lazy(() => import("./GlobalLinks"));

export function GlobalLinksSlot({ kind, id, show }: { kind: LinksKind; id: string; show?: string | null }) {
  const st = useWorldStatus().data;
  if (!st?.desk || !id) return null;
  return (
    <Suspense fallback={null}>
      <GlobalLinks kind={kind} id={id} show={show} adminOnly={st.adminOnly} />
    </Suspense>
  );
}
