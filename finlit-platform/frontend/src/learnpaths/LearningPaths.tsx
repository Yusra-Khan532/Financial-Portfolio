// Task #786 (search plan Phase 5): FinLit's learning paths. /learn/paths lists five ordered reading lists through the glossary; /learn/paths/<slug>
// is one path: its intro, its steps in order (each a glossary term with its meaning, or a Learn or tool page), and the path before and after.
// The words come from learningPaths.json, a byte-for-byte copy of backend/finlit/data/learning_paths.json (the crawler pages, seo.render_learning_path,
// read that file; learningPaths786.test.tsx keeps the two equal), and each term's meaning from the glossary itself, so people and search engines
// read the same text. Describes only: a path explains words and methods, it never advises.
import { Link, useParams } from "react-router";
import { TERMS } from "../lib/glossary";
import { useDocTitle } from "../lib/title";
import { NotFound } from "../pages/Legal";
import data from "./learningPaths.json";
import "./paths.css";

type Step = { term?: string; page?: string; title?: string; why: string };
export type Path = { slug: string; title: string; short: string; intro: string; steps: Step[] };
export const PATHS = data.paths as Path[];
export const HUB = data.hub;
/** The same closing line as the crawler pages (seo.PATHS_NOTE). */
export const PATHS_NOTE = "Explains investing words and methods in order; not a recommendation. Information only, not investment advice.";

/** A path's steps as the crawler page lists them: name, address and the line (why it comes here, then the term's own meaning). */
export function stepsOf(p: Path): { name: string; to: string; line: string }[] {
  const out: { name: string; to: string; line: string }[] = [];
  for (const s of p.steps) {
    if (s.term) {
      const t = TERMS.find((x) => x.id === s.term);
      if (t) out.push({ name: t.term, to: `/glossary/${s.term}`, line: `${s.why} ${t.meaning.trim()}` });
    } else if (s.page) out.push({ name: s.title || s.page, to: s.page, line: s.why });
  }
  return out;
}

function Crumbs({ here }: { here?: string }) {
  return (
    <nav className="lpath-crumb" aria-label="Breadcrumb">
      <Link to="/learn">Learn</Link><span aria-hidden="true">›</span>
      {here ? <><Link to="/learn/paths">Learning paths</Link><span aria-hidden="true">›</span><span aria-current="page">{here}</span></> : <span aria-current="page">Learning paths</span>}
    </nav>
  );
}

export function LearningPathsPage() {
  const { slug } = useParams();
  return slug ? <OnePath slug={slug} /> : <Hub />;
}

function Hub() {
  useDocTitle("Learning paths", "Five ordered reading lists through the FinLit glossary: market basics, financial statements, ratios, valuation and mutual funds, one term at a time.");
  return (
    <div className="wrap lpath">
      <Crumbs />
      <header className="lpath-head card">
        <p className="lpath-eyebrow">Learn</p>
        <h1 className="ui-title ui-title--read">Learning paths</h1>
        <p className="lpath-intro">{HUB.intro}</p>
      </header>
      <h2 className="lpath-h2">The paths, in order</h2>
      <ol className="lpath-cards">
        {PATHS.map((p, i) => {
          const steps = stepsOf(p);
          return (
            <li key={p.slug} className="lpath-card card">
              <span className="lpath-n" aria-hidden="true">{i + 1}</span>
              <div>
                <h3><Link to={`/learn/paths/${p.slug}`}>{p.title}</Link></h3>
                <p>{p.short} {steps.length} steps, starting with {steps.slice(0, 3).map((s) => s.name).join(", ")}.</p>
              </div>
            </li>
          );
        })}
      </ol>
      <p className="lpath-line">{HUB.line}</p>
      <p className="lpath-line"><Link to="/glossary">All glossary terms, A to Z</Link></p>
      <p className="lpath-note">{PATHS_NOTE}</p>
    </div>
  );
}

function OnePath({ slug }: { slug: string }) {
  const i = PATHS.findIndex((p) => p.slug === slug), p = PATHS[i];
  useDocTitle(p ? `${p.title}: learning path` : "Page not found", p ? `${p.title}, a FinLit learning path. ${p.short}` : undefined);
  if (!p) return <NotFound />;
  const steps = stepsOf(p), before = PATHS[i - 1], next = PATHS[i + 1];
  return (
    <div className="wrap lpath">
      <Crumbs here={p.title} />
      <header className="lpath-head card">
        <p className="lpath-eyebrow">Learning path {i + 1} of {PATHS.length} · {steps.length} steps</p>
        <h1 className="ui-title ui-title--read">{p.title}</h1>
        <p className="lpath-intro">{p.intro}</p>
      </header>
      <h2 className="lpath-h2">The steps, in order</h2>
      <ol className="lpath-steps">
        {steps.map((s) => (
          <li key={s.to}><Link to={s.to}>{s.name}</Link>: {s.line}</li>
        ))}
      </ol>
      <nav className="lpath-near" aria-label="Other paths">
        {before && <p>Before this path: <Link to={`/learn/paths/${before.slug}`}>{before.title}</Link></p>}
        {next && <p>Next path: <Link to={`/learn/paths/${next.slug}`}>{next.title}</Link></p>}
        <p><Link to="/learn/paths">All learning paths</Link> · <Link to="/glossary">All glossary terms</Link></p>
      </nav>
      <p className="lpath-note">{PATHS_NOTE}</p>
    </div>
  );
}

/** Task #786: the first path a glossary term is a step of, with its place ("step 3 of 14"), or null; the crawler term page says the same (seo._term_parts). */
export function pathOf(termId: string): { path: Path; step: number; of: number } | null {
  for (const p of PATHS) {
    const steps = p.steps.filter((s) => !s.term || TERMS.some((t) => t.id === s.term));
    const k = steps.findIndex((s) => s.term === termId);
    if (k >= 0) return { path: p, step: k + 1, of: steps.length };
  }
  return null;
}

/** Task #786: the strip on /glossary that lists the five paths (the crawler /glossary page lists them under the same heading, seo_pages "glossary"). */
export function PathsStrip() {
  return (
    <section className="lpath-strip card" aria-labelledby="lpath-strip-h">
      <h2 id="lpath-strip-h">Learning paths</h2>
      <ul>{PATHS.map((p) => <li key={p.slug}><Link to={`/learn/paths/${p.slug}`}>{p.title}</Link>: {p.short}</li>)}</ul>
    </section>
  );
}
