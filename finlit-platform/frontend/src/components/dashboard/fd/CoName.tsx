// Task #748 (team, 18 Dec 2026, point 3): a company's name and code in a Dashboard row: the name first without "Ltd" (bold), the code on the small line
// (with the row's own words after it), the full name on hover. A row with no symbol shows its name; one with neither name nor symbol says "Company".
import type { ReactNode } from "react";
import { useCo } from "../../../lib/fdNames";

export function CoName({ sym, name, line, tag, lineClass }: { sym: string | null | undefined; name?: string | null; /** words after the code on the small line */ line?: ReactNode;
  /** a tag after the name ("Held", "Yours") */ tag?: ReactNode; lineClass?: string }) {
  const c = useCo()(sym, name);
  const small = c.code != null || (line != null && line !== false && line !== "");
  return (<>
    <b title={c.full}>{c.name}{tag}</b>
    {small && <small className={lineClass}>{c.code}{c.code != null && line != null && line !== false && line !== "" ? " · " : ""}{line}</small>}
  </>);
}
