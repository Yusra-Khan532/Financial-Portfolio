// The files the page head asks for on "/" (task #926; S6, task #666). Used by vite.config.ts at build time only.
export type BuiltFile = { type: string; fileName: string; isEntry?: boolean; imports?: string[]; moduleIds?: string[]; viteMetadata?: { importedCss: Set<string> } };

/** The landing page's own script, the shared pieces it is built from that the page's HTML does not ask for already, and their style sheets. Without the
 *  shared pieces the browser learns of them only when the landing page's script starts, one more round trip later (0.4 s on a slow phone). */
export const landingFiles = (bundle: Record<string, BuiltFile>): string[] => pageFiles(bundle, "/landing/r926/Landing926.tsx");

/** The same for any page with a file of its own. */
export function pageFiles(bundle: Record<string, BuiltFile>, source: string): string[] {
  const chunks = Object.values(bundle).filter((x) => x.type === "chunk");
  const page = chunks.find((x) => x.moduleIds?.some((m) => m.endsWith(source)));
  if (!page) throw new Error(`${source}: this page's own file is missing from the build`);
  const withImports = (names: string[]) => {
    const seen = new Set<string>(), next = [...names];
    for (let n = next.pop(); n !== undefined; n = next.pop()) if (!seen.has(n)) { seen.add(n); next.push(...(bundle[n]?.imports ?? [])); }
    return seen;
  };
  const asked = withImports(chunks.filter((x) => x.isEntry).map((x) => x.fileName));
  const scripts = [page.fileName, ...[...withImports([page.fileName])].filter((n) => n !== page.fileName && !asked.has(n))];
  return [...scripts, ...new Set(scripts.flatMap((n) => [...(bundle[n]?.viteMetadata?.importedCss ?? [])]))];
}
