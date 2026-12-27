// @vitest-environment jsdom
// Console > FinLit AI > Cost (the owner, 7 Dec 2026: "also its cost monitoring table"): the totals, each engine side by side, day by day, by kind of
// question, the members who cost the most, and a CSV for Excel.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskCost, costCsv, inr, upShare, type Costs } from "./AskCost";

const asked: string[] = [];
const t = (answers: number, cost: number) => ({ answers, cost, perAnswer: answers ? cost / answers : null });
const data: Costs = { days: 30, since: "2026-11-08", today: "2026-12-07",
  byDay: [{ day: "2026-12-07", engine: "perplexity", model: "perplexity/sonar", answers: 3, input: 3000, output: 600, cacheRead: 0, cacheWrite: 0, webSearches: 2,
    cost: 0.0075, exact: 3, seconds: 4.2, fellBack: 0, members: 2 },
    { day: "2026-12-07", engine: "claude", model: "claude-sonnet-5-5", answers: 5, input: 20000, output: 4000, cacheRead: 30000, cacheWrite: 0, webSearches: 1,
      cost: 0.12, exact: 0, seconds: 9.1, fellBack: 1, members: 4 }],
  totals: { perplexity: { today: t(3, 0.0075), week: t(3, 0.0075), month: t(3, 0.0075), window: t(3, 0.0075) },
    claude: { today: t(5, 0.12), week: t(5, 0.12), month: t(5, 0.12), window: t(5, 0.12) } },
  all: { today: t(8, 0.1275), week: t(8, 0.1275), month: t(8, 0.1275), window: t(8, 0.1275), projectedMonth: 0.56 },
  byType: [{ engine: "perplexity", type: "news", answers: 3, cost: 0.0075, perAnswer: 0.0025, seconds: 4.2 }],
  votes: { perplexity: { up: 3, down: 1 } }, heaviest: [{ member: "m@example.com", plan: "gold", answers: 4, cost: 0.09 }],
  budgets: { perplexity: 2 }, spentToday: { perplexity: 0.0075 }, keys: { claude: true, openai: false, perplexity: true } };
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()),
  apiGet: async (path: string) => { asked.push(path); return data; } }));
afterEach(() => { cleanup(); asked.length = 0; });
const show = () => render(<QueryClientProvider client={new QueryClient()}><AskCost /></QueryClientProvider>);

describe("the cost card's words and CSV", () => {
  it("says thumbs up as a share of the votes, and rupees", () => {
    expect(upShare({ up: 3, down: 1 })).toBe("75% of 4");
    expect(upShare(undefined)).toBe("—");
    expect(inr(0.0075)).toBe("₹0.64");
    expect(inr(12)).toBe("₹1,020");
  });
  it("writes the day-by-day table as CSV for Excel", () => {
    const lines = costCsv(data.byDay).trim().split("\r\n");
    expect(lines[0]).toMatch(/^Day \(IST\),Engine,Model,Answers,Tokens in/);
    expect(lines[1]).toBe("2026-12-07,Perplexity,perplexity/sonar,3,3000,600,0,0,2,0.0075,3,4.2,0,2");
    expect(costCsv([{ ...data.byDay[0], model: 'odd, "name"' }]).split("\r\n")[1]).toContain('"odd, ""name"""');
  });
});

describe("Console > FinLit AI > Cost", () => {
  it("shows the totals, each engine side by side, and the projection", async () => {
    show();
    expect(await screen.findByText("This month at today's pace")).toBeTruthy();
    expect(screen.getByText("$0.5600")).toBeTruthy();
    const side = screen.getByRole("table", { name: /Each engine side by side/ });
    const px = within(side).getByRole("row", { name: /Perplexity/ });
    expect(px.textContent).toContain("75% of 4");
    expect(px.textContent).toContain("$0.0075 of $2");
    expect(within(side).getByRole("row", { name: /ChatGPT/ }).textContent).toContain("(no key)");
    expect(within(side).getByRole("row", { name: /Claude/ }).textContent).toMatch(/No budget: does not answer/);   // was "No cap": since 26 Dec an engine with no budget does not answer
  });
  it("lists day by day with the model, by kind of question and the heaviest members", async () => {
    show();
    const day = await screen.findByRole("table", { name: /Day by day/ });
    expect(within(day).getByRole("row", { name: /perplexity\/sonar/ }).textContent).toContain("All");
    expect(within(day).getByRole("row", { name: /claude-sonnet-5-5/ }).textContent).toContain("Estimated");
    expect(within(screen.getByRole("table", { name: /By kind of question/ })).getByText("News and today's events")).toBeTruthy();
    expect(screen.getByText("m@example.com")).toBeTruthy();
  });
  it("changes the period", async () => {
    show();
    await screen.findByText("This month at today's pace");
    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    expect((screen.getByRole("button", { name: "Last 7 days" }) as HTMLButtonElement).getAttribute("aria-pressed")).toBe("true");
    await vi.waitFor(() => expect(asked).toContain("/api/admin/ask-engine/costs?days=7"));
  });
});
