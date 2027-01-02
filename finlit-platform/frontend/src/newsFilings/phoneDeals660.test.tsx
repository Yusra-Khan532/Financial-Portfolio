// @vitest-environment jsdom
// Task #660 (X4): the deals as a list on a phone.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import type { Deal } from "../lib/deals";

vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), useSearchIndex: () => ({ data: { fields: [], rows: [["DIXON", "Dixon Technologies (India)"]] } }) }));
const { clientName, dealValue, PhoneDeals } = await import("./PhoneDeals");
afterEach(cleanup);

const D: Deal = { id: 1, exchange: "NSE", kind: "bulk", day: "2026-12-30", symbol: "DIXON", name: "Dixon Techno (India)", client: "NK SECURITIES RESEARCH PRIVATE LIMITED", clientKey: "nk", side: "sell",
  qty: 512000, price: 11500.5, valueCr: 588.8, remarks: null, alsoBlock: true, alsoBulk: false, source: "", pctEquity: null, dayClose: null, closeNow: 11600, closeAt: null, sinceDealPct: 0.87, sinceNote: null };
const show = (rows: Deal[], onClient = vi.fn(), onSymbol = vi.fn()) => { render(<MemoryRouter><PhoneDeals rows={rows} onClient={onClient} onSymbol={onSymbol} /></MemoryRouter>); return { onClient, onSymbol }; };

it("writes a client in ordinary letters, without Private Limited, and keeps LLP", () => {
  expect(clientName("NK SECURITIES RESEARCH PRIVATE LIMITED")).toBe("NK Securities Research");
  expect(clientName("GRAVITON RESEARCH CAPITAL LLP")).toBe("Graviton Research Capital LLP");
  expect(clientName("SBI MUTUAL FUND")).toBe("SBI Mutual Fund");
  expect(clientName("MORGAN STANLEY ASIA SINGAPORE PTE. LTD.")).toBe("Morgan Stanley Asia Singapore");
  expect(clientName("iMarketNext Pvt Ltd")).toBe("iMarketNext");
});

it("says the full company, the value, who sold, the kind, the exchange and the day, before any tap", () => {
  show([D]);
  const t = screen.getByRole("button").textContent!;
  for (const x of ["Dixon Technologies (India)", "₹589 Cr", "Sold", "NK Securities Research", "Bulk", "NSE", "30 Dec 2026"]) expect(t).toContain(x);
  expect(dealValue(9.04)).toBe("₹9.0 Cr");
  expect(dealValue(null)).toBe("Value not given");
});

it("opens the rest on a tap, with the reason for a blank and the client as filed", () => {
  const f = show([D]);
  const row = screen.getByRole("button");
  expect(row.getAttribute("aria-expanded")).toBe("false");
  fireEvent.click(row);
  expect(row.getAttribute("aria-expanded")).toBe("true");
  for (const x of ["₹11,500.50", "5,12,000 shares", "Its share count is not held", "+0.87% since the deal", "Also in the block list", D.client!]) expect(document.body.textContent).toContain(x);
  expect(screen.getByRole("link", { name: "Company report" }).getAttribute("href")).toBe("/stocks/DIXON");
  fireEvent.click(screen.getByRole("button", { name: "All deals by this client" }));
  expect(f.onClient).toHaveBeenCalledWith("nk");
});

it("says so when NSE published no client, and offers no client list", () => {
  show([{ ...D, client: null, clientKey: null }]);
  fireEvent.click(screen.getByRole("button"));
  expect(document.body.textContent).toContain("Client not published");
  expect(screen.queryByRole("button", { name: "All deals by this client" })).toBeNull();
});
