// @vitest-environment jsdom
// Global Desk Part 19 (task #648, docs/WORLD.md D117-D120): saved feeds, alerts and the exposure digest.
//   * A saved feed is the desk's own address: only the keys the desk has, "My holdings" from the shares still held.
//   * The desk's "Save this feed" posts the filters in use under a name; a full plan shows its number and the plans.
//   * /world/alerts: closed while the desk is closed, "not open yet" while world_alerts is off, the alerts with what each reached, the saved feeds
//     (rename, alerts, delete with a second press) and the preferences (each change saved at once).
//   * /world/digest: grouped by holding and by driver with the line "How this reaches India"; the fixed disclaimer on both pages.
// The figures here are made up for the test.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SaveFeedControl } from "../components/world/SavedFeeds";
import { FIXED_DISCLAIMER } from "../lib/pageDisclaimer";
import { feedParams, hasFeed, heldSymbols, quietText, sameFeed } from "../lib/worldAlerts";
import { WorldAlertsPage } from "./WorldAlerts";
import { WorldDigestPage } from "./WorldDigest";

const FEED = { id: 7, name: "Energy", params: { tagged: "crude-oil", hold: "1" }, query: "tagged=crude-oil&hold=1", href: "/world?tagged=crude-oil&hold=1&feed=7",
  parts: ["Matched driver: Crude oil", "My holdings"], alert: true, createdAt: "2026-12-11T10:00:00+00:00", updatedAt: "2026-12-11T10:00:00+00:00" };
const PARTS = { feeds: true, shares: true, funds: true, instant: true };
const ALERTS = { line: "Alerts on new world stories that FinLit counts as market-moving and that reach your saved feeds, holdings or watchlists.",
  label: "Exposure, not a forecast", disclaimer: "x", released: true, parts: PARTS, locks: [],
  alerts: [{ id: 1, storyId: 41, title: "Brent crude climbs on supply worries", body: "A high-importance story about Crude oil touches 1 of your holdings. Exposure, not a forecast.",
    href: "/world/story/41", status: "queued", statusLabel: "Waiting for your quiet hours to end", when: "21:10 today", at: "2026-12-11T15:40:00+00:00",
    reached: [{ where: "holding", whereLabel: "Your holdings", name: "Reliance Industries Ltd", symbol: "RELIANCE", kindLabel: "Linked through a filing", line: "Crude oil: linked through ..." }] }] };
const PREFS = { holdings: true, watchlists: true, emailAlerts: false, quietStart: 22, quietEnd: 7, dailyCap: 5, digestDaily: false, digestWeekly: false, digestEmail: false };
const STORY = { id: 41, title: "Brent crude climbs on supply worries", headlineHeld: false, href: "/world/story/41", outlet: "The Economic Times", outlets: 8, when: "21:10 today",
  lastSeen: "2026-12-11T15:40:00+00:00", importance: "Medium", how: "filing", kindLabel: "Linked through a filing",
  line: "Crude oil: linked through imported raw materials, share of raw materials: 72% (Integrated Annual Report 2025-26, FY26, p. 205)", driver: "crude-oil" };
const DIGEST = { period: "daily", label: "Daily exposure digest", line: "The world stories of this period that reached your holdings.", from: "", to: "", preview: true,
  periodText: "10 Dec, 21:00 to 11 Dec 2026, 21:00 IST", builtAt: "", stories: 1, empty: null, locked: {}, label2: "Exposure, not a forecast",
  holdings: [{ key: "RELIANCE", name: "Reliance Industries Ltd", href: "/stocks/RELIANCE", symbol: "RELIANCE", stories: [STORY], more: 0 }], watchlist: [], funds: [], feeds: [],
  drivers: [{ code: "crude-oil", name: "Crude oil", href: "/world/drivers/crude-oil", channel: "How this reaches India: through the input cost channel.", reaches: ["Reliance Industries Ltd"], stories: [STORY] }],
  method: ["A story is listed when the market gate keeps it as market-moving and it reaches something you follow."],
  disclaimer: "Describes how world stories reach what you follow, from FinLit's channel rules and the companies' own reports; exposure, not a forecast. Information only, not investment advice." };

