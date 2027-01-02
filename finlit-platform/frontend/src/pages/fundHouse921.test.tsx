// @vitest-environment jsdom
// Task #921 (PR B): a fund house's page and the list of houses under /funds. Names and types only, A to Z; every name is a link to the fund's own page.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../lib/api";

vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title, description, back, meta }: Record<string, React.ReactNode>) => <header><h1>{title}</h1><div>{description}</div>{back}<p>{meta}</p></header> }));
const funds = Array.from({ length: 13 }, (_, i) => ({ code: 100 + i, name: `ALPHA FUND ${String.fromCharCode(65 + i)}`, category: i ? "Large Cap" : "Mid Cap" }));
const HOUSE = { slug: "alpha", name: "Alpha Mutual Fund", count: 14, disclaimer: "Information only. Not investment advice.",
  groups: [{ label: "Equity", funds }, { label: "Debt", funds: [{ code: 200, name: "Alpha Liquid Fund", category: "Liquid" }] }] };
const get = vi.fn(async (p: string) => {
  if (p === "/api/mf/houses") return { houses: [{ slug: "alpha", name: "Alpha Mutual Fund", count: 14 }, { slug: "beta", name: "Beta Mutual Fund", count: 1 }] };
  if (p === "/api/mf/houses/alpha") return HOUSE;
  throw new ApiError(404, { detail: "No fund house has this address." });
});
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiGet: (p: string) => get(p) }));
import { FundHousePage } from "./FundHouse";
import { FundHouses } from "../mf/FundHouses";

afterEach(cleanup);
const open = (path: string, el = <FundHousePage />) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
  <MemoryRouter initialEntries={[path]}><Routes><Route path="/funds/house/:slug" element={el} /><Route path="/funds" element={<FundHouses />} /></Routes></MemoryRouter></QueryClientProvider>);

describe("a fund house", () => {
  it("lists a fund without a Direct Growth plan in a last group, outside the count (task #922)", async () => {
    get.mockImplementationOnce(async () => ({ ...HOUSE, others: [{ code: 300, name: "Alpha Bond Fund Regular Growth", category: "Liquid" }] }) as never);
    open("/funds/house/alpha");
    const last = await screen.findByRole("region", { name: "Funds without a Direct Growth plan" });
    expect(within(last).getByRole("link").getAttribute("href")).toBe("/funds/300");
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "bond" } });
    expect(screen.getByRole("status").textContent).toBe("0 of 14");
    expect(screen.queryByText(/No fund of this house matches/)).toBeNull();
    expect(within(screen.getByRole("region", { name: "Funds without a Direct Growth plan" })).getAllByRole("link")).toHaveLength(1);
  });
  it("lists its funds by type, each linked, with the disclaimer and no figure that ranks them", async () => {
    open("/funds/house/alpha");
    const equity = await screen.findByRole("region", { name: "Equity" });
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Alpha Mutual Fund: all funds");
    const links = within(equity).getAllByRole("link");
    expect(links).toHaveLength(13);
    expect([links[0].getAttribute("href"), links[0].textContent]).toEqual(["/funds/100", "Alpha Fund A"]);
    expect(within(screen.getByRole("region", { name: "Debt" })).getByRole("link").getAttribute("href")).toBe("/funds/200");
    expect(document.body.textContent).toMatch(/Not investment advice/);
    expect(document.body.textContent).toMatch(/A to Z within each type, not a ranking/);
    expect(document.body.textContent).not.toMatch(/%/);
  });
  it("narrows the list by name or type and says when nothing matches", async () => {
    open("/funds/house/alpha");
    const box = await screen.findByRole("searchbox", { name: "Find a fund of Alpha Mutual Fund" });
    fireEvent.change(box, { target: { value: "liquid" } });
    expect(screen.getByRole("status").textContent).toBe("1 of 14");
    expect(screen.queryByRole("region", { name: "Equity" })).toBeNull();
    fireEvent.change(box, { target: { value: "zzz" } });
    expect(document.body.textContent).toMatch(/No fund of this house matches “zzz”/);
  });
  it("has its whole header while the list loads, so the page does not jump", async () => {
    open("/funds/house/alpha");
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Fund house: all funds");
    const before = document.querySelector("header")!.textContent!;
    expect(before).toMatch(/The funds in the Direct plan with the Growth option\. Each name opens/);
    expect(before).toMatch(/Not investment advice/);
    await screen.findByRole("region", { name: "Equity" });
  });
  it("says so when no house has the address", async () => {
    open("/funds/house/nope");
    expect((await screen.findByRole("heading", { level: 1, name: "No fund house at this address" }))).toBeTruthy();
    expect(screen.getByRole("link", { name: "all mutual funds and their fund houses" }).getAttribute("href")).toBe("/funds");
  });
  it("is listed with its count under the funds", async () => {
    open("/funds");
    const box = await screen.findByRole("region", { name: "Fund houses, A to Z" });
    expect(within(box).getAllByRole("listitem").map((x) => x.textContent)).toEqual(["Alpha Mutual Fund (14)", "Beta Mutual Fund (1)"]);
    expect(within(box).getAllByRole("link")[0].getAttribute("href")).toBe("/funds/house/alpha");
  });
});
