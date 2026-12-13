// Task #662 (search pipeline S2): the server answers /learn/fno-academy/<slug> with the lesson's own title, summary, text and worked example, and a 404 for an
// address that is not in the Academy (backend/finlit/seo.py render_fno). The server cannot read these TypeScript files, so it reads a copy,
// backend/finlit/data/fno_academy.json, made from them here. This test fails when a lesson changes and the copy does not; to write the copy again, run
//   WRITE_ACADEMY_INDEX=1 npx vitest run src/content/academy/serverCopy662.test.ts
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { MODULES, TOOLS } from "./index";
import { RISK_LINE, TOOL_RISK_LINE } from "./types";

const FILE = resolve(__dirname, "../../../../backend/finlit/data/fno_academy.json");

function copy(): string {
  const data = {
    about: "Made from frontend/src/content/academy by serverCopy662.test.ts (task #662); do not edit by hand.",
    risk: RISK_LINE,
    toolRisk: TOOL_RISK_LINE,
    modules: MODULES.map((m) => ({
      n: m.n, id: m.id, title: m.title, line: m.line,
      lessons: m.lessons.map((l) => ({ id: l.id, title: l.title, summary: l.summary, body: l.body, example: l.example, ...(l.sources ? { sources: l.sources } : {}) })),
    })),
    tools: TOOLS.map((t) => ({ id: t.id, title: t.title, line: t.line, lesson: t.lesson, about: t.about })),
  };
  return JSON.stringify(data, null, 1) + "\n";
}

describe("the server's copy of the F&O Academy (task #662)", () => {
  it("matches the lessons and tools the app shows", () => {
    const want = copy();
    if (process.env.WRITE_ACADEMY_INDEX === "1") writeFileSync(FILE, want);
    expect(readFileSync(FILE, "utf8"), "run: WRITE_ACADEMY_INDEX=1 npx vitest run src/content/academy/serverCopy662.test.ts").toBe(want);
  });
});
