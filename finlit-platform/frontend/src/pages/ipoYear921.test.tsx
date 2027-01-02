// @vitest-environment jsdom
// Task #921 (PR C): a year of IPOs and the list of years under the IPO dashboard. Names, boards and dates only, newest first; every name is a link.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { byYear, type IpoRow } from "../lib/ipoHistory";

vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title, description, back, meta }: Record<string, React.ReactNode>) => <header><h1>{title}</h1><div>{description}</div>{back}<p>{meta}</p></header> }));
const row = (id: number, name: string, openDate: string | null, listingDate: string | null, more: Partial<IpoRow> = {}) =>
  ({ id, name, symbol: null, board: "sme", status: listingDate ? "listed" : "open", openDate, closeDate: openDate, listingDate, listingPct: 25, gmpPct: 10, ...more }) as IpoRow;
const ROWS = [row(1, "Alpha Tools", "2025-12-30", "2026-01-05"), row(2, "Beta Foods", "2025-03-03", "2025-03-10", { board: "mainboard" }), row(3, "Gamma Steel", "2026-12-17", null, { closeDate: "2026-12-21" }),
  row(4, "Delta Labs", null, "2024-10-14"), row(5, "Epsilon Yarns", null, null, { status: "upcoming" }), ...Array.from({ length: 12 }, (_, i) => row(20 + i, `Zeta ${i}`, "2025-06-02", "2025-06-09"))];
const get = vi.fn(async (p: string): Promise<unknown> => (p === "/api/ipo-docs" ? { docs: {}, notPublic: [] } : { items: ROWS }));
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: (p: string) => get(p) }));
import { IpoYearPage } from "./IpoYear";
import { IpoYears } from "../ipoDashboard/IpoYears";

afterEach(cleanup);
const open = (path: string) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <MemoryRouter initialEntries={[path]}><Routes><Route path="/ipo/year/:year" element={<IpoYearPage />} /><Route path="/ipo" element={<IpoYears rows={ROWS} />} /></Routes></MemoryRouter></QueryClientProvider>);

describe("a year of IPOs", () => {
  it("groups the issues by the year bidding opened, newest first", () => {
    expect(byYear(ROWS).map(([y, r]) => [y, r.length])).toEqual([["2026", 1], ["2025", 14], ["2024", 1]]);
  });
  it("lists the year's issues by month, each linked, with dates and no figure that ranks them", async () => {
    open("/ipo/year/2025");
    const dec = await screen.findByRole("region", { name: "December 2025" });
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("IPO list 2025");
    expect(within(dec).getByRole("link", { name: "Alpha Tools" }).getAttribute("href")).toBe("/ipo/1");
    expect(dec.textContent).toMatch(/SME, listed 5 Jan 2026/);
    expect(screen.getAllByRole("region").map((x) => x.getAttribute("aria-label")).filter(Boolean)).toEqual(["December 2025", "June 2025", "March 2025"]);
    expect(document.body.textContent).toMatch(/14 issues opened for bids in 2025: 1 mainboard and 13 SME/);
    expect(document.body.textContent).toMatch(/not a recommendation to apply/);
    expect(document.body.textContent).not.toMatch(/%|GMP|₹|record begins/);
    expect(within(screen.getByRole("region", { name: "Other years" })).getAllByRole("link").map((a) => a.getAttribute("href"))).toEqual(["/ipo/year/2026", "/ipo/year/2024"]);
  });
  it("a long month is folded for a phone with its offer document buttons in place, and stays open for a reader who comes back (#660 with #927)", async () => {
    open("/ipo/year/2025");
    const june = await screen.findByRole("region", { name: "June 2025" });
    const list = () => june.querySelector("ul.fh-funds--doc")!;
    expect(list().classList.contains("fold660")).toBe(true); expect(list().querySelectorAll("li > .rdoc")).toHaveLength(12);
    fireEvent.click(within(june).getByRole("button", { name: "Show 4 more" })); expect(list().classList.contains("fold660")).toBe(false);
  });
  it("has its whole header while the list loads, so the page does not jump", async () => {
    open("/ipo/year/2025");
    const before = document.querySelector("header")!.textContent!;
    expect(before).toMatch(/IPO list 2025.*The issues that opened for bids in 2025, mainboard and SME\. Each name opens.*not a recommendation to apply/);
    await screen.findByRole("region", { name: "December 2025" });
  });
  it("finds an issue by name and says when nothing matches", async () => {
    open("/ipo/year/2025");
    const box = await screen.findByRole("searchbox", { name: "Find an IPO of 2025" });
    fireEvent.change(box, { target: { value: "beta" } });
    expect(screen.getByRole("status").textContent).toBe("1 of 14");
    fireEvent.change(box, { target: { value: "zzz" } });
    expect(document.body.textContent).toMatch(/No IPO of 2025 matches “zzz”/);
  });
  it("says where the record begins, and where a year is not on record", async () => {
    open("/ipo/year/2024");
    await screen.findByRole("region", { name: "October 2024" });
    expect(document.body.textContent).toMatch(/The record begins in October 2024/);
    cleanup();
    open("/ipo/year/1999");
    expect(await screen.findByRole("heading", { level: 1, name: "No IPO on record for this year" })).toBeTruthy();
    expect(within(screen.getByRole("region", { name: "The years on record" })).getAllByRole("link")).toHaveLength(3);
  });
  it("offers a retry when the list does not load", async () => {
    get.mockRejectedValue(new Error("away"));
    open("/ipo/year/2025");
    expect((await screen.findByRole("alert", {}, { timeout: 4000 })).textContent).toMatch(/could not be loaded/);
    get.mockResolvedValue({ items: ROWS });
  });
  it("lists the years on the IPO page under the same heading as the server", () => {
    open("/ipo");
    const box = screen.getByRole("region", { name: "IPO by year" });
    expect(within(box).getAllByRole("listitem").map((x) => x.textContent)).toEqual(["IPO list 2026 (1)", "IPO list 2025 (14)", "IPO list 2024 (1)"]);
    expect(readFileSync(join(__dirname, "../../../backend/finlit/seo_lists.py"), "utf8")).toContain('YEARS_HEADING = "IPO by year"');
  });
});
