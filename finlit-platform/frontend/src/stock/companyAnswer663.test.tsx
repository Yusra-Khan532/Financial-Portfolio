// @vitest-environment jsdom
// Task #663 (search pipeline S3, Phase 1 part 2): the company report shows the crawler page's own answer and questions, so people and search engines
// read the same text. The words come from GET /api/stocks/<symbol>/answers (one backend function for both). Every company and figure here is made up.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";
import { CompanyAnswer } from "./CompanyAnswer";
import { PageFaqs } from "../components/PageFaqs";

const asked: string[] = [];
let reply: unknown = null;
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (path: string) => { asked.push(path); if (reply instanceof Error) throw reply; return reply; } };
});

const EXIND = {
  symbol: "EXIND", heading: "How healthy is Example Industries financially?",
  answer: ["Over the last twelve months Example Industries reported a debt to equity ratio of 0.00 and an operating margin of 15.0% (consolidated figures to FY26).",
    "Each figure is worked out from its filings; the report shows the working."],
  questionsHeading: "Questions about Example Industries",
  questions: [{ q: "Is Example Industries debt free?", a: "Example Industries' debt to equity ratio was 0.00 over the last twelve months." },
    { q: "When are Example Industries' next results?", a: "Example Industries has announced a board meeting for its results on 20 Jan 2027, as listed in FinLit's results calendar." }],
};

const draw = (ui: React.ReactNode, at = "/stocks/EXIND") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[at]}>{ui}</MemoryRouter></QueryClientProvider>);

beforeEach(() => { asked.length = 0; reply = EXIND; });
afterEach(cleanup);

describe("the answer in Company overview", () => {
  it("shows the crawler page's heading and sentences, asked of the answers route", async () => {
    const { container } = draw(<CompanyAnswer symbol="exind" />);
    await waitFor(() => expect(container.querySelector(".ca-card")).not.toBeNull());
    expect(container.querySelector(".ca-h")!.textContent).toBe("How healthy is Example Industries financially?");
    expect(container.querySelector(".ca-p")!.textContent).toBe(EXIND.answer.join(" ").replace("an operating margin of", "an operating margin (after depreciation) of"));   // 25 Dec 2026: named as in Profitability
    expect(asked).toEqual(["/api/stocks/EXIND/answers"]);
  });
  it("shows nothing while the figures are not in, or for a company we do not list", async () => {
    reply = { ...EXIND, answer: [], questions: [] };
    const a = draw(<CompanyAnswer symbol="EXIND" />);
    await waitFor(() => expect(asked.length).toBe(1));
    expect(a.container.innerHTML).toBe("");
    cleanup();
    reply = new ApiError(404, { status: "not_found" });
    const b = draw(<CompanyAnswer symbol="NOSUCH" />);
    await waitFor(() => expect(asked.length).toBe(2));
    expect(b.container.innerHTML).toBe("");
  });
});

describe("the company's questions in the page's questions box", () => {
  it("are listed under the report's own questions, each opening to its dated answer, and counted", async () => {
    const { container } = draw(<PageFaqs />);
    await waitFor(() => expect(screen.getByText("Questions about Example Industries")).toBeTruthy());
    const q = screen.getByRole("button", { name: /When are Example Industries' next results\?/ });
    fireEvent.click(q);
    expect(screen.getByText(EXIND.questions[1].a)).toBeTruthy();
    expect(container.querySelector("#pfq-h small")!.textContent).toMatch(/^\d+ questions$/);
    const n = Number(container.querySelector("#pfq-h small")!.textContent!.split(" ")[0]);
    expect(n).toBe(container.querySelectorAll("button.pfq-q").length);
    expect(asked).toEqual(["/api/stocks/EXIND/answers"]);
  });
  it("are not asked for on any other page", async () => {
    draw(<PageFaqs />, "/screener");
    await new Promise((r) => setTimeout(r, 20));
    expect(asked).toEqual([]);
  });
});
