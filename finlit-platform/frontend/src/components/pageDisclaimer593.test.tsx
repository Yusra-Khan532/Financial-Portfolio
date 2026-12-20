// @vitest-environment jsdom
// Tasks #593 / #627 (team, 7 and 8 Dec 2026): "add disclaimer at every page of every feature, it shall be in a drop box just like we have in mutual
// fund" / "Add disclaimer dropdown box in every page just like we have in mutual funds". Before: 71 of 85 feature pages had no disclaimer box at all
// (only the footer's small print). These tests would have caught that: every feature route gets the Mutual fund drop-down, once.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { PageDisclaimer } from "./PageDisclaimer";
import { disclaimerFor } from "../lib/pageDisclaimer";
import { DiscDrop } from "./DiscDrop";
import { act } from "react";

const read = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");
const app = read("../App.tsx");
const routes = [...app.matchAll(/<Route path="([^"]+)"/g)].map((m) => "/" + m[1].replace(/:symbol/, "RELIANCE").replace(/:id/, "103490").replace(/:[a-z]+/g, "x").replace(/\/\*$/, ""));
const NOT_FEATURE = ["/login", "/account", "/console", "/admin", "/plans", "/pricing", "/faq", "/services", "/about", "/mcp", "/why-we-exist", "/leadership-label", "/contact",
  "/feedback", "/status", "/browser-extension", "/blog", "/legal/x", "/unsubscribe", "/verify-email", "/forgot-password", "/reset-password", "/"];

const at = (path: string) => render(<MemoryRouter initialEntries={[path]}><main><PageDisclaimer /></main></MemoryRouter>);

