// @vitest-environment jsdom
// Task #278 (Concall Monitor) and the tasks after it, held on the page as task #714 (13 Dec 2026, the "Deck wall" design pack) rebuilt it. What the pack
// changed on purpose, and these tests now check in its form: one slide-shaped card per call (initials, not the logo) that opens a call window, in
// place of a row with PPT / AI summary buttons and its own panel; the pills in place of the Companies / Has / Quarter / Type drop-downs; "Time not in
// filing" with the server's reason as its tooltip in place of the dash of task #542 item 32; the pack's intro in place of the page header box. What
// stays, checked as before: Listen and Transcript gone (task #339); a blank says why; the presentation shown in place; the AI summary for a paid plan
// only, with FinLit's sentence for a failure (task #466), the page references as chips and the PDF (task #432), the saved summaries, Hide / Show and
// Write it again (task #510), clear buttons for them (task #552); Upcoming, portfolio and search on the server; the menu entry; no advice.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Call, CallList } from "../lib/concalls";

const st = vi.hoisted(() => ({ asked: [] as string[], summary: [] as string[], user: null as unknown, plan: "basic", text: "", pdf: [] as Record<string, unknown>[], fail: [] as Response[], mine: [] as { link: string; shown: boolean }[], shown: [] as string[] }));
vi.mock("../lib/summaryPdf", () => ({ downloadSummaryPdf: async (x: Record<string, unknown>) => { st.pdf.push(x); } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user, plan: st.plan }), limitsFor: () => ({ watchlist_symbols: 30 }) }));

const mk = (o: Partial<Call>): Call => ({
  id: "ACME|2026-11-19", symbol: "ACME", name: "Acme Ltd", date: "2026-11-19", time: "16:00", timeLabel: "04:00 PM", dateNote: null, timeNote: null, kind: "Earnings call",
  quarter: "Q2 FY27", upcoming: false, schedule: null,
  listen: { audio: "https://acme.in/q2.mp3", letter: { link: "https://nsearchives.nseindia.com/a.pdf", title: "Link of Recording", filed: "2026-11-19", pages: 1 } },
  transcript: { doc: { link: "https://nsearchives.nseindia.com/t.pdf", title: "Transcript", filed: "2026-11-21", pages: 2 } },
  ppt: { doc: { link: "https://nsearchives.nseindia.com/p.pdf", title: "Investor Presentation", filed: "2026-11-18", pages: 20 } },
  summary: { source: "transcript", link: "https://nsearchives.nseindia.com/t.pdf" }, ...o });
const BETA = mk({ id: "BETA|2026-11-18", symbol: "BETA", name: "Beta Industries", time: null, timeLabel: null, timeNote: "Time not stated in the filings", date: "2026-11-18",
  listen: { why: "No recording link filed with the exchange for this call." }, transcript: { why: "Not filed yet. Companies file the transcript within 5 working days of the call (SEBI LODR)." },
  ppt: { why: "No investor presentation filed with this call." }, summary: { why: "An AI summary is written from the call's transcript or presentation; neither is filed yet." } });
const list = (items: Call[], o: Partial<CallList> = {}): CallList => ({ items, total: items.length, counts: { latest: 2, upcoming: 1 }, scope: "all", tab: "latest", readAt: "2026-11-20T10:00:00+00:00",
  source: "The company's own filings with NSE", disclaimer: "Describes what the company said on its call, from its own filings; not a recommendation. Information only, not investment advice.",
  scopeNote: null, signIn: false, ...o });

