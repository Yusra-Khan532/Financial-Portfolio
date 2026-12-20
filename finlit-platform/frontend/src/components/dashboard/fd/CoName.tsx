// Task #748 (team, 18 Dec 2026, point 3): a company's name and code in a Dashboard row: the name first without "Ltd" (bold), the code on the small line
// (with the row's own words after it), the full name on hover. A row with no symbol shows its name; one with neither name nor symbol says "Company".
import type { ReactNode } from "react";
import { useCo } from "../../../lib/fdNames";

export function CoName({ sym, name, line, tag, lineClass }: { sym: string | null | undefined; name?: string | null; /** words after the code on the small line */ line?: ReactNode;
  /** a tag after the name ("Held", "Yours") */ tag?: ReactNode; lineClass?: string }) {
  const c = useCo()(sym, name);
  const small = c.code != null || (line != null && line !== false && line !== "");
  const sep = c.code != null && line != null && line !== false && line !== "" ? " · " : "";
  // task #660 01-ph4 (live check 18 Dec): the small line keeps its cut ("JUNIPER · Raising of funds through Qualified Institutions Pl…"), so when it
  // is plain words it carries them whole on hover
  const words = typeof line === "string" || line == null || line === false ? `${c.code ?? ""}${sep}${typeof line === "string" ? line : ""}` : undefined;
  return (<>
    <b title={c.full}>{c.name}{tag}</b>
    {small && <small className={lineClass} title={words || undefined}>{c.code}{sep}{line}</small>}
  </>);
}
