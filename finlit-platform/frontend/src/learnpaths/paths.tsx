// Task #786: the learning paths' data and the two pieces the Glossary's pages show (the strip on /glossary, a term's place in its path). In a file of
// its own (S6, task #666) that never reads the Glossary: LearningPaths.tsx does, about 170 KB compressed, and a term's own page must not load that.
import { Link } from "react-router";
import data from "./learningPaths.json";
import "./paths.css";

type Step = { term?: string; page?: string; title?: string; why: string };
export type Path = { slug: string; title: string; short: string; intro: string; steps: Step[] };
export const PATHS = data.paths as Path[];
export const HUB = data.hub;

/** Task #786: the first path a glossary term is a step of, with its place ("step 3 of 14"), or null; the crawler term page says the same (seo._term_parts). */
export function pathOf(termId: string): { path: Path; step: number; of: number } | null {
  for (const p of PATHS) {
    const k = p.steps.findIndex((s) => s.term === termId);   // every step's term is a real one (learningPaths786.test.tsx), so each step is on the page
    if (k >= 0) return { path: p, step: k + 1, of: p.steps.length };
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
