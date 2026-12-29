// The owner asked for "FinLit score" to be called "FinLit IQ" everywhere (Nov 2026), including "FinLit research score" and "FinLit overall score". The Mutual Fund Score is a different
// product and keeps its name. Ids, routes and data keys (finlit_score, ...) keep their spelling so links and saved data do not break.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = new URL("..", import.meta.url).pathname;
const files = (dir: string): string[] => readdirSync(dir).flatMap((n) => { const p = join(dir, n); return statSync(p).isDirectory() ? (n === "__fixtures__" ? [] : files(p)) : /\.(tsx?|json)$/.test(n) ? [p] : []; });
// Task #94 (Nov 2026, asked for by the founder's team): the browser extension and the pages that describe it say "FinLit score" (the extension's own card does).
const EXTENSION_PAGES = ["pages/BrowserExtension.tsx", "components/ExtensionBanner.tsx"];
const OLD = /FinLit(?:['’]s)? (?:research |overall |model |company )?scores?\b(?!-)/gi;

describe("'FinLit score' is 'FinLit IQ' everywhere a person can read it", () => {
  it("no source text names it the old way", () => {
    const hits: string[] = [];
    for (const f of files(ROOT).filter((x) => !x.endsWith("noFinlitScoreWord.test.ts") && !EXTENSION_PAGES.some((e) => x.endsWith(e)))) {
      const src = readFileSync(f, "utf8").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
      for (const m of src.matchAll(OLD)) {
        const around = src.slice(Math.max(0, (m.index ?? 0) - 12), (m.index ?? 0) + m[0].length + 14);
        if (/FinLit models? scores?/i.test(m[0]) && /how the FinLit model scores/i.test(around)) continue;     // "how the FinLit model scores them": a verb, not the name
        if (/FinLit scores describe a co/.test(src.slice(m.index ?? 0, (m.index ?? 0) + 30))) continue;       // the one line under every screener table, worded by the team (13 Nov 2026 handover)
        if (/FinLit's score for the company, 0 to 100, from its filed statements and prices\./.test(src.slice(m.index ?? 0, (m.index ?? 0) + 90))) continue;   // the Basic screener's FinLit IQ line, worded by the team (14 Nov 2026, N-26)
        if (/View FinLit scores for listed companies/.test(src.slice((m.index ?? 0) - 5, (m.index ?? 0) + 40)) && /(platformTools\.ts|ExploreTools\.test\.tsx)$/.test(f)) continue;   // the Browser Extension card on the landing page, worded by the team (task #176), as the extension's own pages say it (#94)
        if (/FinLit scores/.test(m[0]) && (f.endsWith("components/Layout.tsx") || f.endsWith("landing/r926/articles.json"))) continue;   // task #926: the redesign's name for Prism and the Mutual Fund Score together
        hits.push(`${f.replace(ROOT, "")}: ${around.replace(/\s+/g, " ")}`);
      }
    }
    expect(hits).toEqual([]);
  });
});
