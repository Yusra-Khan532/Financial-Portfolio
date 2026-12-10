// @vitest-environment jsdom
// Task #634 (team, 10 Dec 2026): "why disclamer is written twice it shall be like dashboard". The portfolio pages' bottom drew a fold titled
// "Disclaimer" around a box titled "Disclaimer" again; it is now the dashboard's drop-down, with "Disclaimer" written once, on every page that uses it.
import { describe, expect, it } from "vitest";
import { useState } from "react";
import { fireEvent, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { PageBottom, type BottomKind } from "./PageBottom";
import { VisitFolds } from "./VisitFold";
import { PortfolioDisclaimer } from "../../components/PortfolioDisclaimer";

const at = (ui: React.ReactNode, path = "/holdings") =>
  render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter></QueryClientProvider>);
/** Every leaf element that reads just "Disclaimer": the word as a title or tag, as a reader sees it. */
const words = (el: Element) => [...el.querySelectorAll("*")].filter((x) => x.children.length === 0 && /^disclaimer:?$/i.test((x.textContent ?? "").trim()));

describe("task #634: the portfolio pages' Disclaimer is written once, as on the dashboard", () => {
  const pages: [string, BottomKind, string][] = [["/holdings", "equity", "This page describes the shares in your list"],
    ["/mf-portfolio", "mf", "This page describes your mutual funds"], ["/etf-portfolio", "etf", "Prices are NSE closing prices"]];
  for (const [path, kind, text] of pages) {
    it(`${path}: one drop-down, the dashboard's look (tag, lead line, Details), closed, with the page's own text inside`, () => {
      const { container } = at(<PageBottom kind={kind} sources="Sources." />, path);
      const pgb = container.querySelector(".pgb")!;
      expect(words(pgb)).toHaveLength(1);                                   // the bug: two ("Disclaimer" fold title + "Disclaimer" box heading)
      expect(pgb.querySelectorAll("details.mfs-disc")).toHaveLength(1);
      const d = pgb.querySelector("details.mfs-disc.pgb-disc") as HTMLDetailsElement;
      expect(d.hasAttribute("data-own-disc")).toBe(true);                   // the layout's general box stays hidden beside it
      expect(d.open).toBe(false);
      expect(d.querySelector("summary > h2.mfs-disc-k")!.textContent).toBe("Disclaimer");
      expect(d.querySelector("summary .mfs-disc-l")!.textContent).toBe("Information only, not investment advice.");
      expect(d.querySelector("summary .mfs-disc-more")!.textContent).toBe("Details");
      expect(d.textContent).toContain(text);
      expect(d.querySelector(".pdisc, .sp-fold")).toBeNull();               // no box or fold inside
      expect(pgb.querySelector(".sp-fold.pgb-disc")).toBeNull();
    });
  }
  it("All my investments: its own paragraphs, the word once", () => {
    const { container } = at(<PageBottom sources="S." disclaimer={<><p>Own text.</p><p>Second line.</p></>} />, "/my-investments");
    const d = container.querySelector(".pgb details.pgb-disc")!;
    expect(words(container)).toHaveLength(1);
    expect(d.textContent).toContain("Own text.Second line.");
  });
  it("open, it adds who FinLit is and the legal links, as the dashboard's box does", () => {
    const { container } = at(<PortfolioDisclaimer kind="equity" />);
    const d = container.querySelector("details")!;
    expect(d.textContent).toContain("FinLit Ventures is a technology company and is not registered with SEBI or AMFI.");
    expect(d.querySelector('a[href="/legal/disclosures"]')!.textContent).toBe("Research disclosures");
    expect(d.querySelector('a[href="/legal/terms"]')!.textContent).toBe("Terms");
  });
  it("once the member opens it, it stays open for the visit when the bottom is drawn again (another view or step)", () => {
    function Page() { const [n, setN] = useState(0); return <VisitFolds><button onClick={() => setN(n + 1)}>again</button><PageBottom key={n} kind="equity" sources="S." /></VisitFolds>; }
    const { container, getByText } = at(<Page />);
    let d = container.querySelector("details.pgb-disc") as HTMLDetailsElement;
    d.open = true; fireEvent(d, new Event("toggle"));
    fireEvent.click(getByText("again"));
    d = container.querySelector("details.pgb-disc") as HTMLDetailsElement;
    expect(d.open).toBe(true);
  });
});
