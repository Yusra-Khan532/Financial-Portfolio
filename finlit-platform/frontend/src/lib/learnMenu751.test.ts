// Task #751 D1 (Chinmay Jain, 16 Dec 2026, the change spec): "Remove F&O Academy from Learn". "Remove the 'F&O Academy' entry (and its info icon) from the
// Learn flyout and from any Learn listing/card that points to it. Remove 'F&O lessons,' from the Learn flyout subtitle. Subtitle becomes 'Glossary,
// bookmarks, research notes, the forum'. Do NOT delete the F&O Academy pages, routes, content or data." Done when: "Other five Learn items unchanged and
// in same order. No 404s or broken links introduced."
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { MENU } from "./nav";
import { SECTIONS, UNLISTED, findPages } from "./navMenu";

const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const learn = MENU.find((g) => g.id === "learn")!;

describe("task #751 D1: F&O Academy is off the Learn menu and the Learn hub; its pages stay", () => {
  it("the Learn group: the subtitle without 'F&O lessons,' and the other five items in their order", () => {
    expect(learn.line).toBe("Glossary, bookmarks, research notes, the forum");
    expect(learn.items.map((x) => [x.label, x.to])).toEqual([
      ["Sector and economy docs", "/learn"], ["Glossary", "/glossary"], ["Your bookmark", "/glossary#your-bookmarks"], ["Insights & blog", "/blog"], ["Discussion forums", "/forum"]]);
    // the side menu, the header's menus, the phone menu, All pages and the footer are built from this one group
    expect(SECTIONS.find((s) => s.id === "learn")!.pages.some((p) => p.to.startsWith("/learn/fno-academy"))).toBe(false);
    expect(MENU.some((g) => g.items.some((x) => x.to.startsWith("/learn/fno-academy")))).toBe(false);
  });
  it("the Learn hub lists it nowhere (its 'Also in Learn' card comes from the server; its fallback line had a link)", () => {
    expect(src("learn/LearnHub.tsx")).not.toContain("/learn/fno-academy");
    expect(readFileSync(resolve(process.cwd(), "../backend/finlit/learn/api.py"), "utf8")).not.toMatch(/"also": \[[^\]]*fno-academy/);
  });
  it("the page, its lessons and its address stay; typing its name in the site search still finds it (search is not the Learn section)", () => {
    const app = src("App.tsx");
    expect(app).toContain('<Route path="learn/fno-academy" element={<FnoAcademyPage />} />');
    expect(app).toContain('<Route path="learn/fno-academy/:slug" element={<FnoAcademyPage />} />');
    expect(UNLISTED.some((p) => p.to === "/learn/fno-academy" && p.label === "F&O Academy")).toBe(true);
    expect(findPages("F&O").map((p) => p.to)).toContain("/learn/fno-academy");
  });
});
