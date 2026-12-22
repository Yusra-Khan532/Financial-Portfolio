// Task #890 (FinLit AI A14, UPGRADE-PLAN.md L4, step d): "What changed since the last version" on a deep report, for every reader. The server builds
// it by code from the section versions and the night's check of the written figures (backend finlit/learn/whatchanged.py); this draws it: the
// sections of the latest revision (each a link to its place), the figures that came in and went out, and what in the data has moved since the text
// was written. A section the reader's plan does not open is named without its figures. Styles: styles/learn890d.css (lkw-).
import { day } from "./learnApi";
import "../styles/learn890d.css";

export type ChangedSection = { key: string; title: string; on: string | null; kind: "added" | "rewritten"; before: string | null; locked?: boolean;
  figures_new?: string[]; figures_gone?: string[]; more_new?: number; more_gone?: number };
export type Changed = { latest: string | null; sections: ChangedSection[]; earlier: number; first_published: string | null; data_moved: string[]; data_moved_on: string | null };

const figs = (xs: string[] | undefined, more: number | undefined) => (xs?.length ? xs.join(", ") + (more ? ` and ${more} more` : "") : "");

export function WhatChanged({ changed, jump }: { changed?: Changed | null; jump: (key: string) => void }) {
  if (!changed || (changed.sections.length === 0 && changed.data_moved.length === 0)) return null;
  const n = changed.sections.length;
  return (
    <details className="lkw">
      <summary>What changed since the last version{changed.latest ? ` · ${day(changed.latest)}` : ""}
        <span className="lkw-n">{n ? `${n} section${n === 1 ? "" : "s"}` : "no text rewritten yet"}{changed.data_moved.length ? " · data moved since" : ""}</span></summary>
      {n > 0 && <ul className="lkw-list">
        {changed.sections.map((s) => (
          <li key={s.key}>
            <button type="button" className="lkw-go" onClick={() => jump(s.key)}>{s.title}</button>
            <span className="lkw-when">{s.kind === "added" ? `added on ${day(s.on)}` : `rewritten on ${day(s.on)}${s.before ? `, replacing the version of ${day(s.before)}` : ""}`}</span>
            {s.locked ? <p className="lkw-f">Its figures open on Gold and up.</p> : <>
              {figs(s.figures_new, s.more_new) && <p className="lkw-f"><b>New figures:</b> {figs(s.figures_new, s.more_new)}</p>}
              {figs(s.figures_gone, s.more_gone) && <p className="lkw-f"><b>No longer in the text:</b> {figs(s.figures_gone, s.more_gone)}</p>}
              {s.kind === "rewritten" && !figs(s.figures_new, s.more_new) && !figs(s.figures_gone, s.more_gone) && <p className="lkw-f">Same figures; the wording changed.</p>}
            </>}
          </li>))}
      </ul>}
      {changed.earlier > 0 && <p className="lkw-sm">{changed.earlier} other section{changed.earlier === 1 ? " was" : "s were"} rewritten earlier{changed.first_published ? `, since the report was first published on ${day(changed.first_published)}` : ""}.</p>}
      {changed.data_moved.length > 0 && <div className="lkw-moved">
        <p><b>Since the text was written, FinLit's data has moved</b>{changed.data_moved_on ? ` (checked ${day(changed.data_moved_on)})` : ""}. The figures written in the text change at the next rewrite; prices, P/E and shares already follow each night.</p>
        <ul>{changed.data_moved.map((m) => <li key={m}>{m}</li>)}</ul>
      </div>}
    </details>
  );
}
