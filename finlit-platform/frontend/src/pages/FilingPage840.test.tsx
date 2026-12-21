// @vitest-environment jsdom
// Task #840 (FinLit AI plan D7): a figure of an answer opens its filing page with the sentences holding it marked; the exchange's file at that page.
import { cleanup, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { FilingPage, figureDigits, markSentences } from "./FilingPage";
import { safeFigureCheck } from "../components/AskFigureCheck";

const PAGE = { symbol: "TCS", document: "Results filing", title: "Q2 FY27 results", filed: "2026-10-17", page: 7, pages: 32,
  text: "Revenue from operations was 65,799 crore. Net profit was 12,075 crore, up 1.4% on a year earlier. Other income fell.",
  source: "https://nsearchives.nseindia.in/corporate/TCS.pdf#page=7" };
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: async () => PAGE }));
beforeAll(() => { Element.prototype.scrollIntoView = () => {}; });
afterEach(cleanup);

describe("a filing page from an answer's figure", () => {
  it("finds the figure's digits with or without its commas", () => {
    expect(figureDigits("₹12,075 Cr")).toBe("12,075");
    expect(figureDigits("1.4%")).toBe("1.4");
    expect(figureDigits("x")).toBeNull();
    const m = markSentences(PAGE.text, "₹12075 Cr");
    expect(m.map((x) => x.hit)).toEqual([false, true, false]);
  });
  it("marks the sentence, names the page and opens the exchange's file at it", async () => {
    render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/filing/0123456789abcdef/7?f=%E2%82%B912%2C075%20Cr"]}>
      <Routes><Route path="/filing/:id/:page" element={<FilingPage />} /></Routes></MemoryRouter></QueryClientProvider>);
    expect(await screen.findByRole("heading", { name: "Results filing, 17 Oct 2026: page 7 of 32" })).toBeTruthy();
    expect(screen.getByText(/Net profit was 12,075 crore/).tagName).toBe("MARK");
    expect(screen.getByText(/Revenue from operations/).tagName).toBe("SPAN");
    expect(screen.getByRole("link", { name: /Open the exchange's file at page 7/ }).getAttribute("href")).toBe(PAGE.source);
    expect(screen.getByRole("link", { name: "Page 8" }).getAttribute("href")).toBe("/filing/0123456789abcdef/8?f=%E2%82%B912%2C075%20Cr");
  });
  it("the answer's figure check accepts the link", () => {
    const fc = safeFigureCheck({ figures: 1, found: 1, line: "1 figure, found in what FinLit read", items: [{ text: "₹12,075 Cr", found: true,
      source: { label: "Results filing, 17 Oct 2026, p.7", to: "/filing/0123456789abcdef/7?f=%E2%82%B912%2C075%20Cr" } }] });
    expect(fc?.items[0].source?.to).toBe("/filing/0123456789abcdef/7?f=%E2%82%B912%2C075%20Cr");
  });
});
