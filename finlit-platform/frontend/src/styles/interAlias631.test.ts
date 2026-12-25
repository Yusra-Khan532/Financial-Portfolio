// Task #631 DS3 (UI/UX audit, 9 Dec 2026): "Two Inter builds ('Inter Variable' and static 'Inter') both render text". On live (10 Dec), on a machine with
// Inter installed, the header and ~130 other rules that name plain "Inter" used the local static build: the same text was 409.55px wide at weight 700
// against 409.14px in Inter Variable. lib/interAlias.ts gives "Inter" the bundled variable files, so both names are one build.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { INTER_FACES, RUPEE_FACE, aliasInter } from "../lib/interAlias";

const root = process.cwd();
const pkg = readFileSync(join(root, "node_modules/@fontsource-variable/inter/wght.css"), "utf8");
const want = [...pkg.matchAll(/@font-face \{([^}]*)\}/g)].map((m) => ({ file: m[1].match(/files\/([a-z-]+\.woff2)/)![1], range: m[1].match(/unicode-range: ([^;]+);/)![1], weight: m[1].match(/font-weight: ([^;]+);/)![1] }));
afterEach(() => vi.unstubAllGlobals());

describe("task #631 DS3: one Inter build", () => {
  it("'Inter' gets the same variable files, ranges and weights as 'Inter Variable'", () => {
    expect(want.length).toBeGreaterThanOrEqual(7);
    expect(want.every((w) => w.weight === "100 900")).toBe(true);
    expect(INTER_FACES.map(([url, range]) => ({ file: url.split("/").pop()!.replace(/\?.*$/, ""), range }))).toEqual(want.map(({ file, range }) => ({ file, range })));
    const added: { family: string; src: string; d: FontFaceDescriptors }[] = [];
    vi.stubGlobal("FontFace", class { constructor(family: string, src: string, d: FontFaceDescriptors) { added.push({ family, src, d }); } });
    expect(aliasInter({ add: () => {} } as unknown as FontFaceSet)).toBe(want.length + 1);
    expect(added.every((a) => a.family === "Inter" && a.d.weight === "100 900" && a.d.display === "swap" && /woff2-variations/.test(a.src))).toBe(true);
    expect(added.map((a) => a.d.unicodeRange)).toEqual([...want.map((w) => w.range), "U+20B9"]);
    expect(added.at(-1)!.src).toContain(RUPEE_FACE[0]);   // S6 (task #666): the rupee sign from its own small file, last, so it wins over latin-ext
  });
  it("runs before the app renders", () => {
    const main = readFileSync(join(root, "src/main.tsx"), "utf8");
    expect(main).toContain('import { aliasInter } from "./lib/interAlias";');
    expect(main.indexOf("aliasInter();")).toBeGreaterThan(-1);
    expect(main.indexOf("aliasInter();")).toBeLessThan(main.indexOf("createRoot("));
  });
});