describe("tasks #593 / #627: a Disclaimer drop-down on every feature page", () => {
  it("every route in the app is either a feature page with a box or one of the listed non-feature pages", () => {
    expect(routes.length).toBeGreaterThan(100);
    const missing = routes.filter((r) => r !== "/*" && r !== "/" + "*" && !NOT_FEATURE.some((n) => r === n || r.startsWith(n.replace(/\/x$/, "") + "/")) && !disclaimerFor(r));
    expect(missing).toEqual([]);
  });
  it("the home page, sign-in, account, admin, company, plans, help, legal and blog pages have none", () => {
    for (const p of NOT_FEATURE) expect(disclaimerFor(p), p).toBeNull();
    expect(disclaimerFor("/blog/some-post")).toBeNull();
    expect(disclaimerFor("/admin/feedback")).toBeNull();
  });
  it("the feature pages the team named, and the ones found without a box, each get one", () => {
    for (const p of ["/screener", "/stocks/RELIANCE", "/prism", "/sectors", "/markets", "/news", "/ipo", "/eps-calculator", "/learn/fno-academy", "/dashboard", "/forum", "/world/gauges", "/fii-dii", "/glossary"])
      expect(disclaimerFor(p), p).not.toBeNull();
  });
  it("fund and ETF pages keep the statutory mutual fund line in the closed row, as the Mutual fund pages do; every other page the information line", () => {
    expect(disclaimerFor("/fund-score-screener")!.lead).toBe("Mutual fund investments are subject to market risks; read all scheme-related documents carefully.");
    expect(disclaimerFor("/etfs/compare-index-funds")!.lead).toMatch(/^Mutual fund investments are subject to market risks/);
    expect(disclaimerFor("/screener")!.lead).toBe("Information only, not investment advice.");
  });
  it("every box says who FinLit is and the limits of the data; the wording only describes", () => {
    for (const p of ["/screener", "/sectors", "/ipo", "/eps-calculator", "/learn/sector-signals", "/forum", "/watchlist", "/funds/insights"]) {
      const d = disclaimerFor(p)!;
      const all = [d.lead, ...d.points].join(" ");
      expect(all).toContain("is not registered with SEBI or AMFI");
      expect(all).toContain("Past performance does not indicate future results.");
      expect(all).not.toMatch(/\b(you should|we recommend|target price|best fund|best stock|strong buy|accumulate)\b/i);
      expect(all.replace(/not a recommendation to buy, sell or hold/g, "")).not.toMatch(/\b(buy|sell|hold)\b/i);
    }
  });
  it("renders the Mutual fund screener's box: closed at first, the Disclaimer tag, the lead line and Details in the closed row", () => {
    const { container } = at("/screener");
    const box = container.querySelector("section.pgd593 details.mfs-disc") as HTMLDetailsElement;
    expect(box).toBeTruthy();
    expect(box.open).toBe(false);
    const sum = box.querySelector("summary")!;
    expect(sum.querySelector(".mfs-disc-k")!.textContent).toBe("Disclaimer");
    expect(sum.querySelector(".mfs-disc-l")!.textContent).toBe("Information only, not investment advice.");
    expect(sum.textContent).toContain("Details");
    expect(screen.getByRole("link", { name: "Research disclosures" }).getAttribute("href")).toBe("/legal/disclosures");
  });
  it("draws nothing on a page that is not a feature", () => {
    expect(at("/about").container.querySelector(".pgd593")).toBeNull();
    expect(at("/").container.querySelector(".pgd593")).toBeNull();
  });
  it("a page with its own disclaimer keeps only its own: every own box is marked, and the layout's copy hides beside it", () => {
    const css = read("../styles/pagedisc593.css");
    expect(css).toContain("main:has([data-own-disc]:not(.gate.is-locked [data-own-disc])) > .pgd593 { display: none; }");   // a locked preview's own box does not count
    for (const f of ["./DcfDisclaimer.tsx", "../mf/compare548/Page.tsx",
      "../mf/Bits.tsx", "../etf/common.tsx", "../pages/MfScreener.tsx", "../pages/SipCalculator.tsx", "../pages/XirrCalculator.tsx", "../pages/RiskRatioCalculators.tsx", "./DiscDrop.tsx",
      ]) expect(read(f), f).toContain('data-own-disc=""');
    for (const f of ["../pages/OrderFlow.tsx", "../pages/TradingLab.tsx", "./prism/ReportView.tsx", "../mf/report/sectionsB.tsx", "./PortfolioDisclaimer.tsx"]) expect(read(f), f).toContain("<DiscDrop ");
  });
  it("the ETF page, ETF compare, similar funds and fund head-to-head use the drop-down form of their note (it was always open)", () => {
    expect(read("../etf/Detail.tsx")).toMatch(/<DataNote [^>]*\bfold \/>/);
    expect(read("../etf/Compare.tsx")).toMatch(/<DataNote [^>]*\bfold \/>/);
    expect(read("../pages/FundSimilar.tsx")).toMatch(/<Foot [^>]*\bfold \/>/);
    expect(read("../pages/FundHeadToHead.tsx")).toMatch(/<Foot [^>]*\bfold \/>/);
  });
  it("the layout places it under the page, above the questions", () => {
    expect(read("./Layout.tsx")).toContain("<Outlet /></Suspense></ErrorBoundary><PageDisclaimer /><Suspense fallback={null}><PageFaqs /></Suspense>");   // S6 (task #666): the questions load after the first view
  });
  it("the four pages that had an open box (Prism report, Mutual fund report, Trading Lab, Order Flow) use the drop-down, with the risk line in its closed row", () => {
    expect(read("./prism/ReportView.tsx")).toMatch(/<DiscDrop className="pzr-disc" tag="h4" lead="Information only, not investment advice\.">\s*<p>\{PRISM_DISCLAIMER\}<\/p><p className="pzr-disc-n">\{PRISM_NOTE\} Information only, not investment advice\.<\/p><\/DiscDrop>/);
    expect(read("../mf/report/sectionsB.tsx")).toMatch(/<DiscDrop className="msr-disc" tag="h2" lead="Mutual fund investments are subject to market risks; read all scheme-related documents carefully\.">/);
    for (const f of ["../pages/TradingLab.tsx", "../pages/OrderFlow.tsx"]) {
      const src = read(f);
      expect(src).toContain('const FNO_RISK = "Intraday and F&O trading carry a high risk of loss; most people who trade them lose money.";');
      expect(src).toContain('<DiscDrop className="tlab-disc" tag="h2" lead={FNO_RISK}><p>{DISCLAIMER}</p></DiscDrop>');
      expect(src).not.toMatch(/<div className="pdisc tlab-disc"/);
    }
  });
  it("a page's own drop-down is closed at first, marked as the page's own, and opens for printing (then goes back)", () => {
    const { container } = render(<DiscDrop lead="Lead line."><p>Body text.</p></DiscDrop>);
    const d = container.querySelector("details.mfs-disc") as HTMLDetailsElement;
    expect(d.open).toBe(false);
    expect(d.hasAttribute("data-own-disc")).toBe(true);
    expect(d.querySelector(".mfs-disc-l")!.textContent).toBe("Lead line.");
    act(() => { window.dispatchEvent(new Event("beforeprint")); });
    expect(d.open).toBe(true);
    act(() => { window.dispatchEvent(new Event("afterprint")); });
    expect(d.open).toBe(false);
    // as a heading (the Mutual fund report, the Lab, Prism) the tag keeps the screener tag's look over the page's own heading rules
    const css = read("../styles/discdrop593.css");
    expect(css).toMatch(/:root main \.mfs-disc > summary > \.mfs-disc-k:is\(h2, h4\) \{ margin: 0; padding: 2px 8px; border: 1px solid var\(--border-strong\);[^}]*font: 700 var\(--fs-12\)\/1\.4 var\(--sans\); letter-spacing: \.04em; text-transform: uppercase;/);
    const h = render(<DiscDrop lead="L." tag="h2"><p>B.</p></DiscDrop>).container.querySelector("summary > h2.mfs-disc-k");
    expect(h?.textContent).toBe("Disclaimer");
  });
});
