// The answer's sources, numbered, at its foot: closed by default ("Sources (3)"), each with its name, date and page, and "Open" where the link is
// one FinLit may open (its own page, or an https filing). Plain text when there is no safe link.
import { Link } from "react-router";
import type { Sources } from "../../lib/answerDoc";

export function SourceLink({ to }: { to: string }) {
  return to.startsWith("/") ? <Link className="ans-open" to={to}>Open</Link>
    : <a className="ans-open" href={to} target="_blank" rel="noopener noreferrer">Open<span className="ans-sr"> (opens in a new tab)</span></a>;
}

export function SourceList({ b }: { b: Sources }) {
  return <details className="ans-sources">
    <summary>Sources ({b.items.length})</summary>
    <ol>{b.items.map((s) => <li key={s.n} value={s.n}>{s.name}{s.date ? `, ${s.date}` : ""}{s.page ? `, p.${s.page}` : ""}{s.link && <> <SourceLink to={s.link} /></>}</li>)}</ol>
  </details>;
}
