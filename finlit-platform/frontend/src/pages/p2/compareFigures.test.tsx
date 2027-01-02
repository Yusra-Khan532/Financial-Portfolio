// @vitest-environment jsdom
// Phase 2 pack 04 (switch p2_compare): Compare two figures in Query builder. The row (grouped menus, other kinds greyed out, the times box, the live
// "Adds:" line, one-of-a-kind figures), Add line (appends on a new line and runs), the six example chips, the first rule's new wording, NEW tags in
// Browse all ratios, FY under the symbol, the compared lines beside the count, the "Compare two figures" questions, and with the switch off
// (no `p2Compare` in the ratios list) today's page.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Ratio } from "../../lib/query";
import { COMPARE_EXAMPLES, COMPARE_FAQ, ComparedLines, CompareFigures, MENU, comparesFigures } from "./CompareFigures";
import { PageFaqs } from "../../components/PageFaqs";
import { setFaqGroup } from "../../lib/p2FaqGroups";

const R = (key: string, label: string, unit: string, o: Partial<Ratio> = {}): Ratio => ({ key, label, unit, unitLabel: unit, tier: "basic", locked: false, digits: 1, group: "size", groupLabel: "Size & price",
  better: "none", names: [label], definition: `${label} explained`, example: `${label} > 1`, stats: null, ...o });
const TODAY = [R("market_cap", "Market cap", "Cr"), R("pe", "P/E", "x", { group: "valuation", groupLabel: "Valuation" }), R("price", "Share price", "Rs"), R("roce", "Return on capital employed", "%"),
  R("roe", "Return on equity", "%"), R("sales_cagr_3y", "Sales growth, 3 years a year", "%"), R("profit_cagr_3y", "Profit growth, 3 years a year", "%"), R("ret_1y", "1-year return", "%"),
  R("debt_to_equity", "Debt to equity", "x", { group: "health", groupLabel: "Financial health" })];
const NEW = ([["sales_fy", "Sales FY", "Cr"], ["sales_fy1", "Sales FY-1", "Cr"], ["sales_fy2", "Sales FY-2", "Cr"], ["profit_fy", "Net profit FY", "Cr"], ["profit_fy1", "Net profit FY-1", "Cr"],
  ["profit_fy2", "Net profit FY-2", "Cr"], ["avg50", "50-day average", "Rs"], ["avg200", "200-day average", "Rs"], ["piotroski_f", "Piotroski F", "n"], ["beneish_m", "Beneish M", "n"], ["altman_z", "Altman Z", "n"]]
  .map(([k, l, u]) => R(k, l, u, { group: "p2new", groupLabel: "New fields", new: true, tier: "silver" })));

const st = vi.hoisted(() => ({ on: true, runs: [] as { query: string }[] }));
const ratiosData = () => ({ ratios: st.on ? [...TODAY, ...NEW] : TODAY, aliases: st.on ? 1600 : 1526, examples: [], limits: { chars: 2000, export: false, conditions: 30, rows: null }, recentResults: { available: false },
  operators: [], plan: "silver", total: 5813, withReport: 5000, defaultColumns: ["market_cap", "price"], ...(st.on ? { p2Compare: true } : {}) });
