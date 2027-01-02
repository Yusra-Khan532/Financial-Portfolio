// @vitest-environment jsdom
// Task #751 (Chinmay Jain, the change spec), A1: the "AI summary - SWOT" card on the fund page. It reads the stored summary only (never a model call),
// sits under the hero (after the AUM-watch strip) and above the 01-09 section bar, wears the company brief's card, shows four blocks of at most two
// lines with the spec's footer, and is not drawn at all when there is no summary, the summary is partial, or the load fails.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";

const S = vi.hoisted(() => ({ answer: null as unknown, fail: false, paths: [] as string[] }));
vi.mock("../../lib/mf", async (orig) => ({ ...(await orig<typeof import("../../lib/mf")>()),
  mfGet: async (path: string) => { S.paths.push(path); if (S.fail) throw new Error("503"); return S.answer; } }));

const { AiSwotCard, AI_SWOT_FOOTER, AI_SWOT_TITLE, shown } = await import("./AiSwot751");

const FULL = { code: 120503, strengths: ["Three-year return of 15.68% a year, above the similar-fund median of 14.02%"], weaknesses: ["Five-year return below the similar-fund median"],
  opportunities: ["Holdings spread over 52 companies", "Expense ratio of 0.71% for the Direct plan", "a third line the card never shows"],
  threats: ["Financial Services makes up 31.2% of the portfolio"], asOf: "2026-12-17", holdingsAsOf: "2026-11-30", footer: AI_SWOT_FOOTER };

const draw = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><AiSwotCard code={120503} /></QueryClientProvider>);
afterEach(() => { cleanup(); S.answer = null; S.fail = false; S.paths = []; });

describe("task #751 A1: the AI summary (SWOT) card", () => {
  it("shows the spec's title, the four blocks with at most two lines each, the dates and the footer, read from the stored summary", async () => {
    S.answer = FULL;
    const { container } = draw();
    await screen.findByRole("heading", { name: AI_SWOT_TITLE });
    expect(S.paths).toEqual(["/api/mf/120503/ai-swot"]);
    const blocks = [...container.querySelectorAll(".msw751-q")].map((b) => [b.querySelector("h3")!.textContent, [...b.querySelectorAll("li")].map((li) => li.textContent)]);
    expect(blocks).toEqual([["Strengths", FULL.strengths], ["Weaknesses", FULL.weaknesses], ["Opportunities", FULL.opportunities.slice(0, 2)], ["Threats", FULL.threats]]);
    expect(container.querySelector(".msw751-foot")!.textContent).toBe("AI-generated from fund data. Information only, not investment advice.");
    expect(container.textContent).toContain("Figures as of 17 Dec 2026, holdings as of 30 Nov 2026");
    expect(container.querySelector("section")!.className).toBe("block cb msw751");   // the company brief's card, used as it is
  });

  it("shows the server's title and footer, so a card written by FinLit's rules says so and is not called an AI summary", async () => {
    S.answer = { ...FULL, title: "Fund summary - SWOT", footer: "Written by FinLit's rules from fund data. Information only, not investment advice." };
    const { container } = draw();
    await screen.findByRole("heading", { name: "Fund summary - SWOT" });
    expect(container.textContent).not.toMatch(/\bAI\b/);
    expect(container.querySelector(".msw751-foot")!.textContent).toBe("Written by FinLit's rules from fund data. Information only, not investment advice.");
  });

  it("is not drawn at all (no empty box, no error text) without a summary, with a partial one, or when the load fails", async () => {
    for (const answer of [{ code: 1, unavailable: "No AI summary has been written for this fund yet." }, { ...FULL, threats: [] }]) {
      S.answer = answer;
      const { container } = draw();
      await waitFor(() => expect(S.paths.length).toBeGreaterThan(0));
      await new Promise((r) => setTimeout(r, 20));
      expect(container.innerHTML).toBe("");
      cleanup(); S.paths = [];
    }
    S.fail = true;
    const { container } = draw();
    await waitFor(() => expect(S.paths.length).toBe(1));
    await new Promise((r) => setTimeout(r, 20));
    expect(container.innerHTML).toBe("");
    expect(shown(undefined)).toBe(false);
  });

  it("sits under the hero, after the AUM-watch strip and before the 01-09 section bar, and the page makes no model call", () => {
    const src = readFileSync(join(__dirname, "FundReport.tsx"), "utf8");
    const at = (s: string) => { const i = src.indexOf(s); expect(i, s).toBeGreaterThan(-1); return i; };
    expect(at("<AumWatchPanel code={r.d.code} />")).toBeLessThan(at("<AiSwotCard code={r.d.code} />"));
    expect(at("<AiSwotCard code={r.d.code} />")).toBeLessThan(at('<nav className="msr-secbar"'));
    const card = readFileSync(join(__dirname, "AiSwot751.tsx"), "utf8");
    expect(card).not.toMatch(/anthropic|messages\.create|\/api\/ask/);
  });

  it("its styles only make the borrowed card compact and lay out the blocks, scoped to the card, with site tokens only", () => {
    const css = readFileSync(join(__dirname, "../../styles/mfswot751.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const sels = [...css.matchAll(/([^{}@]+)\{/g)].map((m) => m[1].trim()).filter((s) => s && !s.startsWith("(") && !/^media/.test(s));
    expect(sels.length).toBeGreaterThan(5);
    for (const s of sels) expect(s, s).toMatch(/\.msw751/);
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(/i);
  });
});
