// @vitest-environment jsdom
// Console > Monitoring, AI and search crawlers (task #678; finlit/crawlers.py). The numbers here are made up.
import { cleanup, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { CrawlerReport } from "./CrawlerVisits";

const asked: string[] = [];
let REPORT: CrawlerReport | Error;
vi.mock("../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../lib/api")>()), apiGet: async (url: string) => { asked.push(url); if (REPORT instanceof Error) throw REPORT; return REPORT; } }));
import { CrawlerVisits, crawlerLines } from "./CrawlerVisits";

const row = (total: number, kinds: Record<string, number>, status: Record<string, number>) => ({ total, kinds, status });
const days = (): CrawlerReport["days"] => Array.from({ length: 14 }, (_, i) => ({ date: `2026-12-${String(13 - i).padStart(2, "0")}`, bots: {} }));
const base = (): CrawlerReport => {
  const d = days();
  d[0].bots = { GPTBot: row(5, { page: 3, robots: 1, llms: 1 }, { "2xx": 4, "4xx": 1 }), Googlebot: row(2, { page: 2 }, { "2xx": 2 }) };
  d[3].bots = { GPTBot: row(4, { page: 4 }, { "2xx": 4 }), "ChatGPT-User": row(1, { mcp: 1 }, { "2xx": 1 }) };
  d[10].bots = { Googlebot: row(20, { page: 18, sitemap: 2 }, { "2xx": 19, "5xx": 1 }) };
  return { days: d, bots: ["OAI-SearchBot", "ChatGPT-User", "GPTBot", "Googlebot"], kinds: ["page", "robots", "sitemap", "llms", "mcp", "api", "file"], note: "Counted as requests arrive, by the name in the User-Agent (not checked against each bot's addresses)." };
};
const open = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><CrawlerVisits /></QueryClientProvider>);
afterEach(() => { cleanup(); asked.length = 0; });

describe("Console > Monitoring: AI and search crawlers", () => {
  it("adds up today, 7 days and 14 days per bot, most visits first", () => {
    const lines = crawlerLines(base());
    expect(lines.map((l) => l.bot)).toEqual(["Googlebot", "GPTBot", "ChatGPT-User"]);
    expect(lines[0]).toMatchObject({ today: 2, week: 2, all: 22, pages: 20, files: 2, mcp: 0, errors: 1 });
    expect(lines[1]).toMatchObject({ today: 5, week: 9, all: 9, pages: 7, files: 2, errors: 1 });
    expect(lines[2]).toMatchObject({ today: 0, week: 1, all: 1, mcp: 1 });
  });

  it("asks for 14 days and shows one row per bot with the note on how it is counted", async () => {
    REPORT = base(); open();
    await screen.findByRole("heading", { name: "AI and search crawlers (last 14 days)" });
    const table = await screen.findByRole("table");
    expect(asked).toEqual(["/api/admin/crawlers?days=14"]);
    const rows = within(table).getAllByRole("row").slice(1).map((r) => r.textContent);
    expect(rows).toEqual(["Googlebot222220201", "GPTBot5997201", "ChatGPT-User0110010"]);
    expect(document.body.textContent).toContain("not checked against each bot's addresses");
  });

  it("says so when no crawler has come, and when the counts cannot be read", async () => {
    REPORT = { ...base(), days: days() }; open();
    expect(await screen.findByText("No crawler has visited in this period yet.")).toBeTruthy();
    cleanup();
    REPORT = new Error("boom"); open();
    expect(await screen.findByText("The crawler counts could not be loaded.")).toBeTruthy();
  });
});