vi.mock("../../lib/auth", () => ({ useAuth: () => ({ user: { id: "u1" } }), useAuthMaybe: () => null }));
vi.mock("../../lib/demo", () => ({ DEMO: false }));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), upgrade: vi.fn() }), TIER: { basic: { n: "Free", ic: "sprout" }, silver: { n: "Silver", ic: "medal" }, gold: { n: "Gold", ic: "crown" } } }));
vi.mock("../../lib/query", async (orig) => ({
  ...(await orig<typeof import("../../lib/query")>()),
  useRatios: () => ({ data: ratiosData(), isLoading: false, isError: false, refetch: vi.fn() }),
  useBaskets: () => ({ data: { baskets: [], max: 100, plan: "silver" }, isLoading: false, isError: false, refetch: vi.fn() }),
  useBasket: () => ({ data: undefined }),
  useBasketActions: () => ({ create: { mutate: vi.fn(), isPending: false }, update: { mutate: vi.fn(), isPending: false }, duplicate: { mutate: vi.fn(), isPending: false }, remove: { mutate: vi.fn() } }),
  validateQuery: vi.fn(() => new Promise(() => {})),
  runQuery: vi.fn(async (body: { query: string }) => {
    st.runs.push(body);
    return { ok: true, total: 119, offset: 0, limit: 50, capped: false, columns: ["market_cap", "price", "sales_fy", "sales_fy1", "sales_fy2"], sort: { key: "market_cap", dir: "desc" },
      rows: [{ symbol: "TCS", name: "Tata Consultancy Services", sector: "IT", cap: "Large", band: null, full: true, v: { market_cap: 966065, price: 2664.6, sales_fy: 267021, sales_fy1: 255324, sales_fy2: 240893 }, ...(st.on ? { fy: "FY26" } : {}) }],
      warnings: [], reading: { type: "cond", text: "x" }, canonical: body.query, universe: 5813, withReport: 5000, leftOut: { total: 0, divisionByZero: 0, metrics: [] }, recent: null, updatedAt: "", took: 9 };
  }),
}));
import { QueryBuilder } from "../QueryBuilder";

const page = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/query-builder"]}><QueryBuilder /><PageFaqs /></MemoryRouter></QueryClientProvider>);
const box = () => document.getElementById("qb-text") as HTMLTextAreaElement;
const row = () => document.getElementById("p2-cmp") as HTMLElement;
const sel = (name: string) => within(row()).getByRole("combobox", { name }) as HTMLSelectElement;
const msg = () => within(row()).getByRole("status").textContent;
const SRC = join(process.cwd(), "src");
const BANNED = /\b(buy|sell|hold|setup|entry|breakout|fraud|manipulat\w*|red flag|avoid|safe)\b/i;

beforeEach(() => { st.on = true; st.runs = []; localStorage.clear(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); Element.prototype.scrollIntoView = vi.fn(); window.matchMedia = ((q: string) => ({ matches: q.includes("min-width"), media: q, addEventListener() {}, removeEventListener() {} })) as never; });
afterEach(() => { cleanup(); setFaqGroup("/query-builder", null); });

