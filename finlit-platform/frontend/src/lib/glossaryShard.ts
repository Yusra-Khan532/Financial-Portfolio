// S6 (task #666): the Glossary in 32 small parts, for a term's own page. vite.config.ts makes the parts from content/glossary.json at each build
// (virtual:glossary-shards); this rule says which part holds a term, and is used on both sides.
export const SHARDS = 32;
export function shardOf(id: string): number {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) >>> 0;
  return h % SHARDS;
}
