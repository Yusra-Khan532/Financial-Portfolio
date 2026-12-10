// @vitest-environment jsdom
// Task #610 (owner, 7 Dec 2026: "why the links are been showing into chat ... seems too bad"): a web source written as a Markdown link (in brackets or not)
// or a bare address is drawn as a small source label that opens the page; never raw. Copy gives "site (address)".
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AnswerText, tableText } from "./AnswerText";
import { linkLabel, plainLinks, safeHref } from "../lib/answerLinks";

afterEach(cleanup);
const FED = [
  "Since you last asked: unchanged.",
  "1. Fed rate",
  "- The latest decision held the target at 3.75%–4.00% on 28 Oct 2026. ([federalreserve.gov](https://www.federalreserve.gov/monetarypolicy/files/monetary20261028a1.pdf#page=1))",
  "- The next FOMC meeting is 8–9 Dec. [federalreserve.gov](https://www.federalreserve.gov/newsevents/2026-december.htm)",
  "2. Rate expectations",
  "- Median path 4.1% for 2026, see https://www.federalreserve.gov/monetarypolicy/fomcprojtabl20260916.htm.",
  "Sources: Federal Reserve Board, 16 Sep and 28 Oct 2026.",
].join("\n");

describe("task #610: web sources as labels, never raw links", () => {
  it("draws every link as a small label that opens the page, with no Markdown left", () => {
    const { container } = render(<AnswerText text={FED} />);
    const links = [...container.querySelectorAll("a.aif-a-link")] as HTMLAnchorElement[];
    expect(links.map((a) => a.textContent)).toEqual(["Federal Reserve", "Federal Reserve", "Federal Reserve"]);
    expect(links[0].href).toBe("https://www.federalreserve.gov/monetarypolicy/files/monetary20261028a1.pdf#page=1");
    expect(links.every((a) => a.target === "_blank" && a.rel.includes("noopener") && a.rel.includes("noreferrer"))).toBe(true);
    const text = container.textContent!;
    expect(text).not.toContain("](");
    expect(text).not.toContain("https://");
    expect(text).not.toContain("([");
    expect(text).not.toContain("federalreserve.gov");                                    // the source's name, never its address or domain
    expect(text).toContain("on 28 Oct 2026.");
    expect(text).toContain("3.75%–4.00%");
    expect(container.querySelectorAll("section.aif-a-sec")).toHaveLength(2);            // the sections are kept
  });

  it("never makes a link of anything but a web address", () => {
    const { container } = render(<AnswerText text={"- Bad [click](javascript:alert(1)) and [file](ftp://x.y/z) stay text."} />);
    expect(container.querySelector("a")).toBeNull();
    expect(safeHref("javascript:alert(1)")).toBeNull();
    expect(safeHref("https://x.org/a?q=\"><b>")).toBe("https://x.org/a?q=%22%3E%3Cb%3E");
    expect(safeHref("https://www.rbi.org.in/x#p")).toBe("https://www.rbi.org.in/x#p");
  });

  it("shows the source's name, never an address or a domain, and Copy gives name (address)", () => {
    expect(linkLabel("https://www.rbi.org.in/x", "https://www.rbi.org.in/x")).toBe("RBI");
    expect(linkLabel("rbi.org.in", "https://www.rbi.org.in/x")).toBe("RBI");
    expect(linkLabel("economictimes.indiatimes.com", "https://economictimes.indiatimes.com/a")).toBe("Economic Times");
    expect(linkLabel("moneycontrol.com", "https://www.moneycontrol.com/news/x")).toBe("Moneycontrol");
    expect(linkLabel(undefined, "https://www.somebank.co.in/report")).toBe("Somebank");
    expect(linkLabel(undefined, "https://abcd.com/x")).toBe("ABCD");
    expect(linkLabel("RBI policy", "https://www.rbi.org.in/x")).toBe("RBI policy");
    expect(plainLinks("Held at 4%. ([federalreserve.gov](https://www.federalreserve.gov/a.pdf#page=1))"))
      .toBe("Held at 4%. Federal Reserve (https://www.federalreserve.gov/a.pdf#page=1)");
    expect(plainLinks("No links here [results filing, 17 Oct 2026]")).toBe("No links here [results filing, 17 Oct 2026]");
  });
  it("a link in a comparison table shows the source's name, and Copy table gives name (address)", () => {
    const md = "RBI vs Fed.\n\n| Measure | RBI | Fed |\n|---|---|---|\n| Policy rate | 5.25% | 3.75%–4.00% |\n| Source | [rbi.org.in](https://www.rbi.org.in/a) | [federalreserve.gov](https://www.federalreserve.gov/b) |\n| Next meeting | Feb | Dec |";
    const { container } = render(<AnswerText text={md} />);
    expect([...container.querySelectorAll("table a.aif-a-link")].map((a) => a.textContent)).toEqual(["RBI", "Federal Reserve"]);
    expect(tableText({ start: 0, end: 1, head: ["Measure", "RBI"], rows: [["Source", "[rbi.org.in](https://www.rbi.org.in/a)"]] }))
      .toBe("Measure\tRBI\nSource\tRBI (https://www.rbi.org.in/a)");
  });
});