const data = vi.hoisted(() => ({ status: { desk: true, adminOnly: false, flags: { alerts: true, companyStats: false, publicMetrics: false, adminOnly: [] } } as unknown,
  feeds: [] as unknown[], full: false, sent: [] as [string, string, unknown][], prefs: null as unknown, fail: null as null | { status: number; body: unknown } }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuthMaybe: () => ({ user: { id: "u1", email: "m@example.com" } }) }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real,
    apiGet: async (url: string) => {
      if (url === "/api/world/status") return data.status;
      if (url === "/api/world/feeds") return { feeds: data.feeds, limit: 1, full: data.full, fullText: data.full ? "Your plan keeps 1 saved feed. Delete one to save another, or see the plans." : null, alerts: true, label: "x" };
      if (url === "/api/world/alerts") return ALERTS;
      if (url === "/api/world/alerts/prefs") return { prefs: data.prefs || PREFS, capChoices: [3, 5, 10], parts: PARTS, locks: [] };
      if (url === "/api/world/digests") return { digests: [] };
      if (url.startsWith("/api/world/digest/preview")) return { digest: DIGEST };
      throw new Error(url);
    },
    apiSend: async (method: string, url: string, body?: unknown) => {
      data.sent.push([method, url, body]);
      if (data.fail) throw new real.ApiError(data.fail.status, data.fail.body as never);
      if (url === "/api/world/feeds") return { feed: { ...FEED, id: 9, name: (body as { name: string }).name } };
      if (url === "/api/world/alerts/prefs") return { prefs: { ...PREFS, ...(body as object) }, capChoices: [3, 5, 10], parts: PARTS, locks: [] };
      return { feed: FEED, deleted: 7 };
    },
  };
});
afterEach(() => { cleanup(); data.feeds = []; data.full = false; data.sent = []; data.prefs = null; data.fail = null;
  data.status = { desk: true, adminOnly: false, flags: { alerts: true, companyStats: false, publicMetrics: false, adminOnly: [] } }; });
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const show = (path: string, el: React.ReactNode, route = path.split("?")[0]) => render(
  <QueryClientProvider client={client()}><MemoryRouter initialEntries={[path]}><Routes><Route path={route} element={el} /><Route path="*" element={<p>elsewhere</p>} /></Routes></MemoryRouter></QueryClientProvider>);

describe("a saved feed is the desk's own address (D117)", () => {
  it("keeps only the desk's keys, and says when there is something to save", () => {
    const p = new URLSearchParams("tab=us&driver=rupee&story=12&hold=1&feed=3&limit=9");
    expect(feedParams(p)).toEqual({ tab: "us", driver: "rupee", hold: "1" });
    expect(hasFeed(new URLSearchParams("story=12&feed=3"))).toBe(false);
    expect(sameFeed(FEED, new URLSearchParams("tagged=crude-oil&hold=1&feed=7"))).toBe(true);
    expect(sameFeed(FEED, new URLSearchParams("tagged=crude-oil&hold=1&tab=us&feed=7"))).toBe(false);
  });
  it("my holdings are the shares still held", () => {
    expect(heldSymbols([{ symbol: "infy", qty: 10 }, { symbol: "INFY", qty: 10, side: "sell" }, { symbol: "TCS", qty: 5 }, { symbol: "ITC", qty: 3, owned: false }])).toEqual(["TCS"]);
  });
  it("quiet hours in words", () => {
    expect(quietText(22, 7)).toBe("22:00 to 07:00 IST");
    expect(quietText(5, 5)).toBe("No quiet hours");
  });
});

