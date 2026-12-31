// @vitest-environment jsdom
// The Services page and the assistant's service answers keep to research and education (the owner, 31 Dec 2026): they explain, and never set an amount,
// a mix or a stock for the reader.
import { cleanup, render } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { ASSISTANT, PRICING, SERVICES } from "../content/site";
import { Services } from "./Services";

afterEach(cleanup);
const ADVICE = /stock selection|help you (pick|decide|choose)|how much risk you can|how much to put in|how much of a portfolio|a simple plan|point out what is missing|parts that need attention|matches your investments/i;

describe("the Services wording", () => {
  it("has no phrase that reads as personal advice", () => {
    const text = render(<MemoryRouter><Services /></MemoryRouter>).container.textContent!;
    expect(text).not.toMatch(ADVICE);
    expect(JSON.stringify([SERVICES, PRICING, ASSISTANT])).not.toMatch(ADVICE);
  });
  it("says plainly what the team does not do", () => {
    const text = render(<MemoryRouter><Services /></MemoryRouter>).container.textContent!;
    expect(text).toContain("We do not tell you what to buy, sell or hold, or how much to invest, and we do not promise returns.");
    expect(text).toContain("A conversation with us is education, not investment advice.");
  });
  it("offers in the assistant only services the form knows", () => {
    const names = SERVICES.map((s) => s.name as string);
    for (const n of Object.values(ASSISTANT)) for (const o of n.options) if (o.action.type === "enquire" && o.action.service) expect(names).toContain(o.action.service);
  });
});
