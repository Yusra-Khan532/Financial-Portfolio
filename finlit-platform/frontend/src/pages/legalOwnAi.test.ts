// The owner's decision and wording (22 Dec 2026, through the coordinator): FinLit AI's answers come only from FinLit's own data and readers. The
// privacy notice and the research disclosures say that, in the owner's words, and name no AI provider or model anywhere (not even to say none is used).
// 26 Dec 2026: the owner approved the wording that says an outside AI service writes the chat's answers, and what is never sent to it.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const src = readFileSync(join(__dirname, "Legal.tsx"), "utf8");
const section = (h: string) => src.match(new RegExp(`\\["${h}", "([^"]*)"`))![1];
const NAMES = /\b(Anthropic|OpenAI|Perplexity|Groq|Grok|Gemini|Claude|ChatGPT|GPT-?\d|Llama|Mistral|DeepSeek|Copilot)\b|generative AI model|outside AI/i;

// The owner approved this wording on 26 Dec 2026 (account data never goes to the outside writer). "outside AI" may appear only in these two
// places; every other mention, and every provider or model name, is still refused.
const APPROVED = "If you use the FinLit AI chat, its answers are built from FinLit's own data, filings and reports, with sources. Your question, the recent "
  + "messages in that chat and the FinLit data needed to answer it may be sent to an outside AI service, which writes the answer for us. Your name, email, "
  + "phone number, watchlist, portfolio, alerts and the facts you asked FinLit AI to remember are not sent with it; questions about them are answered on "
  + "FinLit's own server. The same applies to questions you ask on the Global Desk. Do not type personal details or account numbers into the chat.";
const APPROVED_WHO = "an outside AI service, for the FinLit AI chat as described above";

describe("the legal pages describe FinLit AI in the owner's words", () => {
  it("the AI assistant section and how scores are made", () => {
    expect(section("AI assistant")).toBe(APPROVED);   // approved 26 Dec 2026 (was 22 Dec: "is handled on FinLit's own server")
    expect(section("How scores are made").endsWith("The FinLit AI chat is separate: its answers are built from FinLit's own data, filings and reports, "
      + "with sources, and can also make mistakes.")).toBe(true);
  });

  it("names no AI provider or model anywhere on the legal pages; the other service providers stay", () => {
    expect(src.split(APPROVED).join("").split(APPROVED_WHO).join("").match(NAMES)).toBeNull();
    expect(section("Who sees it").split(APPROVED_WHO).length).toBe(2);
    expect(section("Who sees it")).toContain("Amazon Web Services");
    expect(section("Who sees it")).toContain("Google Analytics if you accept analytics cookies");
  });
});
