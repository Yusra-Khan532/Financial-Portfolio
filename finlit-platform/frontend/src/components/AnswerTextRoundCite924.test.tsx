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
