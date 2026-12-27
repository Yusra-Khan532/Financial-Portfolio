import { describe, expect, it } from "vitest";
import { deeperLinks } from "./goDeeper";

describe("the Go deeper list", () => {
  it("shows a Knowledge Centre page's title, its matching question and its date", () => {
    expect(deeperLinks({ go_deeper: [{ doc_id: "K194", title: "Investor Protection", question: "How do I file a complaint through SCORES?", as_of: "2026-12-21",
      link: "/learn/knowledge/investing-basics/investor-protection#faq" }] })).toEqual([
      { to: "/learn/knowledge/investing-basics/investor-protection#faq", label: "Investor Protection › How do I file a complaint through SCORES? · 21 Dec 2026" }]);
  });
  it("never cuts a line inside a sentence: a title and question too long together show the title alone", () => {
    const question = "What " + "very ".repeat(40) + "long question is this?";
    expect(deeperLinks({ go_deeper: [{ doc_id: "K001", title: "A Page", question, as_of: "2026-12-27", link: "/learn/knowledge/a/b#faq" }] })[0].label)
      .toBe("A Page · 27 Dec 2026");
  });
  it("shows nothing it cannot trust, and at most three", () => {
    expect(deeperLinks({ go_deeper: [{ doc_id: "X", title: "Elsewhere", question: null, as_of: null, link: "https://example.com" }] })).toEqual([]);
    expect(deeperLinks(null)).toEqual([]);
    const four = Array.from({ length: 4 }, (_, i) => ({ doc_id: `K00${i}`, title: `T${i}`, question: null, as_of: "bad", link: `/learn/knowledge/a/b${i}#summary` }));
    expect(deeperLinks({ go_deeper: four }).map((x) => x.label)).toEqual(["T0", "T1", "T2"]);
  });
});
