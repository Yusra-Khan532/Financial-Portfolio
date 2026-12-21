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
  it("marks one table row, never the whole page (the owner's check, 22 Dec 2026)", () => {
    const rows = ["Particulars Q2 FY27 Q1 FY27 Q2 FY26", "Interest earned 9,512.40 9,301.11 8,844.07", "Gross NPA (%) 2.39 2.92 3.85",
      "Net NPA (%) 0.45 0.55 0.69", "Capital adequacy ratio (%) 17.10 16.83 15.89"];
    const m = markSentences(rows.join("\n"), "2.39%");
    expect(m.filter((x) => x.hit).map((x) => x.s)).toEqual(["Gross NPA (%) 2.39 2.92 3.85"]);
    expect(m).toHaveLength(5);
  });
  it("marks only the words around the figure in a long run of text with no stops", () => {
    const filler = Array.from({ length: 60 }, (_, i) => `item${i} ${i * 3}`).join(" ");
    const m = markSentences(`${filler} Gross NPA ratio 2.39 for the quarter ${filler}`, "2.39");
    const hit = m.filter((x) => x.hit);
    expect(hit).toHaveLength(1);
    expect(hit[0].s).toContain("Gross NPA ratio 2.39");
    expect(hit[0].s.length).toBeLessThan(160);
    expect(m.map((x) => x.s).join(" ").replace(/\s+/g, " ")).toBe(`${filler} Gross NPA ratio 2.39 for the quarter ${filler}`);   // nothing lost
  });
  it("windows the figure when the page prints thousands commas the link does not have (B3's review)", () => {
    const filler = Array.from({ length: 60 }, (_, i) => `item${i} ${i * 3}`).join(" ");
    const hit = markSentences(`${filler} Net profit 12,075 crore ${filler}`, "₹12075 Cr").filter((x) => x.hit);
    expect(hit).toHaveLength(1);
    expect(hit[0].s).toContain("12,075");
    expect(hit[0].s.length).toBeLessThan(160);
    const dot = markSentences(`${filler} Gross NPA 2.39 per cent ${filler}`, "2.39%").filter((x) => x.hit);
    expect(dot).toHaveLength(1);
    expect(dot[0].s).toContain("2.39");                                       // a decimal point is matched as a point, not any character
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
