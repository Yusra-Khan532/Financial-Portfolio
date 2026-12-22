// The owner's decision (22 Dec 2026, through the coordinator): FinLit AI's answers come only from FinLit's own data and readers, with no outside
// AI service (ai_outside off). The privacy notice and the research disclosures say so and name no AI provider as writing answers.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = readFileSync(join(__dirname, "Legal.tsx"), "utf8");
const section = (h: string) => src.match(new RegExp(`\\["${h}", "([^"]*)"`))![1];

describe("the legal pages describe FinLit AI as it runs: no outside AI service writes answers", () => {
  it("the AI assistant section, who sees your data, and how scores are made", () => {
    const ai = section("AI assistant");
    expect(ai).toContain("its answers are built from FinLit's own data, filings and reports, with sources; no outside AI service writes them");
    expect(ai).toContain("is handled on our own server and is not sent to an outside AI service");
    expect(ai).toContain("Do not type personal details or account numbers into the chat.");
    expect(section("How scores are made")).toContain("its answers are built from FinLit's own data, filings and reports, with sources, and no outside AI service writes them");
    for (const h of ["AI assistant", "Who sees it", "How scores are made"]) expect(section(h)).not.toMatch(/Anthropic|OpenAI|Perplexity|Groq|Claude|ChatGPT|generative AI model/);
    expect(section("Who sees it")).toContain("Amazon Web Services");                   // the other service providers are unchanged
  });
});
