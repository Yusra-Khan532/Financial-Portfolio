// @vitest-environment jsdom
// Task #542, item 22 (M22) and checklist line 184 (found in Step 1), 5 Dec 2026:
//   "Annual reports & presentations (/documents). Title matches the menu. Open on annual reports and presentations; routine filings behind the filter.
//    Load 24 cards at a time (221 today, 16,900 px)."   ·   "/documents scrolls 81 px sideways at 390 px (phone)."
// Line 183 (FII & DII scrolled 149 px sideways at 390 px) is checked here too: both were a box wider than its row on a phone.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../components/CoLogo", () => ({ CoLogo: () => null }));
vi.mock("../lib/auth", async (orig) => ({ ...(await orig<typeof import("../lib/auth")>()), useAuth: () => ({ user: null, plan: "free", limits: null, seesAll: false }) }));
import type { FeedItem } from "../lib/feed";
import { DocumentsPage } from "./Documents";
import { MENU } from "../lib/nav";

afterEach(cleanup);
const src = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
let id = 0;
const item = (title: string, category: string, kind: FeedItem["kind"] = "document"): FeedItem => ({ id: ++id, kind, title, symbol: "RELIANCE", company: "Reliance Industries",
  source: "NSE", link: "https://nsearchives.nseindia.com/d.pdf", date: `2026-11-${String(1 + (id % 28)).padStart(2, "0")}`, category, period: null, summary: null, auto: true, sentiment: null });
function draw() {
  const qc = new QueryClient();
  const docs = [...Array.from({ length: 30 }, (_, i) => item(`Annual Report 2025-26 #${i}`, "Annual Report")), ...Array.from({ length: 5 }, (_, i) => item(`Investor presentation Q2 #${i}`, "Investor Presentation")),
    ...Array.from({ length: 6 }, (_, i) => item(`Board meeting outcome #${i}`, "Outcome of Board Meeting")), ...Array.from({ length: 4 }, (_, i) => item(`Earnings call transcript #${i}`, "Transcript"))];
  qc.setQueryData(["feed", "document", "", "", 150, false, "", "", false, false, "", 0, false, ""], docs);
  qc.setQueryData(["feed", "result", "", "", 100, false, "", "", false, false, "", 0, false, ""], Array.from({ length: 8 }, (_, i) => item(`Financial results Q2 #${i}`, "Financial Results", "result")));
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/documents"]}><DocumentsPage /></MemoryRouter></QueryClientProvider>);
}
const types = () => [...document.querySelectorAll(".doc-c .doc-t")].map((e) => e.textContent);

describe("task #542 item 22: Annual reports & presentations", () => {
  it("the title is the menu's name", () => {
    draw();
    const menu = MENU.flatMap((g) => g.items).find((it) => it.to === "/documents")!;
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(menu.label);
    expect(menu.label).toBe("Annual reports & presentations");
  });
  it("opens on annual reports and presentations, 24 at a time; routine filings are behind the type filter", () => {
    draw();
    expect(screen.getByRole("button", { name: "Annual reports & presentations" }).getAttribute("aria-pressed")).toBe("true");
    expect(types()).toHaveLength(24);
    expect(types().every((t) => t === "Annual report" || t === "Investor presentation")).toBe(true);
    expect(document.querySelector(".doc-more")!.textContent).toContain("Showing 24 of 35 annual reports and presentations; 18 routine filings are under the type filter.");
    fireEvent.click(screen.getByRole("button", { name: "Show 11 more" }));
    expect(types()).toHaveLength(35);
    expect(new Set(types())).toEqual(new Set(["Annual report", "Investor presentation"]));
    expect(screen.queryByRole("button", { name: /^Show \d+ more$/ })).toBeNull();
    fireEvent.click(within(screen.getByRole("group", { name: "Type" })).getByRole("button", { name: "All filings" }));
    expect(types()).toHaveLength(24);                                                    // a new filter starts again at 24
    expect(document.querySelector(".doc-more")!.textContent).toContain("Showing 24 of 53.");
    fireEvent.click(within(screen.getByRole("group", { name: "Type" })).getByRole("button", { name: "Results filing" }));
    expect(new Set(types())).toEqual(new Set(["Results filing"]));
  });
});

describe("task #542 lines 183 and 184: no sideways scroll on a phone", () => {
  it("184: the switch's hidden box stays inside its label (it sat outside the header's sideways strip and widened /documents by 81 px)", () => {
    expect(src("styles/account.css")).toMatch(/\.sw \{ position: relative; display: inline-flex;/);
    for (const [f, rx] of [["styles/dashboard.css", /\.dsh-sw \{ position: relative;/], ["styles/sip.css", /\.sip-tog \{ position: relative;/], ["styles/dcf-redesign.css", /\.dcx-sw\{position:relative;/]] as const)
      expect(src(f), f).toMatch(rx);                                                     // the same cause in three other switches
  });
  it("183: a source note's long address wraps instead of widening /fii-dii (149 px)", () => {
    expect(src("styles/flows.css")).toMatch(/\.fl-src > ul > li \{ display: grid; gap: 2px; min-width: 0; overflow-wrap: anywhere;/);
  });
});
