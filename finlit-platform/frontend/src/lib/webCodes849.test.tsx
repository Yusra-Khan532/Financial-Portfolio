// @vitest-environment jsdom
// 23 Dec 2026: the exchange's web codes in a filing's title show as their characters, once, and always as text.
import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { cleanTitle, webCodes } from "./filings";
import { headline, tidyTitle } from "./feed";

describe("web codes in filing titles", () => {
  it.each([
    ["ABB wins &#8377;271 crore order", "ABB wins ₹271 crore order"], ["&#x20B9;5", "₹5"], ["Larsen &amp; Toubro", "Larsen & Toubro"],
    ["Read &amp;lt;b&amp;gt; once", "Read &lt;b&gt; once"], ["R&D; Q&A; AT&T", "R&D; Q&A; AT&T"], ["&#0; &#55296; &#9999999;", "&#0; &#55296; &#9999999;"],
  ])("%s", (raw, shown) => expect(webCodes(raw)).toBe(shown));
  it("the company report's filing titles read the characters", () => {
    expect(cleanTitle("ABB India Limited has informed the Exchange about order of &#8377;271 crore")).toBe("Order of ₹271 crore");
  });
  it("a title that holds a tag is shown as text, never as HTML", () => {
    const { container } = render(<b>{cleanTitle("A &lt;b&gt;bold&lt;/b&gt; claim")}</b>);
    expect(container.textContent).toBe("A <b>bold</b> claim");
    expect(container.querySelectorAll("b b")).toHaveLength(0);
  });
  it("a title the server decoded and marked as cut keeps one mark", () => {
    const title = "Press Release: ABB India Limited has informed the Exchange regarding a press release dated December 21, 2026, titled \"ABB wins ₹271 crore order to…";
    expect(headline({ title, category: "Press Release" }).match(/…/g)).toHaveLength(1);
    expect(tidyTitle("ABB wins ₹271 crore order to…")).toBe("ABB wins ₹271 crore order to…");
  });
});
