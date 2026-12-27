import { describe, expect, it } from "vitest";
import { deeperLinks } from "./goDeeper";

describe("the Go deeper list", () => {
  it("shows a Knowledge Centre page's title, its matching question and its date", () => {
    expect(deeperLinks({ go_deeper: [{ doc_id: "K194", title: "Investor Protection", question: "How do I file a complaint through SCORES?", as_of: "2026-12-21",
      link: "/learn/knowledge/investing-basics/investor-protection#faq" }] })).toEqual([
      { to: "/learn/knowledge/investing-basics/investor-protection#faq", label: "Investor Protection › How do I file a complaint through SCORES? · 2026-12-21" }]);
  });
  it("shows nothing it cannot trust, and at most three", () => {
    expect(deeperLinks({ go_deeper: [{ doc_id: "X", title: "Elsewhere", question: null, as_of: null, link: "https://example.com" }] })).toEqual([]);
    expect(deeperLinks(null)).toEqual([]);
    const four = Array.from({ length: 4 }, (_, i) => ({ doc_id: `K00${i}`, title: `T${i}`, question: null, as_of: "bad", link: `/learn/knowledge/a/b${i}#summary` }));
    expect(deeperLinks({ go_deeper: four }).map((x) => x.label)).toEqual(["T0", "T1", "T2"]);
  });
});
