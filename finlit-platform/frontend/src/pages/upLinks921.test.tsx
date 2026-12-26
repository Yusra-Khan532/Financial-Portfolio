// @vitest-environment jsdom
// Task #921 (PR D): the links up a level that people see, as in the server's breadcrumb: a fund to its fund house, an IPO report back to its year.
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: async () => ({ houses: [{ slug: "alpha", name: "Alpha Mutual Fund", count: 3 }] }) }));
import { HouseLink } from "../mf/FundHouses";
import { backTo } from "./IpoReport";

afterEach(cleanup);
const show = (amc: string) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><p data-testid="p">Up<HouseLink amc={amc} /></p></MemoryRouter></QueryClientProvider>);

it("a fund links its fund house's page", async () => {
  show("Alpha Mutual Fund");
  expect((await screen.findByRole("link", { name: "Alpha Mutual Fund: all funds" })).getAttribute("href")).toBe("/funds/house/alpha");
});
it("a house with no page is not linked", async () => {
  show("Other Mutual Fund");
  await new Promise((r) => setTimeout(r, 50));
  expect(screen.getByTestId("p").textContent).toBe("Up");
});
it("while the list loads, the link's own words keep its room, unseen and unread, then the link alone is there (task #666)", async () => {
  show("Alpha Mutual Fund");
  const p = screen.getByTestId("p"), wait = p.querySelector(".room-kept")!;
  expect([p.textContent, wait.getAttribute("aria-hidden"), p.querySelector("a")]).toEqual(["Up · Alpha Mutual Fund: all funds", "true", null]);
  await screen.findByRole("link", { name: "Alpha Mutual Fund: all funds" });
  expect([p.textContent, p.querySelector(".room-kept")]).toEqual(["Up · Alpha Mutual Fund: all funds", null]);
});
it("an IPO report opened from a year's list goes back to it, and only to addresses of the IPO pages", () => {
  expect(backTo({ from: "/ipo/year/2025" })).toEqual({ to: "/ipo/year/2025", label: "IPO list 2025" });
  expect(backTo({ from: "/ipo?tab=listed" }).to).toBe("/ipo?tab=listed");
  for (const from of ["/ipo/year/2025/x", "/ipo/year/20255", "https://example.test/ipo/year/2025", undefined]) expect(backTo({ from }).to).toBe("/ipo?view=all");
});