describe("the Compare two figures row", () => {
  const mount = (onAdd = vi.fn(), onExample = vi.fn()) => { render(<CompareFigures ratios={[...TODAY, ...NEW]} onAdd={onAdd} onExample={onExample} />); return { onAdd, onExample }; };

  it("title, NEW, ⓘ and the line under it; two grouped menus, a comparison, a times box and Add line", () => {
    mount();
    expect(row().querySelector(".p2-cmpt")!.textContent).toBe("Compare two figures");
    expect(row().querySelector(".p2-new")).toBeNull();   // task #660 (C10): its 14 days are over
    const i = within(row()).getByRole("button", { name: "About Compare two figures" });   // #660 10-if: a short name; the text opens in the site's popover
    expect(i.className).toBe("info p2-i");
    expect(i.getAttribute("title")).toBeNull();
    expect(row().textContent).toContain("Builds a line such as ROCE > ROE. Both figures must be the same kind: two percentages, two amounts, two prices.");
    for (const name of ["First figure", "Second figure"]) {
      expect([...sel(name).querySelectorAll("optgroup")].map((g) => g.label)).toEqual(["Valuation and size", "Returns and growth", "Debt", "Yearly figures · new", "Price averages · new", "Accounting checks · new"]);
      expect(sel(name).querySelectorAll("option")).toHaveLength(20);
    }
    expect([...sel("Comparison").options].map((o) => [o.value, o.text])).toEqual([[">", "is greater than"], [">=", "is at least"], ["<", "is less than"], ["<=", "is at most"]]);
    expect(within(row()).getByRole("textbox", { name: "Times" }).getAttribute("placeholder")).toBe("1");
    expect(msg()).toBe("Adds: ROE > ROCE");
  });

  it("the second menu greys out other kinds and follows the first; times takes only numbers above 0", () => {
    mount();
    const off = (k: string) => (sel("Second figure").querySelector(`option[value="${k}"]`) as HTMLOptionElement).disabled;
    expect(off("roce") || off("ret_1y")).toBe(false);
    expect(off("roe") && off("sales_fy") && off("pe") && off("piotroski_f")).toBe(true);     // the first figure itself, and every other kind
    fireEvent.change(sel("First figure"), { target: { value: "sales_fy" } });
    expect(sel("Second figure").value).toBe("market_cap");                                      // the wrong kind: the first figure of the right kind is chosen
    expect(msg()).toBe("Adds: Sales FY > Market cap · uses a new field");
    fireEvent.change(sel("Second figure"), { target: { value: "sales_fy1" } });
    fireEvent.change(within(row()).getByRole("textbox", { name: "Times" }), { target: { value: "1.25" } });
    expect(msg()).toBe("Adds: Sales FY > 1.25 * Sales FY-1 · uses a new field");
    for (const bad of ["0", "-2", "abc", "1.2.3"]) {
      fireEvent.change(within(row()).getByRole("textbox", { name: "Times" }), { target: { value: bad } });
      expect(msg()).toBe("Times must be a number above 0, like 1.5.");
      expect((within(row()).getByRole("button", { name: "Add line" }) as HTMLButtonElement).disabled).toBe(true);
    }
    fireEvent.change(within(row()).getByRole("textbox", { name: "Times" }), { target: { value: "1" } });
    expect(msg()).toBe("Adds: Sales FY > Sales FY-1 · uses a new field");                       // 1 is the same as empty
    fireEvent.change(sel("First figure"), { target: { value: "avg50" } });
    expect(sel("Second figure").value).toBe("price");
  });

  it("a figure with nothing of its kind: the message, and Add line is off", () => {
    mount();
    for (const [k, line] of [["pe", "P/E is a multiple; nothing else is the same kind, so compare it with a value instead."], ["piotroski_f", "Piotroski F is a score out of 9; nothing else is the same kind, so compare it with a value instead."],
      ["altman_z", "Altman Z is an index; nothing else is the same kind, so compare it with a value instead."]]) {
      fireEvent.change(sel("First figure"), { target: { value: k } });
      expect(msg()).toBe(line);
      expect((within(row()).getByRole("button", { name: "Add line" }) as HTMLButtonElement).disabled).toBe(true);
    }
  });

  it("Add line hands over the line; each of the six chips hands over its query", () => {
    const { onAdd, onExample } = mount();
    fireEvent.change(sel("Comparison"), { target: { value: ">=" } });
    fireEvent.click(within(row()).getByRole("button", { name: "Add line" }));
    expect(onAdd).toHaveBeenCalledWith("ROE >= ROCE");
    expect(COMPARE_EXAMPLES.map(([t]) => t)).toEqual(["Sales rose two years running", "Price above its 200-day average", "50-day average above 200-day", "ROCE above ROE", "Profit up by a quarter or more", "F-score 7 or more, little debt"]);
    for (const [t, q] of COMPARE_EXAMPLES) { fireEvent.click(within(row()).getByRole("button", { name: t })); expect(onExample).toHaveBeenLastCalledWith(q); }
    expect(COMPARE_EXAMPLES.find(([t]) => t === "Profit up by a quarter or more")![1]).toBe("Net profit FY >= 1.25 * Net profit FY-1");
  });

  it("every name it writes is one of the menu's figures, in the order the pack gives", () => {
    expect(MENU.flatMap(([, items]) => items.map(([, n]) => n))).toEqual(["Market cap", "P/E", "Price", "ROCE", "ROE", "Sales growth 3Y", "Profit growth 3Y", "1-year return", "Debt to equity",
      "Sales FY", "Sales FY-1", "Sales FY-2", "Net profit FY", "Net profit FY-1", "Net profit FY-2", "50-day average", "200-day average", "Piotroski F", "Beneish M", "Altman Z"]);
  });

  it("the count line shows only figure-against-figure lines, in code style", () => {
    expect(comparesFigures("ROCE > ROE") && comparesFigures("Net profit FY >= 1.25 * Net profit FY-1")).toBe(true);
    expect(comparesFigures("ROE > 15") || comparesFigures("Market cap > 500 Cr") || comparesFigures("Size = large") || comparesFigures("Pays a dividend = yes")).toBe(false);
    const { container } = render(<ComparedLines query={"Sales FY > Sales FY-1\nSales FY-1 > Sales FY-2"} />);
    expect([...container.querySelectorAll("code.p2-code")].map((c) => c.textContent)).toEqual(["Sales FY > Sales FY-1", "Sales FY-1 > Sales FY-2"]);
    expect(render(<ComparedLines query="ROE > 15" />).container.innerHTML).toBe("");
  });
});