describe("Save this feed on the desk", () => {
  it("posts the filters in use under a name", async () => {
    show("/world?tagged=crude-oil&hold=1&story=4", <SaveFeedControl params={new URLSearchParams("tagged=crude-oil&hold=1&story=4")} />, "/world");
    fireEvent.click(await screen.findByRole("button", { name: "Save this feed" }));
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Energy" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(data.sent).toEqual([["POST", "/api/world/feeds", { name: "Energy", params: { tagged: "crude-oil", hold: "1" } }]]));
  });
  it("is not offered while no filter is in use, and a full plan says its number", async () => {
    show("/world", <SaveFeedControl params={new URLSearchParams("")} />);
    expect(((await screen.findByRole("button", { name: "Save this feed" })) as HTMLButtonElement).disabled).toBe(true);
    cleanup();
    data.full = true;
    data.feeds = [FEED];
    show("/world?driver=rupee", <SaveFeedControl params={new URLSearchParams("driver=rupee")} />, "/world");
    expect(await screen.findByRole("combobox", { name: "Open a saved feed" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Save this feed" }));
    expect(screen.getByText("Your plan keeps 1 saved feed. Delete one to save another, or see the plans.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "See the plans" }).getAttribute("href")).toBe("/plans");
  });
});

describe("/world/alerts", () => {
  it("is closed while the desk is closed", async () => {
    data.status = { desk: false, adminOnly: false, flags: { alerts: false } };
    show("/world/alerts", <WorldAlertsPage />);
    expect(await screen.findByRole("heading", { name: "The Global Desk is not open yet" })).toBeTruthy();
    expect(data.sent).toEqual([]);
  });
  it("says alerts are not open while world_alerts is off, and saved feeds still work", async () => {
    data.status = { desk: true, adminOnly: false, flags: { alerts: false } };
    data.feeds = [FEED];
    show("/world/alerts", <WorldAlertsPage />);
    expect(await screen.findByRole("heading", { name: "Alerts are not open yet" })).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Saved feeds" }));
    expect(await screen.findByRole("link", { name: "Energy" })).toBeTruthy();
  });
  it("lists each alert with what it reached, and the fixed disclaimer", async () => {
    show("/world/alerts", <WorldAlertsPage />);
    const row = (await screen.findByRole("link", { name: "Brent crude climbs on supply worries" })).closest("li")!;
    expect(within(row).getByText("Waiting for your quiet hours to end")).toBeTruthy();
    expect(within(row).getByText("Your holdings")).toBeTruthy();
    expect(within(row).getByRole("link", { name: "Reliance Industries Ltd" }).getAttribute("href")).toBe("/stocks/RELIANCE");
    expect(screen.getByText((_t, el) => el?.className === "wfa-disc" && (el.textContent ?? "").endsWith(FIXED_DISCLAIMER))).toBeTruthy();
  });
  it("saved feeds: rename, alerts off, delete only on the second press", async () => {
    data.feeds = [FEED];
    show("/world/alerts?tab=feeds", <WorldAlertsPage />);
    expect(await screen.findByText("Matched driver: Crude oil")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open on the desk" }).getAttribute("href")).toBe(FEED.href);
    fireEvent.click(screen.getByRole("checkbox", { name: "Alerts" }));
    await waitFor(() => expect(data.sent).toContainEqual(["PATCH", "/api/world/feeds/7", { alert: false }]));
    fireEvent.click(screen.getByRole("button", { name: "Rename" }));
    fireEvent.change(screen.getByLabelText("New name"), { target: { value: "Oil" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(data.sent).toContainEqual(["PATCH", "/api/world/feeds/7", { name: "Oil" }]));
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(data.sent.some(([m]) => m === "DELETE")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Delete “Energy”" }));
    await waitFor(() => expect(data.sent).toContainEqual(["DELETE", "/api/world/feeds/7", undefined]));
  });
  it("preferences: each change is saved at once", async () => {
    show("/world/alerts?tab=prefs", <WorldAlertsPage />);
    fireEvent.click(await screen.findByRole("checkbox", { name: "Daily exposure digest" }));
    await waitFor(() => expect(data.sent).toContainEqual(["PUT", "/api/world/alerts/prefs", { digestDaily: true }]));
    fireEvent.click(screen.getByRole("button", { name: "3" }));
    await waitFor(() => expect(data.sent).toContainEqual(["PUT", "/api/world/alerts/prefs", { dailyCap: 3 }]));
    expect(screen.getByText(/22:00 to 07:00 IST/)).toBeTruthy();
  });
});

describe("/world/digest", () => {
  it("groups by holding and by driver with how it reaches India", async () => {
    show("/world/digest", <WorldDigestPage />);
    expect(await screen.findByRole("heading", { level: 2, name: "Daily exposure digest" })).toBeTruthy();
    const hold = screen.getByRole("heading", { level: 2, name: "By holding" }).closest("section")!;
    expect(within(hold).getByRole("link", { name: "Reliance Industries Ltd" }).getAttribute("href")).toBe("/stocks/RELIANCE");
    expect(within(hold).getByText(/Integrated Annual Report 2025-26/)).toBeTruthy();
    const drv = screen.getByRole("heading", { level: 2, name: "By driver" }).closest("section")!;
    expect(within(drv).getByText("How this reaches India: through the input cost channel.")).toBeTruthy();
    expect(screen.getByText((_t, el) => el?.className === "wfa-disc" && (el.textContent ?? "").endsWith(FIXED_DISCLAIMER))).toBeTruthy();
  });
  it("is closed while world_alerts is off", async () => {
    data.status = { desk: true, adminOnly: false, flags: { alerts: false } };
    show("/world/digest", <WorldDigestPage />);
    expect(await screen.findByRole("heading", { name: "The exposure digest is not open yet" })).toBeTruthy();
  });
});