beforeEach(() => {
  st.asked = []; st.summary = []; st.mine = []; st.shown = []; st.user = null; st.plan = "basic"; st.text = ""; st.pdf = []; st.fail = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const u = String(url);
    st.asked.push(u);
    if (u.includes("/api/concalls/transcript")) return new Response(JSON.stringify({ symbol: "ACME", link: "x", filed: "2026-11-21", pages: ["Moderator: welcome to the call.", "CFO: revenue grew 12%."] }));
    if (u.includes("/api/concalls/summary/mine")) return new Response(JSON.stringify({ items: st.mine }));   // task #510
    if (u.includes("/api/concalls/summary/shown")) { st.shown.push(String(init?.body)); return new Response(JSON.stringify({ ok: true })); }
    if (u.includes("/api/concalls/summary")) { st.summary.push(String(init?.body)); if (st.fail.length) return st.fail.shift()!;
      { const l = JSON.parse(String(init?.body || "{}")).link; if (l && !st.mine.some((m) => m.link === l)) st.mine.push({ link: l, shown: true }); }   /* as the server records it (task #510) */ return new Response(JSON.stringify({ text: st.text || "**What the quarter looked like**\n- Revenue grew **12%** (p. 2)", source: "transcript", link: "x", written: null, cached: false, limit: 10, used: 1, left: 9, resets: "2026-12-01", disclaimer: "Not advice." })); }
    if (u.includes("scope=portfolio")) return new Response(JSON.stringify(list([], { scope: "portfolio", signIn: true, scopeNote: "Sign in to see the calls of the companies in your equity portfolio." })));
    if (u.includes("tab=upcoming")) return new Response(JSON.stringify(list([mk({ id: "UPC|2026-11-24", symbol: "UPC", name: "Upcoming Co", date: "2026-11-24", upcoming: true, listen: { why: "The call is on 24 Nov 2026." } })], { tab: "upcoming" })));
    return new Response(JSON.stringify(list([mk({}), BETA])));
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

import { ConcallMonitorPage } from "./ConcallMonitor";
const open = (path = "/concalls") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter initialEntries={[path]}><ConcallMonitorPage /></MemoryRouter></QueryClientProvider>);
/** a call's card on the wall (the company's name without "Ltd", as the pack shows it) */
const card = (name: string) => [...document.querySelectorAll<HTMLElement>(".cdw-grid .cdw-deck")].find((c) => c.querySelector(".cdw-name")?.textContent === name)!;
/** opens a call's window and returns it */
const windowOf = async (name: string) => { await waitFor(() => expect(card(name)).toBeTruthy()); fireEvent.click(card(name)); return await screen.findByRole("dialog"); };
const readSummary = async (name = "Acme") => { const w = await windowOf(name); fireEvent.click(within(w).getByRole("button", { name: "Read the AI summary" })); return w; };
afterEach(() => { document.body.style.overflow = ""; });

describe("Concall Monitor", () => {
  it("has the heading, the pack's lead line, the call search always there, Latest / Upcoming with counts and the pills (task #714 in place of the drop-downs)", async () => {
    open();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Concall monitor");
    expect(screen.getByText(/^What companies told analysts this season\./)).toBeTruthy();
    expect(screen.getByRole("searchbox", { name: "Search calls by company" }).getAttribute("placeholder")).toBe("Search calls by company or NSE symbol");
    await waitFor(() => expect(card("Acme")).toBeTruthy());
    expect(within(screen.getByRole("tablist", { name: "Which calls" })).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Latest2", "Upcoming1"]);
    const bar = screen.getByRole("group", { name: "Filter calls" });
    for (const l of ["Has deck", "AI summary", "Time stated", "Any quarter", "All companies", "My portfolio", "My watchlist"]) expect(within(bar).getByRole("button", { name: new RegExp("^" + l) })).toBeTruthy();
  });

  it("each card shows the initials, the name, the ticker, the call's time (its day as the heading); never a made-up time, the server's reason instead", async () => {
    open();
    await waitFor(() => expect(card("Acme")).toBeTruthy());
    const a = card("Acme");
    expect(a.querySelector(".cdw-slide__ini")!.textContent).toBe("AC");
    expect(a.textContent).toContain("ACME");
    expect(a.textContent).not.toContain("Nov 19, 2026");                             // task #306: no US date on every card; the day is the heading
    expect(a.closest("section")!.querySelector("h3")!.textContent).toBe("Thu, 19 Nov");
    expect(a.closest("section")!.querySelector(".cdw-day .cdw-hint")!.textContent).toBe("1 call");
    expect(a.querySelector(".cdw-meta")!.textContent).toBe("ACME · 4:00 pm IST");   // task #542: the house time style
    expect(a.querySelector("audio")).toBeNull();
    // task #714 (the pack, in place of task #542 item 32's dash): "Time not in filing" on the card, the server's reason as its tooltip
    const meta = card("Beta Industries").querySelector(".cdw-meta")!;
    expect(meta.textContent).toBe("BETA · Time not in filing");
    expect(meta.getAttribute("title")).toBe("Time not stated in the filings");
  });

  it("task #339: no Listen or Transcript anywhere on the page or in the call window", async () => {
    open();
    const w = await windowOf("Acme");
    expect(within(w).queryByRole("button", { name: /^(Listen|Transcript)/ })).toBeNull();
    expect(document.body.textContent).not.toMatch(/with a recording|Listen\b/);
  });

  it("a blank says why (the server's reason): the card's chips and the call window", async () => {
    open();
    await waitFor(() => expect(card("Beta Industries")).toBeTruthy());
    const b = card("Beta Industries");
    expect([...b.querySelectorAll(".cdw-badge")].map((x) => x.textContent)).toEqual(["No deck", "No summary"]);
    expect([...b.querySelectorAll(".cdw-tip__box")].map((x) => x.textContent)).toEqual(["No investor presentation filed with this call.", "An AI summary is written from the call's transcript or presentation; neither is filed yet."]);
    const w = await windowOf("Beta Industries");
    expect(w.querySelector(".cdw-nodeck")!.textContent).toContain("No investor presentation filed with this call.");
    expect(within(w).getByRole("region", { name: "AI summary" }).textContent).toContain("An AI summary is written from the call's transcript or presentation; neither is filed yet.");
  });

  it("the presentation is shown in place with the original PDF", async () => {
    open();
    const w = await windowOf("Acme");
    fireEvent.click(within(w).getByRole("button", { name: "Open investor presentation" }));
    expect(w.querySelector("iframe")!.getAttribute("src")).toContain("/api/concalls/file?link=" + encodeURIComponent("https://nsearchives.nseindia.com/p.pdf"));
    expect(within(w).getByRole("link", { name: /Open the PDF/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.com/p.pdf");
  });

  it("AI summary: a visitor is asked to sign in; a Silver member gets the summary written from the transcript", async () => {
    open();
    const w = await windowOf("Acme");
    expect(within(w).getByRole("link", { name: "Sign in to read" })).toBeTruthy();
    expect(st.summary).toEqual([]);
    cleanup();
    st.user = { id: "u" }; st.plan = "silver";
    open();
    const w2 = await readSummary();
    await waitFor(() => expect(w2.textContent).toContain("What the quarter looked like"));
    expect(w2.querySelector(".cdw-li b")!.textContent).toBe("12%");
    expect(st.summary).toEqual([JSON.stringify({ link: "https://nsearchives.nseindia.com/t.pdf" })]);
    expect(w2.textContent).toContain("1 of 10 AI summaries used this month");
  });

  it("OWN-AI (F3): a summary FinLit's own rules wrote (no outside model) says so, counts nothing and offers no 'Write it again'", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    st.fail.push(new Response(JSON.stringify({ text: "## Overview\n- Revenue grew 12% (p. 2)\n## Risks and challenges management named\n- Rural demand may slow. (p. 2)",
      source: "transcript", link: "x", written: null, cached: false, local: true, note: "Written by FinLit's own rules from the company's own sentences; no AI model wrote this summary.",
      limit: 10, used: 0, left: 10, resets: "2026-12-01", disclaimer: "Not advice." })));
    open();
    const w = await readSummary();
    await waitFor(() => expect(w.textContent).toContain("Rural demand may slow."));
    expect(w.textContent).toContain("no AI model wrote this summary");
    expect(w.textContent).not.toContain("AI summaries used this month");
    expect(within(w).queryByRole("button", { name: /Write it again/ })).toBeNull();
  });

  it("OWN-AI (F3): a file too thin for FinLit's own rules shows the plain reason, with no 'Try again'", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    st.fail.push(new Response(JSON.stringify({ detail: { status: "too_thin", detail: "This file has too few statements FinLit can check on their page to make a summary from, so none was made and none of your summaries was used. You can still read the file itself." } }), { status: 422 }));
    open();
    const w = await readSummary();
    await waitFor(() => expect(w.textContent).toContain("too few statements FinLit can check"));
    expect(within(w).queryByRole("button", { name: /Try again/ })).toBeNull();
  });

  it("task #466: a 502 that Cloudflare wrote is never shown word for word; the member reads FinLit's sentence, can try again and can open the PDF", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    const cf = { type: "https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-5xx-errors/error-502/", title: "Error 502: Bad gateway", status: 502,
      detail: "The origin web server returned an invalid or incomplete response to Cloudflare. This typically indicates the origin is overloaded or misconfigured.", ray_id: "a61a752dff71cc1a" };
    st.fail = [new Response(JSON.stringify(cf), { status: 502, headers: { "Content-Type": "application/json" } }), new Response("error code: 502", { status: 502, headers: { "Content-Type": "text/plain" } })];
    open();
    const w = await readSummary();
    await waitFor(() => expect(w.textContent).toContain("FinLit's server did not answer this just now"));
    expect(w.textContent).not.toMatch(/Cloudflare|origin web server/);
    expect(within(w).getByRole("link", { name: /Open the transcript PDF/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.com/t.pdf");
    fireEvent.click(within(w).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(st.summary).toHaveLength(2));
    await waitFor(() => expect(w.textContent).toContain("FinLit's server did not answer this just now"));
    fireEvent.click(within(w).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
    expect(st.summary).toHaveLength(3);
  });

  it("task #466: the server's own reason is shown as it is, and a final refusal (no summaries left) is not offered again", async () => {
    st.user = { id: "u" }; st.plan = "silver";
    st.fail = [new Response(JSON.stringify({ detail: { status: "quota_used", detail: "You have used all 10 AI summaries of this month." } }), { status: 429 })];
    open();
    const w = await readSummary();
    await waitFor(() => expect(w.textContent).toContain("You have used all 10 AI summaries of this month."));
    expect(within(w).queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("task #432 rework: references with a 'p.' for each page, the founder's '(p. 5, p. 10)' and '(p. 10, p. 47)', are chips too, never plain text", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    st.text = "## What the quarter looked like\n- PAT was a record ₹29,550 crore, up 33.8% YoY, on a recurring basis (p. 5, p. 10).\n" +
      "- Oil to Chemicals EBITDA rose 67.9% to ₹25,203 crore (p. 10, p. 47). Retail EBITDA fell 10.2% (p. 24).\n- Jio grew (p. 30 and p. 31)\n- Margins (pp. 40-42)";
    open();
    const w = await readSummary();
    await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
    expect([...w.querySelectorAll(".cdw-pg")].map((x) => x.textContent)).toEqual(["p. 5", "p. 10", "p. 10", "p. 47", "p. 24", "p. 30", "p. 31", "pp. 40–42"]);
    expect(w.querySelector(".cdw-sum")!.textContent).not.toMatch(/\(p\.|\(pp\./);   // no reference left as plain text in brackets
  });

  it("task #432: headings and subheadings the AI chose, page references as chips, and a Download AI Summary button right under the summary", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    st.text = "## Revenue and margins\n- Revenue rose 12% to 115.79 crore against 103.4 crore a year earlier (p. 5)\n## Orders and capacity\n### Orders\n- Order book of 1,234 crore (pp. 6, 7)\n### Capacity\n- New plant adds 20% (p. 9)";
    open();
    const a = await readSummary();
    await waitFor(() => expect(a.textContent).toContain("Revenue and margins"));
    expect([...a.querySelectorAll(".cdw-sum h4")].map((h) => h.textContent)).toEqual(["Revenue and margins", "Orders and capacity"]);
    expect([...a.querySelectorAll(".cdw-sum h5")].map((h) => h.textContent)).toEqual(["Orders", "Capacity"]);
    expect([...a.querySelectorAll(".cdw-pg")].map((x) => x.textContent)).toEqual(["p. 5", "p. 6", "p. 7", "p. 9"]);
    const btn = within(a).getByRole("button", { name: /Download AI summary/ });
    const lastPoint = [...a.querySelectorAll(".cdw-li")].pop()!;
    expect(lastPoint.compareDocumentPosition(btn) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();       // below the summary
    expect(btn.compareDocumentPosition(a.querySelector(".cdw-disc")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    fireEvent.click(btn);
    await waitFor(() => expect(st.pdf).toHaveLength(1));
    expect(st.pdf[0]).toMatchObject({ company: "Acme Ltd", symbol: "ACME", quarter: "Q2 FY27", source: "transcript", text: st.text, disclaimer: "Not advice." });
  });

  it("Upcoming, Portfolio and search ask the server for exactly that", async () => {
    open();
    await waitFor(() => expect(card("Acme")).toBeTruthy());
    fireEvent.click(screen.getByRole("tab", { name: /Upcoming/ }));
    await waitFor(() => expect(card("Upcoming Co")).toBeTruthy());
    expect(st.asked.some((u) => u.includes("tab=upcoming"))).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: /^My portfolio/ }));          // task #714: a pill keeps the server's scope=
    await screen.findByText(/Sign in to see the calls of the companies in your equity portfolio/);
    expect(st.asked.some((u) => u.includes("scope=portfolio"))).toBe(true);
    fireEvent.change(screen.getByRole("searchbox", { name: "Search calls by company" }), { target: { value: "acme" } });
    await waitFor(() => expect(st.asked.some((u) => u.includes("q=acme"))).toBe(true));
  });

  it("the menu lists the page under News & events, after Results (task #330: one page), marked new", async () => {
    const { HEADER_MENUS, isNew } = await import("../lib/nav");
    const items = HEADER_MENUS.find((m) => m.id === "news")!.cols.flat().flatMap((g) => g.items);
    const at = items.findIndex((x) => x.to === "/concalls");
    expect(items[at - 1].to).toBe("/results");
    expect(items[at].label).toBe("Concall monitor");
    expect(isNew(items[at], Date.parse("2026-11-21T10:00:00+05:30"))).toBe(true);
    expect(readFileSync(resolve(process.cwd(), "src/App.tsx"), "utf8")).toMatch(/path="concalls" element=\{<ConcallMonitorPage \/>\}/);
  });

  it("never advises and keeps the disclaimer", async () => {
    open();
    await waitFor(() => expect(card("Acme")).toBeTruthy());
    expect(document.body.textContent).toContain("not a recommendation");
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|hold|target price|best|multibagger|top pick)\b/i);
  });

  describe("task #510: a summary the member has is kept, and can be hidden and shown", () => {
    const LINK = "https://nsearchives.nseindia.com/t.pdf";
    it("1. a call whose summary the member has opens with it at once, from the saved copy, and nothing is written again", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      const w = await windowOf("Acme");                                                                       // no Read button pressed
      await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
      expect(w.textContent).toContain("Your saved AI summary");
      expect(st.summary).toEqual([JSON.stringify({ link: LINK })]);                                           // the stored copy, opened (free on the server)
      fireEvent.keyDown(w, { key: "ArrowRight" });
      await waitFor(() => expect(within(screen.getByRole("dialog")).getByRole("heading", { name: "Beta Industries" })).toBeTruthy());
      expect(screen.getByRole("dialog").textContent).not.toContain("Your AI summary");                       // only the member's own
    });
    it("1. a summary left hidden stays hidden, with a Show summary bar", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: false }];
      open();
      const w = await windowOf("Acme");
      const show = await within(w).findByRole("button", { name: /Show summary/ });
      expect(show.getAttribute("aria-expanded")).toBe("false");
      expect(w.textContent).toContain("Your AI summary is saved");
      expect(st.summary).toEqual([]);                                                                           // hidden: not even opened
    });
    it("2. after it is written the summary can be hidden and shown, and the choice is kept with the account", async () => {
      st.user = { id: "u" }; st.plan = "silver";
      open();
      const w = await readSummary();
      await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
      const hide = within(w).getByRole("button", { name: /Hide summary/ });
      expect(hide.getAttribute("aria-expanded")).toBe("true");
      await waitFor(() => expect(st.asked.filter((u) => u.includes("summary/mine")).length).toBeGreaterThan(1));   // it is now listed as the member's
      fireEvent.click(hide);
      expect(w.textContent).not.toContain("What the quarter looked like");
      await waitFor(() => expect(st.shown).toEqual([JSON.stringify({ link: LINK, shown: false })]));
      fireEvent.click(await within(w).findByRole("button", { name: /Show summary/ }));
      await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
      expect(st.shown.at(-1)).toBe(JSON.stringify({ link: LINK, shown: true }));
    });
    it("1. only when the member is not satisfied: Write it again, after a clear word on what it uses", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      const w = await windowOf("Acme");
      await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
      fireEvent.click(within(w).getByRole("button", { name: "Write it again" }));
      expect(w.textContent).toContain("A new summary uses one of your 10 this month (9 left) and replaces this one.");
      expect(st.summary).toHaveLength(1);                                                                       // nothing written yet
      st.text = "**A fuller summary**\n- Margins held (p. 3)";
      fireEvent.click(within(w).getByRole("button", { name: "Write it again" }));
      await waitFor(() => expect(w.textContent).toContain("A fuller summary"));
      expect(st.summary.at(-1)).toBe(JSON.stringify({ link: LINK, again: true }));
    });
  });

  describe("task #552: the summary's controls are clear buttons (in the pack's button style since task #714)", () => {
    const LINK = "https://nsearchives.nseindia.com/t.pdf";
    const css = readFileSync(resolve(process.cwd(), "src/concallMonitor/deckwall.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    it("1. Hide summary and Show summary have no line under them: outlined buttons with a chevron, not underlined links", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      const w = await windowOf("Acme");
      const hide = await within(w).findByRole("button", { name: /Hide summary/ });
      expect(hide.className).toContain("cdw-btn cdw-btn--sm");
      expect(hide.className).not.toContain("cdw-link");                                                   // .cdw-link is the text-link style
      expect(hide.querySelector("svg.cdw-chev.up")).toBeTruthy();
      fireEvent.click(hide);
      const show = await within(w).findByRole("button", { name: /Show summary/ });
      expect(show.className).toContain("cdw-btn cdw-btn--sm");
      expect(show.className).not.toContain("cdw-link");
      expect(show.querySelector("svg.cdw-chev:not(.up)")).toBeTruthy();
      expect(css).toMatch(/\.cdw \.cdw-tgl \{[^}]*text-decoration: none/);
    });
    it("2. Not satisfied with it? is its own row at reading size, right under the download, with a real Write it again button", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      const w = await windowOf("Acme");
      await waitFor(() => expect(w.textContent).toContain("What the quarter looked like"));
      const row = w.querySelector(".cdw-redo") as HTMLElement;
      expect(row.textContent).toContain("Not satisfied with it?");
      expect(row.previousElementSibling?.className).toBe("cdw-dl");                                        // placed with the other action, the download
      const again = within(row).getByRole("button", { name: "Write it again" });
      expect(again.className).toContain("cdw-btn cdw-btn--sm");
      expect(css).toMatch(/\.cdw \.cdw-redo__q \{ font-size: var\(--fs-14\); font-weight: 500; line-height: 1\.45; color: var\(--cdw-tx\); \}/);   // was 12px muted
      fireEvent.click(again);
      expect(within(row).getByRole("button", { name: "Write it again" }).className).toContain("cdw-btn--primary");
      fireEvent.click(within(row).getByRole("button", { name: "Keep this one" }));
      expect(within(row).getByRole("button", { name: "Write it again" }).className).not.toContain("cdw-btn--primary");
      expect(st.summary).toHaveLength(1);                                                                   // Keep this one writes nothing
    });
  });
});
