// @vitest-environment jsdom
// Task #278 (Concall Monitor): the heading and subtitle; All / Portfolio / Watchlist, the search icon and Latest / Upcoming; one card per call with its
// logo or initial, name, ticker, date and time; two independent buttons since task #339 (PPT shows the presentation, AI Summary writes the summary;
// Listen and Transcript were removed); a button with nothing to open says why, never a dead click; opening one card never changes
// another; the menu lists the page.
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
vi.mock("../components/PageHeader", () => ({ PageHeader: ({ title, description }: { title: string; description: string }) => <header><h1>{title}</h1><p>{description}</p></header> }));
vi.mock("../components/CoLogo", () => ({ CoLogo: ({ name }: { name: string }) => <span className="logo">{name[0]}</span> }));
vi.mock("../lib/auth", () => ({ useAuth: () => ({ user: st.user, plan: st.plan }) }));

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
const card = (name: string) => screen.getByRole("link", { name }).closest("article") as HTMLElement;

describe("Concall Monitor", () => {
  it("has the heading, the subtitle, one toolbar (Latest / Upcoming, a search box always there, Companies, Has, Quarter, Type)", async () => {
    open();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Concall monitor");
    expect(screen.getByText("Earnings call investor presentations, AI summaries and upcoming result meets.")).toBeTruthy();   // the one-line header (task #339: no recordings or transcripts)
    expect(screen.getByRole("searchbox", { name: "Search a company" }).getAttribute("placeholder")).toBe("Search a company or symbol");   // task #306
    for (const l of ["Companies", "Has", "Quarter", "Type"]) expect(screen.getByRole("button", { name: new RegExp("^" + l) }).getAttribute("aria-haspopup")).toBe("dialog");
    await screen.findByText("Acme Ltd");
    expect(within(screen.getByRole("tablist", { name: "Latest or upcoming calls" })).getAllByRole("tab").map((t) => t.textContent)).toEqual(["Latest2", "Upcoming1"]);
  });

  it("each row shows the logo or initial, the name, the ticker, the call's time (its day as the heading), and two buttons (task #339: PPT and AI Summary)", async () => {
    open();
    await screen.findByText("Acme Ltd");
    const a = card("Acme Ltd");
    expect(within(a).getByText("A")).toBeTruthy();                                   // the logo (initials tile)
    expect(a.textContent).toContain("ACME");
    expect(a.textContent).not.toContain("Nov 19, 2026");                             // task #306: no US date on every row; the day is the heading
    expect(a.closest("section")!.querySelector("h3")!.textContent).toMatch(/^Thu, 19 Nov1 call$/);
    expect(a.textContent).toContain("4:00 pm IST");   // task #542: the house time style
    expect(within(a).getAllByRole("button").map((b) => b.textContent)).toEqual(["PPT", "AI summary"]);   // task #339: Listen and Transcript removed
    expect(a.querySelector("audio")).toBeNull();
    // never a made-up time; task #542 item 32: a dash, the reason in its tooltip and for screen readers
    const nt = card("Beta Industries").querySelector(".p4-when .ccm-nt")!;
    expect(nt.querySelector('[aria-hidden="true"]')!.textContent).toBe("—");
    expect(nt.getAttribute("title")).toBe("Time not stated in the filings");
    expect(nt.querySelector(".sr")!.textContent).toBe("Time not stated in the filings");
  });

  it("task #339: no Listen or Transcript anywhere on the page (buttons, Has filter, count line); opening one card never opens another", async () => {
    open();
    await screen.findByText("Acme Ltd");
    for (const n of ["Acme Ltd", "Beta Industries"]) expect(within(card(n)).queryByRole("button", { name: /^(Listen|Transcript)/ })).toBeNull();
    expect(document.body.textContent).not.toMatch(/with a recording|Listen/);
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "PPT" }));
    expect(card("Beta Industries").querySelector(".ccm-panel")).toBeNull();
    expect(within(card("Beta Industries")).getByRole("button", { name: /^PPT/ }).getAttribute("aria-expanded")).toBe("false");
  });

  it("a button with nothing to open is greyed and says why when pressed (never a dead click)", async () => {
    open();
    await screen.findByText("Beta Industries");
    const b = card("Beta Industries");
    const ppt = within(b).getByRole("button", { name: /^PPT/ });
    expect(ppt.getAttribute("aria-disabled")).toBe("true");
    expect(ppt.className).toContain("off");                                          // task #306: a dashed icon, the reason in its tooltip
    expect(ppt.getAttribute("title")).toBe("No investor presentation filed with this call.");
    fireEvent.click(ppt);
    expect(b.textContent).toContain("No investor presentation filed with this call.");
  });

  it("PPT shows the presentation in place with the original PDF", async () => {
    open();
    await screen.findByText("Acme Ltd");
    const a = card("Acme Ltd");
    fireEvent.click(within(a).getByRole("button", { name: "PPT" }));
    const f = a.querySelector("iframe")!;
    expect(f.getAttribute("src")).toContain("/api/concalls/file?link=" + encodeURIComponent("https://nsearchives.nseindia.com/p.pdf"));
    expect(within(a).getByRole("link", { name: /Open the PDF/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.com/p.pdf");
  });

  it("AI Summary: a visitor is asked to sign in; a Silver member gets the summary written from the transcript", async () => {
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
    expect(card("Acme Ltd").textContent).toContain("Sign in");
    expect(st.summary).toEqual([]);
    cleanup();
    st.user = { id: "u" }; st.plan = "silver";
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
    expect(card("Acme Ltd").querySelector(".ccm-li b")!.textContent).toBe("12%");
    expect(st.summary).toEqual([JSON.stringify({ link: "https://nsearchives.nseindia.com/t.pdf" })]);
    expect(card("Acme Ltd").textContent).toContain("1 of 10 AI summaries used this month");
  });

  it("task #466: a 502 that Cloudflare wrote is never shown word for word; the member reads FinLit's sentence, can try again and can open the PDF", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    // The answer the owner saw (28 Nov 2026): Cloudflare's own JSON error in place of the server's reply, then its plain-text form.
    const cf = { type: "https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-5xx-errors/error-502/", title: "Error 502: Bad gateway", status: 502,
      detail: "The origin web server returned an invalid or incomplete response to Cloudflare. This typically indicates the origin is overloaded or misconfigured.", ray_id: "a61a752dff71cc1a" };
    st.fail = [new Response(JSON.stringify(cf), { status: 502, headers: { "Content-Type": "application/json" } }), new Response("error code: 502", { status: 502, headers: { "Content-Type": "text/plain" } })];
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("FinLit's server did not answer this just now"));
    expect(card("Acme Ltd").textContent).not.toMatch(/Cloudflare|origin web server/);
    expect(within(card("Acme Ltd")).getByRole("link", { name: /Open the transcript PDF/ }).getAttribute("href")).toBe("https://nsearchives.nseindia.com/t.pdf");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(st.summary).toHaveLength(2));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("FinLit's server did not answer this just now"));   // the plain-text form reads the same
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
    expect(st.summary).toHaveLength(3);
  });

  it("task #466: the server's own reason is shown as it is, and a final refusal (no summaries left) is not offered again", async () => {
    st.user = { id: "u" }; st.plan = "silver";
    st.fail = [new Response(JSON.stringify({ detail: { status: "quota_used", detail: "You have used all 10 AI summaries of this month." } }), { status: 429 })];
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("You have used all 10 AI summaries of this month."));
    expect(within(card("Acme Ltd")).queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("task #432 rework: references with a 'p.' for each page, the founder's '(p. 5, p. 10)' and '(p. 10, p. 47)', are chips too, never plain text", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    st.text = "## What the quarter looked like\n- PAT was a record ₹29,550 crore, up 33.8% YoY, on a recurring basis (p. 5, p. 10).\n" +
      "- Oil to Chemicals EBITDA rose 67.9% to ₹25,203 crore (p. 10, p. 47). Retail EBITDA fell 10.2% (p. 24).\n- Jio grew (p. 30 and p. 31)\n- Margins (pp. 40-42)";
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
    const a = card("Acme Ltd");
    expect([...a.querySelectorAll(".ccm-pg")].map((x) => x.textContent)).toEqual(["p. 5", "p. 10", "p. 10", "p. 47", "p. 24", "p. 30", "p. 31", "pp. 40–42"]);
    expect(a.querySelector(".ccm-sum")!.textContent).not.toMatch(/\(p\.|\(pp\./);   // no reference left as plain text in brackets
  });

  it("task #432: headings and subheadings the AI chose, page references as chips, and a Download AI Summary button right under the summary", async () => {
    st.user = { id: "u" }; st.plan = "gold";
    st.text = "## Revenue and margins\n- Revenue rose 12% to 115.79 crore against 103.4 crore a year earlier (p. 5)\n## Orders and capacity\n### Orders\n- Order book of 1,234 crore (pp. 6, 7)\n### Capacity\n- New plant adds 20% (p. 9)";
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
    await waitFor(() => expect(card("Acme Ltd").textContent).toContain("Revenue and margins"));
    const a = card("Acme Ltd");
    expect([...a.querySelectorAll(".ccm-sum h4")].map((h) => h.textContent)).toEqual(["Revenue and margins", "Orders and capacity"]);
    expect([...a.querySelectorAll(".ccm-sum h5")].map((h) => h.textContent)).toEqual(["Orders", "Capacity"]);
    expect([...a.querySelectorAll(".ccm-pg")].map((x) => x.textContent)).toEqual(["p. 5", "p. 6", "p. 7", "p. 9"]);   // rework: one chip per page
    const btn = within(a).getByRole("button", { name: /Download AI summary/ });
    const lastPoint = [...a.querySelectorAll(".ccm-li")].pop()!;
    expect(lastPoint.compareDocumentPosition(btn) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();       // below the summary
    expect(btn.compareDocumentPosition(a.querySelector(".ccm-disc")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    fireEvent.click(btn);
    await waitFor(() => expect(st.pdf).toHaveLength(1));
    expect(st.pdf[0]).toMatchObject({ company: "Acme Ltd", symbol: "ACME", quarter: "Q2 FY27", source: "transcript", text: st.text, disclaimer: "Not advice." });
  });

  it("Upcoming, Portfolio and search ask the server for exactly that", async () => {
    open();
    await screen.findByText("Acme Ltd");
    fireEvent.click(screen.getByRole("tab", { name: /Upcoming/ }));
    await screen.findByText("Upcoming Co");
    expect(st.asked.some((u) => u.includes("tab=upcoming"))).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: /^Companies/ }));             // task #306: the Companies dropdown keeps the server's scope=
    fireEvent.click(screen.getByRole("option", { name: /My portfolio/ }));
    await screen.findByText(/Sign in to see the calls of the companies in your equity portfolio/);
    expect(st.asked.some((u) => u.includes("scope=portfolio"))).toBe(true);
    fireEvent.change(screen.getByRole("searchbox", { name: "Search a company" }), { target: { value: "acme" } });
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
    await screen.findByText("Acme Ltd");
    expect(document.body.textContent).toContain("not a recommendation");
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|hold|target price|best|multibagger|top pick)\b/i);
  });

  describe("task #510: a summary the member has is kept, and can be hidden and shown", () => {
    const LINK = "https://nsearchives.nseindia.com/t.pdf";
    it("1. on a new login, a call whose summary the member has opens with it at once, from the saved copy, and nothing is written again", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));   // no click
      expect(card("Acme Ltd").textContent).toContain("Your saved AI summary");
      expect(st.summary).toEqual([JSON.stringify({ link: LINK })]);                                           // the stored copy, opened (free on the server)
      expect(card("Beta Industries").textContent).not.toContain("Your AI summary");                                  // only the member's own
    });
    it("1. a summary left hidden stays hidden on the next login, with a Show summary bar", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: false }];
      open();
      const show = await within(await waitFor(() => card("Acme Ltd"))).findByRole("button", { name: /Show summary/ });
      expect(show.getAttribute("aria-expanded")).toBe("false");
      expect(card("Acme Ltd").textContent).toContain("Your AI summary is saved");
      expect(st.summary).toEqual([]);                                                                           // hidden: not even opened
    });
    it("2. after it is written the summary has a drop-down to hide and show it, and the choice is kept with the account", async () => {
      st.user = { id: "u" }; st.plan = "silver";
      open();
      await screen.findByText("Acme Ltd");
      fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "AI summary" }));
      await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
      const hide = within(card("Acme Ltd")).getByRole("button", { name: /Hide summary/ });
      expect(hide.getAttribute("aria-expanded")).toBe("true");
      await waitFor(() => expect(st.asked.filter((u) => u.includes("summary/mine")).length).toBeGreaterThan(1));   // it is now listed as the member's
      fireEvent.click(hide);
      expect(card("Acme Ltd").textContent).not.toContain("What the quarter looked like");
      await waitFor(() => expect(st.shown).toEqual([JSON.stringify({ link: LINK, shown: false })]));
      fireEvent.click(await within(card("Acme Ltd")).findByRole("button", { name: /Show summary/ }));
      await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
      expect(st.shown.at(-1)).toBe(JSON.stringify({ link: LINK, shown: true }));
    });
    it("1. only when the member is not satisfied: Write it again, after a clear word on what it uses", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
      fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "Write it again" }));
      expect(card("Acme Ltd").textContent).toContain("A new summary uses one of your 10 this month (9 left) and replaces this one.");
      expect(st.summary).toHaveLength(1);                                                                       // nothing written yet
      st.text = "**A fuller summary**\n- Margins held (p. 3)";
      fireEvent.click(within(card("Acme Ltd")).getByRole("button", { name: "Write it again" }));
      await waitFor(() => expect(card("Acme Ltd").textContent).toContain("A fuller summary"));
      expect(st.summary.at(-1)).toBe(JSON.stringify({ link: LINK, again: true }));
    });
  });

  describe("task #552: the summary's controls are clear buttons", () => {
    const LINK = "https://nsearchives.nseindia.com/t.pdf";
    const css = readFileSync(resolve(process.cwd(), "src/styles/concall.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    it("1. Hide summary and Show summary have no line under them: outlined buttons with a chevron, not underlined links", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      const hide = await within(await waitFor(() => card("Acme Ltd"))).findByRole("button", { name: /Hide summary/ });
      expect(hide.className).toContain("ui-btn ui-btn--secondary");
      expect(hide.className).not.toContain("ccm-link");                                                   // .ccm-link is the underlined link style
      expect(hide.querySelector("svg.ccm-chev.up")).toBeTruthy();
      fireEvent.click(hide);
      const show = await within(card("Acme Ltd")).findByRole("button", { name: /Show summary/ });
      expect(show.className).toContain("ui-btn ui-btn--secondary");
      expect(show.className).not.toContain("ccm-link");
      expect(show.querySelector("svg.ccm-chev:not(.up)")).toBeTruthy();
      expect(css).toMatch(/\.ccm \.ccm-sumbar \.ccm-tgl \{[^}]*text-decoration: none/);
    });
    it("2. Not satisfied with it? is its own row at reading size, right under the download, with a real Write it again button", async () => {
      st.user = { id: "u" }; st.plan = "silver"; st.mine = [{ link: LINK, shown: true }];
      open();
      await waitFor(() => expect(card("Acme Ltd").textContent).toContain("What the quarter looked like"));
      const row = card("Acme Ltd").querySelector(".ccm-redo") as HTMLElement;
      expect(row.textContent).toContain("Not satisfied with it?");
      expect(row.previousElementSibling?.className).toBe("ccm-dl");                                        // placed with the other action, the download
      const again = within(row).getByRole("button", { name: "Write it again" });
      expect(again.className).toContain("ui-btn ui-btn--secondary ui-btn--sm");
      expect(css).toMatch(/\.ccm \.ccm-redo-q \{ font: 500 var\(--fs-14\)\/1\.45 var\(--sans\); color: var\(--text\); \}/);   // was 12px muted
      fireEvent.click(again);
      expect(within(row).getByRole("button", { name: "Write it again" }).className).toContain("ui-btn--primary");
      fireEvent.click(within(row).getByRole("button", { name: "Keep this one" }));
      expect(within(row).getByRole("button", { name: "Write it again" }).className).toContain("ui-btn--secondary");
      expect(st.summary).toHaveLength(1);                                                                   // Keep this one writes nothing
    });
  });
});
