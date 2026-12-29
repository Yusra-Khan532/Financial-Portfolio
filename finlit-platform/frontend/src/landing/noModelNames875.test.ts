// Task #875 (22 Dec 2026, the coordinator for the owner): FinLit AI's answers run on FinLit's own AI or an outside one, so the copy members read
// about plans and FinLit AI names no model and no provider ("Answers from FinLit's own data, filings and reports, with sources"), and the old
// 100 and 300 written answers a month appear nowhere (Gold 500, Platinum 1000).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { AREAS, COMBINED, PLANS } from "./goliveData.js";
import limits from "./planLimits.json";

const NAMES = /\b(Claude|Anthropic|OpenAI|ChatGPT|GPT-?\d|Perplexity|Gemini|Llama|Mistral|Groq|Grok|Copilot)\b/i;
const src = (p: string) => readFileSync(resolve(__dirname, p), "utf8");
// a source file's text without its comments, so a code note naming an engine does not count, only what can reach the page
const code = (p: string) => src(p).replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:"'`])\/\/.*$/gm, "$1");

describe("plan and FinLit AI copy names no model or provider", () => {
  it("the plans table, the tool cards, the combined plan and the plan figures", () => {
    for (const [what, data] of [["PLANS", PLANS], ["AREAS", AREAS], ["COMBINED", COMBINED], ["planLimits", limits]] as const) {
      const hit = JSON.stringify(data).match(NAMES);
      expect(hit, `${what}: ${hit?.[0]}`).toBeNull();
    }
    const ai = AREAS.flatMap((a: { tools: unknown[][] }) => a.tools).find((t: unknown[]) => t[0] === "ai")! as unknown[];
    expect(ai[3]).toBe("Ask anything about a company, the market or the economy, and get a clear, direct answer. Answers from FinLit’s own data, filings and reports, with sources.");
  });

  it("the FinLit AI panel, its plan note and the plans' own helpers", () => {
    for (const f of ["../components/Assistant.tsx", "../lib/askPlan.ts", "../lib/planLimits.ts", "../pages/Account.tsx"]) {
      const hit = code(f).match(NAMES);
      expect(hit, `${f}: ${hit?.[0]}`).toBeNull();
    }
  });

  it("the old 100 and 300 written answers a month are gone from what members read", () => {
    const old = /\b(100|300) questions a month|\((100|300) a month\)|"(100|300) a month"|300 on Platinum|Gold includes 100/;
    for (const f of ["./goliveData.js", "../components/Assistant.tsx", "../lib/askPlan.ts", "../pages/Account.tsx"]) expect(code(f).match(old), f).toBeNull();
  });
});
