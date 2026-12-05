// @vitest-environment jsdom
// Task #535: the FinLit News Journal pages. The list beside the live exchange feed, an empty state that says why it is empty, one post with its
// writer, dates, sources and a body that cannot carry script, a clear page for a post that is not published, and the strip on News & filings.
// The posts here are made up for the test (example.com sources).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { JournalStrip, NewsJournalPage, NewsJournalPostPage } from "./NewsJournal";
import { hostOf, httpsUrl, journalDay, updatedLine } from "../lib/newsJournal";
import { resolveLink } from "../lib/pageHeader";
import { isHere, MENU } from "../lib/nav";

const CARD = { id: 1, slug: "central-banks-hold-rates", title: "Central banks hold rates steady", summary: "Three central banks kept rates unchanged this week.",
  region: "Global", tags: ["Rates"], author: "FinLit News Desk", publishedAt: "2026-12-04T05:00:00+00:00", updatedAt: "2026-12-05T05:00:00+00:00", sourceCount: 1, readMinutes: 2 };
const DISC = "Written by the FinLit team from the sources listed with each post. It describes events and markets; it is not a recommendation. Information only, not investment advice.";
const FEED = [{ id: 9, kind: "news", title: "Outcome of board meeting", symbol: "DEMO", company: "Demo Ltd", source: "Exchange filing", link: "https://example.com/f.pdf", date: "2026-12-04", category: "Board Meeting", period: null, summary: null, auto: true }];
const data = vi.hoisted(() => ({ posts: [] as unknown[], post: null as unknown, status: 200 }));
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (path: string) => {
    if (path.startsWith("/api/feed")) return { items: FEED };
    if (/^\/api\/news-journal\/[^?]/.test(path)) {
      if (data.status !== 200) throw new real.ApiError(data.status, { status: "not_found", detail: "This journal post is not published." } as never);
      return data.post;
    }
    const items = data.posts as typeof CARD[];
    return { items, count: items.length, total: items.length, offset: 0, regions: items.length ? [["India", 1], ["Global", 1]] : [], disclaimer: DISC,
      ...(items.length ? {} : { note: "No journal posts yet. The FinLit team writes world and market news here, each post with its sources and dates; until the first one is published, the live exchange filings are beside this list." }) };
  } };
});
afterEach(() => { cleanup(); data.posts = []; data.post = null; data.status = 200; });

const show = (path: string, el: React.ReactNode, route = path) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[path]}><Routes><Route path={route} element={el} /></Routes></MemoryRouter>
  </QueryClientProvider>);

describe("News Journal list (task #535)", () => {
  it("with no posts, says why and shows the live exchange feed beside it", async () => {
    show("/news/journal", <NewsJournalPage />);
    expect(await screen.findByRole("heading", { name: "No journal posts yet" })).toBeTruthy();
    expect(screen.getByText(/Every post names its writer, the day it was published and the sources it draws on/)).toBeTruthy();
    expect(screen.getByText(/Until the first post is published, the live exchange filings are/)).toBeTruthy();
    expect(await screen.findByText("Live from the exchanges")).toBeTruthy();
    expect(await screen.findByText("Outcome of board meeting")).toBeTruthy();
    expect(screen.getByText(/not investment advice/)).toBeTruthy();
    expect(document.querySelector('a[href="/news"]')).not.toBeNull();
  });
  it("lists published posts newest first, each with its region, writer, date, tags and source count, and region chips", async () => {
    data.posts = [{ ...CARD, id: 2, slug: "rupee-steadies", title: "Rupee steadies", region: "India" }, CARD];
    show("/news/journal", <NewsJournalPage />);
    expect(await screen.findByRole("link", { name: /Rupee steadies/ })).toBeTruthy();
    expect(document.querySelector('a[href="/news/journal/central-banks-hold-rates"]')).not.toBeNull();
    expect(screen.getAllByText("FinLit News Desk").length).toBe(2);
    expect(screen.getAllByText("1 source").length).toBe(2);
    expect(screen.getByRole("button", { name: /India/ })).toBeTruthy();
    expect(screen.getByText(/2/, { selector: ".nj-count b" })).toBeTruthy();
  });
});

