// @vitest-environment jsdom
// Task #475: "add this in SIP calculator itself we will give both normal sip and step up sip calculator we will give its info in the read
// box which tells what both sip calculator do". The SIP calculator offers Normal SIP and Step-up SIP, and a box above it says what each
// one does, with the team's note's example worked out by the calculator itself. The maths is held to the note in lib/sip475.test.ts.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

vi.mock("../lib/ui", async (orig) => ({ ...(await orig<typeof import("../lib/ui")>()), useUI: () => ({ toast: () => undefined }) }));
import { SIP_DISCLAIMER_LEAD, SipCalculator } from "./SipCalculator";
import { PAGE_FAQS } from "../content/pageFaqs";

let search = "";
function Where() { search = useLocation().search; return null; }
const page = (q = "") => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })}>
    <MemoryRouter initialEntries={["/sip-calculator" + q]}><SipCalculator /><Where /></MemoryRouter>
  </QueryClientProvider>);
const mode = () => within(screen.getByRole("radiogroup", { name: "Calculator" }));
const big = () => document.querySelector(".sip-big b")!.getAttribute("title");
// the figures glide to a new value (instant under reduced motion, which this test asks for); a changed figure is read once it has settled
window.matchMedia = ((q: string) => ({ matches: q.includes("reduce"), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as typeof window.matchMedia;
const bigIs = (v: string) => waitFor(() => expect(big()).toBe(v));
const about = () => document.querySelector("details.sip-about") as HTMLDetailsElement;

afterEach(() => { cleanup(); localStorage.clear(); });

describe("task #475: Normal SIP and Step-up SIP in the SIP calculator", () => {
  it("offers both calculators, Normal SIP first and chosen by default", () => {
    page();
    const opts = mode().getAllByRole("radio");
    expect(opts.map((o) => o.querySelector("b")!.textContent)).toEqual(["Normal SIP", "Step-up SIP"]);
    expect(opts[0].getAttribute("aria-checked")).toBe("true");
    expect(screen.getByLabelText("Monthly investment")).toBeTruthy();
    expect(screen.queryByLabelText("Annual step-up")).toBeNull();
    expect(big()).toBe("₹5,75,097");   // the normal SIP's figure is unchanged (₹2,500 a month, 10 years, 12%)
  });

  it("Step-up SIP shows the step-up next to the starting amount, works out the note's example, and keeps it in the link", async () => {
    page("?p=10000");
    fireEvent.click(mode().getByRole("radio", { name: /Step-up SIP/ }));
    expect(screen.getByLabelText("Starting monthly investment")).toBeTruthy();
    expect((screen.getByLabelText("Annual step-up") as HTMLInputElement).value).toBe("10");
    // the page's default settings (annual ÷ 12, end of month): the note's table gives 33,40,917 on 19,12,491 put in
    await bigIs("₹33,40,917");
    await waitFor(() => expect(document.querySelector(".sip-kv b")!.getAttribute("title")).toBe("₹19,12,491"));
    const cmp = document.querySelector(".sip-cmp")!.textContent!;
    expect(cmp).toContain("rises from ₹10,000 to ₹23,579 a month by year 10");
    expect(cmp).toContain("A Normal SIP of ₹10,000 a month comes to ₹23,00,387");
    await waitFor(() => expect(search).toContain("sk=pct"));
    // the year table gains the monthly SIP column
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toContain("Monthly SIP");
  });

  it("the settings that change the answer are stated next to the result, and change with it", () => {
    page("?p=10000&sk=pct&t=start&c=effective");
    expect(mode().getByRole("radio", { name: /Step-up SIP/ }).getAttribute("aria-checked")).toBe("true");
    expect(big()).toBe("₹32,68,898");     // the note's headline figure: effective, start of month
    expect(document.querySelector(".sip-basis")!.textContent).toContain("the effective monthly rate, each instalment paid at the start of the month");
    expect(document.querySelector(".sip-basis")!.textContent).toContain("not a forecast");
  });

  it("a step-up by a fixed rupee amount is offered too, and switching back to Normal SIP keeps the choice for next time", async () => {
    page("?p=10000&sk=pct");
    fireEvent.click(screen.getByRole("radio", { name: "By ₹" }));
    expect(screen.getByLabelText("Annual step-up amount")).toBeTruthy();
    fireEvent.click(mode().getByRole("radio", { name: /Normal SIP/ }));
    expect(screen.queryByLabelText("Annual step-up amount")).toBeNull();
    await bigIs("₹23,00,387");
    fireEvent.click(mode().getByRole("radio", { name: /Step-up SIP/ }));
    expect(screen.getByLabelText("Annual step-up amount")).toBeTruthy();
  });

  it("the step-up is no longer hidden under More options", () => {
    page();
    const more = screen.getByRole("button", { name: /More options/ });
    expect(more.textContent).toContain("More options: one-time amount, timing");
    fireEvent.click(more);
    expect(screen.queryByRole("radiogroup", { name: "Step-up" })).toBeNull();
    expect(screen.getByRole("radiogroup", { name: "Instalment timing" })).toBeTruthy();
  });

  it("the read box says what both calculators do, with the note's figures", async () => {
    page();
    const d = about();
    expect(d.open).toBe(false);
    const row = d.querySelector(":scope > summary") as HTMLElement;
    expect(row.querySelector("h2")!.textContent).toBe("Normal SIP and Step-up SIP: what each calculator does");
    expect(row.textContent).toContain("A Normal SIP puts in the same amount every month; a Step-up SIP raises the monthly amount once a year.");
    expect(row.querySelector(".sip-about-tg")!.textContent).toBe("Read");
    fireEvent.click(row);
    await waitFor(() => expect(about().open).toBe(true));
    expect(localStorage.getItem("finlit.sip.about.guest")).toBe("open");
    const h3 = [...d.querySelectorAll("h3")].map((h) => h.textContent);
    expect(h3).toEqual(["Normal SIP", "Step-up SIP", "Example: ₹10,000 a month, 10% step-up, 12% a year, 10 years"]);
    const text = d.textContent!;
    expect(text).toContain("A Normal SIP is the same calculation with a 0% step-up.");
    expect(text).toContain("The raise applies from the first month of each new year.");
    expect(text).toContain("rises from ₹10,000 in year 1 to ₹23,579 in year 10, and ₹19,12,491 is put in");
    const rows = [...d.querySelectorAll("tbody tr")].map((r) => [...r.querySelectorAll("td")].map((c) => c.textContent));
    expect(rows).toEqual([
      ["Annual ÷ 12, end of month", "₹33,40,917", "₹23,00,387"],
      ["Annual ÷ 12, start of month", "₹33,74,326", "₹23,23,391"],
      ["Effective annual, end of month", "₹32,38,172", "₹22,19,300"],
      ["Effective annual, start of month", "₹32,68,898", "₹22,40,359"],
    ]);
  });

  it("'What each calculator does' opens the box; 'Load this example' fills the calculator", async () => {
    page();
    fireEvent.click(screen.getByRole("button", { name: "What each calculator does" }));
    await waitFor(() => expect(about().open).toBe(true));
    fireEvent.click(screen.getByRole("button", { name: "Load this example into the calculator" }));
    expect(mode().getByRole("radio", { name: /Step-up SIP/ }).getAttribute("aria-checked")).toBe("true");
    expect((screen.getByLabelText("Starting monthly investment") as HTMLInputElement).value).toBe("10,000");
    await bigIs("₹33,40,917");
  });

  it("describes, never advises, and the disclaimer stays", () => {
    page("?sk=pct");
    const words = (document.querySelector(".sip-about")!.textContent! + document.querySelector(".sip-main")!.textContent!).toLowerCase();
    for (const w of [/\bbuy\b/, /\bsell\b/, /\bhold\b/, /\btarget\b/, /\bbest\b/, /\bshould\b/, /\brecommend/, /\bguarantee/]) expect(words).not.toMatch(w);
    expect(document.querySelector("details.sip-dsc .sip-dsc-l")!.textContent).toBe(SIP_DISCLAIMER_LEAD);
  });

  it("the FAQ (both copies) points to the Step-up SIP choice, and the new CSS is scoped to the SIP page", () => {
    const sip = PAGE_FAQS.find((p) => p.id === "sip-calculator")!;
    const a = sip.items.find((i) => i.q.startsWith("Can I raise my SIP"))!.a;
    expect(a).toContain("Choose Step-up SIP at the top of the calculator");
    const json = readFileSync(resolve(__dirname, "../../../scripts/data/page-faqs.json"), "utf8");
    expect(json).toContain(a);
    const css = readFileSync(resolve(__dirname, "../styles/sip.css"), "utf8");
    for (const sel of css.match(/^[^@/{}\s][^{]*\{/gm) || []) for (const part of sel.replace("{", "").split(",")) expect(part.trim()).toMatch(/^(\.sip-|:root\[data-theme="dark"\] \.sip-|from|to|\d)/);
  });
});
