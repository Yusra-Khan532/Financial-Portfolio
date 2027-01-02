// @vitest-environment jsdom
// Task #748 P7: the pack's FAQ (01 "FAQ and footer", 02 "FAQ (9)"): nine questions word for word, two columns (one on a phone), 44 px rows, + to open.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { GmData } from "../GlobalMarkets";

let gm: Partial<GmData> = { rows: [] };
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()),
  apiGet: async (url: string) => { if (url !== "/api/global-markets") throw new Error("unexpected " + url); return gm; } }));
const { FdFaq, faqItems } = await import("./Faq");
const show = (navOn: string | null = "2026-12-14") => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><div className="fd"><FdFaq navOn={navOn} /></div></QueryClientProvider>);
afterEach(cleanup);

describe("task #748 P7 · FAQ", () => {
  it("nine questions and answers as 02, the live facts from the data", () => {
    const it9 = faqItems("2026-12-14", { label: "Brent crude", on: "2026-12-08" });
    expect(it9).toHaveLength(9);
    expect(it9[0]).toEqual({ q: "Why is “Your money today” different from my broker app?", a: "FinLit uses live exchange prices for shares and ETFs and the latest NAV (14 Dec) for mutual funds. Brokers may show yesterday’s close until they refresh." });
    expect(it9[2].a).toBe("Use the “All portfolios” picker just above the table in Your money. The summary, table and movers switch to that portfolio.");
    expect(it9[7]).toEqual({ q: "Why is Brent crude greyed out?", a: "Its feed last updated on 8 Dec. FinLit greys out any figure older than its normal update time instead of showing it as today’s." });
    expect(it9[8].a).toBe("No. FinLit is not a SEBI-registered research analyst. Everything on this page is information, not investment advice.");
    // nothing greyed out today (Brent reads from the futures, D-03): the question is a general one, never a false one
    expect(faqItems(null, null)[7].q).toBe("Why would a figure be greyed out?");
    // the owner's decision of 18 Dec 2026: the five Prism words of the site (Poor below 35), edges to one decimal
    expect(faqItems(null, null)[1].a).toBe("The Prism Fundamental score, out of 100, reads a company’s reported fundamentals: Strong (80+), Healthy (65–79.9), Average (50–64.9), Weak (35–49.9) or Poor (below 35). It describes; it does not recommend.");
    expect(faqItems(null, null)[0].a).toContain("the latest NAV for mutual funds");
  });
  it("+ opens an answer (several can be open) and − closes it; Brent's question only while its feed is stale", async () => {
    gm = { rows: [{ key: "brent", label: "Brent crude", group: "Commodities", unit: "US$/bbl", last: 101.36, asOf: "2026-12-08", as_of: "2026-12-08", d1: null, w1: null, m1: null, line: [], why: null, place: null, source: "U.S. EIA" }] };
    show();
    const b = await screen.findByRole("button", { name: /Why is Brent crude greyed out\?/ });
    const q1 = screen.getByRole("button", { name: /broker app/ });
    expect(screen.getAllByRole("button")).toHaveLength(9);
    expect(q1.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(q1); fireEvent.click(b);
    expect(q1.getAttribute("aria-expanded")).toBe("true");
    expect(document.getElementById(q1.getAttribute("aria-controls")!)!.hidden).toBe(false);
    expect(screen.getByText(/Its feed last updated on 8 Dec/)).toBeTruthy();
    fireEvent.click(q1);
    expect(q1.getAttribute("aria-expanded")).toBe("false");
  });
  it("styles: two columns, one on a phone, 44 px rows, all under .fd and from tokens; the page places it before the Disclaimer box", () => {
    const css = readFileSync(join(__dirname, "fd.css"), "utf8"), from = css.indexOf("(pack 12): FAQ"), next = css.indexOf("/* ---------- Task #616 (pack", from), part = css.slice(from, next > 0 ? next : undefined);
    expect(part).toMatch(/\.fd \.fd-faq-g \{[^}]*grid-template-columns: 1fr 1fr/);
    expect(part).toMatch(/max-width: 760px\)[^}]*\.fd \.fd-faq-g \{ grid-template-columns: 1fr; \}/);
    expect(part).toMatch(/min-height: 44px/);
    expect(part).not.toMatch(/#[0-9a-f]{3,6}\b/i);
    const dash = readFileSync(join(__dirname, "..", "..", "..", "pages", "Dashboard.tsx"), "utf8");
    expect(dash.indexOf("<FdFaq ")).toBeGreaterThan(0);
    expect(dash.indexOf("<PageDisclaimer inline />")).toBeGreaterThan(dash.indexOf("<FdFaq "));
  });
});