describe("one News Journal post (task #535)", () => {
  it("shows the body without any script, the writer, the dates and the sources with their dates", async () => {
    data.post = { ...CARD, bodyHtml: '<h2>What happened</h2><p>Rates held. <img src=x onerror="alert(1)"><script>alert(1)</script><a href="javascript:alert(1)">x</a></p>',
      sources: [{ title: "Example statement", url: "https://example.com/s", publisher: "Example Bank", date: "2026-12-03" }], disclaimer: DISC };
    show("/news/journal/central-banks-hold-rates", <NewsJournalPostPage />, "/news/journal/:slug");
    expect(await screen.findByRole("heading", { level: 1, name: "Central banks hold rates steady" })).toBeTruthy();
    const body = document.querySelector(".nj-body")!;
    expect(body.innerHTML).toContain("<h2>What happened</h2>");
    expect(body.querySelector("script, img")).toBeNull();
    expect(body.querySelector("a")?.getAttribute("href")).toBeNull();                 // a javascript: link loses its address
    expect(screen.getByText("FinLit News Desk")).toBeTruthy();
    expect(screen.getByText("Updated 5 Dec 2026")).toBeTruthy();
    const src = screen.getByRole("link", { name: "Example statement" });
    expect(src.getAttribute("href")).toBe("https://example.com/s");
    expect(src.getAttribute("rel")).toContain("noopener");
    expect(screen.getByText("Example Bank · 2026-12-03 · example.com")).toBeTruthy();
    expect(screen.getByText(DISC)).toBeTruthy();
  });
  it("says plainly when a post is not published", async () => {
    data.status = 404;
    show("/news/journal/gone", <NewsJournalPostPage />, "/news/journal/:slug");
    expect(await screen.findByRole("heading", { name: "This post is not published" })).toBeTruthy();
    expect(document.querySelector('a[href="/news/journal"]')).not.toBeNull();
  });
});

describe("the strip on News & filings (task #535)", () => {
  it("is not drawn at all until the journal has a post (task #542, M5)", async () => {
    const { container } = show("/news", <JournalStrip />);
    await new Promise((done) => setTimeout(done, 80));          // the (empty) answer has arrived
    expect(container.innerHTML).toBe("");
    expect(document.querySelector(".nj-strip-empty")).toBeNull();
    expect(screen.queryByText(/No posts yet/)).toBeNull();
  });
  it("shows the newest posts once there are some", async () => {
    data.posts = [CARD];
    show("/news", <JournalStrip />);
    expect(await screen.findByRole("heading", { name: "From the FinLit News Journal" })).toBeTruthy();
    expect(screen.getByRole("link", { name: /Central banks hold rates steady/ }).getAttribute("href")).toBe("/news/journal/central-banks-hold-rates");
  });
});

describe("helpers and the site map (task #535)", () => {
  it("dates, https-only links and the source host", () => {
    expect(journalDay("2026-12-04T20:00:00+00:00")).toBe("5 Dec 2026");              // India time
    expect(journalDay(null)).toBe("");
    expect(updatedLine({ publishedAt: "2026-12-04T05:00:00Z", updatedAt: "2026-12-04T09:00:00Z" })).toBe("");
    expect(httpsUrl("http://example.com")).toBeNull();
    expect(httpsUrl("javascript:alert(1)")).toBeNull();
    expect(httpsUrl("https://example.com/a")).toBe("https://example.com/a");
    expect(hostOf("https://www.rbi.org.in/x")).toBe("rbi.org.in");
  });
  it("is in the Results, IPOs & news menu, and News & filings is not marked on its page", () => {
    const g = MENU.find((m) => m.id === "news")!;
    const j = g.items.find((i) => i.to === "/news/journal")!, n = g.items.find((i) => i.to === "/news")!;
    expect(j.label).toBe("News Journal");
    expect(isHere("/news/journal/some-post", j)).toBe(true);
    expect(isHere("/news/journal", n)).toBe(false);
    expect(resolveLink("/news/journal")).toEqual({ to: "/news/journal", label: "News Journal", primary: false });
  });
});
