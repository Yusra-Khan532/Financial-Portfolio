// @vitest-environment jsdom
// The qualitative shape (B7's no-key answers, 24 Dec 2026; D7 READABLE of the owner's M9/M10 run): FinLit's own round-bracket source is drawn as
// a short muted chip that opens the page ("FinLit Learn · <doc> · <date>", "FinLit Glossary · <term>"), never as 190 characters of body text; the
// answer's text is unchanged, so copying it still copies the full source.
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { AnswerText, roundCite } from "./AnswerText";

afterEach(cleanup);
const LEARN = "The 10-year bond yield was 6.32% on 23 Dec 2026. (FinLit Learn: Interest rates and bond yields › Questions people ask › What is the 10-year bond yield in India? · 24 Dec 2026, finlitventures.com/learn/economy/interest-rates-and-bond-yields#faq)";
const GLOSS = "- Operating margin is operating profit as a share of revenue. (FinLit Glossary: Operating margin (OPM), finlitventures.com/glossary#operating-margin-opm)";

describe("FinLit's round-bracket sources as chips", () => {
  it("labels a Learn source by its document and date, and a Glossary source by its term", () => {
    expect(roundCite("FinLit Learn", "Interest rates and bond yields › Questions people ask › What is the 10-year bond yield in India? · 24 Dec 2026",
      "finlitventures.com/learn/economy/interest-rates-and-bond-yields#faq"))
      .toEqual({ label: "FinLit Learn · Interest rates and bond yields · 24 Dec 2026", href: "/learn/economy/interest-rates-and-bond-yields#faq" });
    expect(roundCite("FinLit Glossary", "Operating margin (OPM)", "finlitventures.com/glossary#operating-margin-opm"))
      .toEqual({ label: "FinLit Glossary · Operating margin (OPM)", href: "/glossary#operating-margin-opm" });
  });

  it("draws the chip in place of the long source, and keeps the answer's words", () => {
    const { container } = render(<AnswerText text={`${LEARN}\n${GLOSS}`} />);
    const chips = [...container.querySelectorAll("a.aif-a-cite")].map((a) => [a.textContent, a.getAttribute("href")]);
    expect(chips).toEqual([["FinLit Learn · Interest rates and bond yields · 24 Dec 2026", "/learn/economy/interest-rates-and-bond-yields#faq"],
                           ["FinLit Glossary · Operating margin (OPM)", "/glossary#operating-margin-opm"]]);
    const shown = container.textContent ?? "";
    expect(shown).toContain("The 10-year bond yield was");
    expect(shown).not.toContain("Questions people ask");
    expect(shown).not.toContain("finlitventures.com");
  });

  it("leaves an ordinary parenthesis and a square-bracket source as before", () => {
    const { container } = render(<AnswerText text={"Revenue grew 7.9% (the fastest in five years). [results filing, 16 Oct 2026]"} />);
    expect(container.textContent).toContain("(the fastest in five years)");
    expect([...container.querySelectorAll(".aif-a-cite")].map((x) => x.textContent?.trim())).toEqual(["results filing, 16 Oct 2026"]);
  });
});

// CodeQL (js/xss-through-dom, AnswerText.tsx:108; the coordinator, 24 Dec 2026): the chip's link was "/" + whatever followed the domain, so
// "finlitventures.com//evil.example/x" became "//evil.example/x", a link to another site, and answer text can carry such a string. A chip now
// links only to a same-origin FinLit Learn or Glossary page; anything else is left as the plain text it was.
describe("the chip links only to FinLit's own Learn and Glossary pages", () => {
  const off = [
    "finlitventures.com//evil.example/x",                 // the double slash: another site
    "finlitventures.com/\\evil.example/x",                // a backslash: browsers read it as a slash
    "finlitventures.com/%2F%2Fevil.example/x",            // an encoded double slash
    "finlitventures.com/%5Cevil.example/x",               // an encoded backslash
    "finlitventures.com/learn//evil.example/x",           // a double slash further in
    "finlitventures.com/learn/\\\\evil.example",          // a backslash further in
    "finlitventures.com/learn/a\u0000b",                  // a control character
    "finlitventures.com/stocks/TCS",                      // a FinLit page the round sources never cite
    "finlitventures.com/javascript:alert(1)",
  ];
  it.each(off)("refuses %s", (address) => {
    expect(roundCite("FinLit Learn", "Some doc · 24 Dec 2026", address).href).toBeNull();
  });

  it("keeps the normal Learn and Glossary sources, with their anchors", () => {
    expect(roundCite("FinLit Learn", "Banks · 24 Dec 2026", "www.finlitventures.com/learn/sectors/financial-services/banks?view=full#cos").href)
      .toBe("/learn/sectors/financial-services/banks?view=full#cos");
    expect(roundCite("FinLit Glossary", "CASA ratio", "finlitventures.com/glossary#casa-ratio").href).toBe("/glossary#casa-ratio");
    expect(roundCite("FinLit Glossary", "CASA ratio", "finlitventures.com/glossary/casa-ratio").href).toBe("/glossary/casa-ratio");
  });

  it("draws no link for a refused address: the source stays the plain text it was", () => {
    const bad = "Yields rose. (FinLit Learn: Rates · 24 Dec 2026, finlitventures.com//evil.example/x)";
    const { container } = render(<AnswerText text={bad} />);
    expect(container.querySelectorAll("a").length).toBe(0);
    expect(container.textContent).toContain("finlitventures.com//evil.example/x");
  });
});