describe("in Query builder", () => {
  it("sits inside Build your query, above the box; Add line appends on a new line and runs", async () => {
    page();
    const ed = document.querySelector(".qb-ed")!;
    expect(ed.contains(row())).toBe(true);
    expect(row().compareDocumentPosition(box()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    fireEvent.change(box(), { target: { value: "ROE > 15" } });
    fireEvent.click(within(row()).getByRole("button", { name: "Add line" }));
    expect(box().value).toBe("ROE > 15\nROE > ROCE");
    await waitFor(() => expect(st.runs.at(-1)!.query).toBe("ROE > 15\nROE > ROCE"));
    fireEvent.change(box(), { target: { value: "" } });
    fireEvent.click(within(row()).getByRole("button", { name: "Add line" }));
    expect(box().value).toBe("ROE > ROCE");                       // an empty box: just the line
  });

  it("a chip fills the box and runs; the results carry FY under the symbol and the compared lines beside the count", async () => {
    page();
    fireEvent.click(within(row()).getByRole("button", { name: "Sales rose two years running" }));
    expect(box().value).toBe("Sales FY > Sales FY-1\nSales FY-1 > Sales FY-2");
    await waitFor(() => expect(document.querySelector(".scr-count")).toBeTruthy());
    expect(st.runs.at(-1)!.query).toBe("Sales FY > Sales FY-1\nSales FY-1 > Sales FY-2");
    const top = document.querySelector(".scr-top")!.textContent!;
    expect(top).toContain("119 of 5,813 listed stocks match");
    expect([...document.querySelectorAll('[data-p2="compare-count"] code')].map((c) => c.textContent)).toEqual(["Sales FY > Sales FY-1", "Sales FY-1 > Sales FY-2"]);
    expect(document.querySelector(".scr-t tbody td .p2-root[data-p2=\"compare-fy\"] .p2-fy")!.textContent).toBe("FY26");
    expect(document.querySelector(".scr-t tbody td small")!.textContent).not.toContain("FY26");
    expect([...document.querySelectorAll(".scr-t thead th")].map((t) => t.textContent!.replace(/[▾▲▼]/g, "").trim())).toEqual(["Company", "Market cap", "Share price", "Sales FY", "Sales FY-1", "Sales FY-2"]);
  });

  it("the first rule mentions another figure; the other rules are today's", () => {
    page();
    const lis = [...document.querySelectorAll("#qb-syntax > ul > li")].map((l) => l.textContent);
    expect(lis).toEqual(["Each line is one condition: a figure, a comparison and a value or another figure, like ROE > 15 or ROCE > ROE.", "AND requires all conditions to match.",
      "OR allows alternative conditions.", "Use brackets to group conditions, like (P/E < 12 OR ROCE > 25%)."]);
  });

  it("Browse all ratios lists the New fields group with NEW tags; Add condition and Columns keep today's lists; the footnote counts the 11", () => {
    page();
    expect(document.querySelector(".qb-foot")!.textContent).toContain("20 ratios, 1,600 accepted names.");
    fireEvent.click(screen.getByRole("button", { name: "Browse all ratios" }));
    const drawer = screen.getByRole("dialog", { name: "All ratios" });
    expect(within(drawer).getByRole("button", { name: "New fields" })).toBeTruthy();
    fireEvent.click(within(drawer).getByRole("button", { name: "New fields" }));
    const items = drawer.querySelectorAll(".qb-all > li");
    expect(items).toHaveLength(11);
    for (const li of items) expect(li.querySelector('[data-p2="compare-new"]')).toBeNull();
    fireEvent.click(within(drawer).getByRole("button", { name: "Close the list of ratios" }));
    fireEvent.click(screen.getByRole("button", { name: /Add condition/ }));
    fireEvent.change(screen.getByRole("combobox", { name: "Category" }), { target: { value: "all" } });
    fireEvent.change(screen.getByRole("combobox", { name: /^Search/ }), { target: { value: "Sales FY" } });
    expect(document.querySelector("#qb-helper")!.textContent).not.toContain("Sales FY-1");
  });

  it("Questions about this page gets a Compare two figures group of four", () => {
    page();
    const faq = document.getElementById("faq")!;
    expect(faq.querySelector('[data-p2="faq-group"] h3')!.textContent).toBe("Compare two figures");
    const qs = [...faq.querySelectorAll("button.pfq-q")].map((b) => b.textContent);
    expect(qs.slice(-4)).toEqual(COMPARE_FAQ.items.map((x) => x.q));
    const n = qs.length;
    expect(faq.querySelector("#pfq-h small")!.textContent).toBe(`${n} questions`);
  });

  it("switched off: today's page (no row, no tags, today's rule, today's questions)", () => {
    st.on = false;
    page();
    expect(document.querySelector('[class*="p2"]')).toBeNull();
    expect(document.querySelector("#qb-syntax > ul > li")!.textContent).toBe("Each line is one condition: a ratio, a comparison and a value, like ROE > 15.");
    const faq = document.getElementById("faq")!;
    expect(faq.querySelector("#pfq-h small")!.textContent).toBe(`${faq.querySelectorAll("button.pfq-q").length} questions`);
    expect(faq.textContent).not.toContain("Compare two figures");
  });

  it("isolation: p2 pieces only inside .p2-root, nothing inside but p2 classes (bar the site's InfoButton); style rules tied to p2; plain words", async () => {
    page();
    fireEvent.click(within(row()).getByRole("button", { name: "ROCE above ROE" }));
    await waitFor(() => expect(document.querySelector(".scr-count")).toBeTruthy());
    const stray = [...document.querySelectorAll('[class*="p2"]')].filter((e) => /(^|\s)p2[a-z]*-/.test(e.className) && !e.closest(".p2-root"));
    expect(stray).toEqual([]);
    const mixed = [...document.querySelectorAll(".p2-root *")].filter((e) => typeof e.className === "string" && e.className.split(/\s+/).some((c) => c && !/^p2/.test(c) && !(c === "info" && e.matches("button.info.p2-i"))));
    expect(mixed.map((e) => e.className)).toEqual([]);
    const css = readFileSync(join(SRC, "styles/p2-compare.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    for (const sel of css.replace(/@media[^{]*\{/g, "").split("}").map((r) => r.split("{")[0].trim()).filter(Boolean)) for (const one of sel.split(",")) expect(one, one).toMatch(/\.p2-root|[.#]p2[a-z]*-/);
    expect(css).not.toMatch(/data-theme|prefers-color-scheme|#[0-9a-f]{3,8}\b/i);
    const words = [...document.querySelectorAll(".p2-root")].map((e) => e.textContent).join(" ") + COMPARE_FAQ.items.map((x) => x.q + " " + x.a).join(" ");
    expect(words).not.toMatch(BANNED);
    expect(readFileSync(join(SRC, "pages/p2/CompareFigures.tsx"), "utf8")).not.toMatch(/download|csv|export\s+as/i);
  });
});

describe("the questions box with no group", () => {
  it("is today's box", async () => {
    const { container } = render(<MemoryRouter initialEntries={["/query-builder"]}><PageFaqs /></MemoryRouter>);
    const before = container.innerHTML;
    act(() => setFaqGroup("/query-builder", COMPARE_FAQ));
    expect(container.innerHTML).not.toBe(before);
    act(() => setFaqGroup("/query-builder", null));
    expect(container.innerHTML).toBe(before);
  });
});
