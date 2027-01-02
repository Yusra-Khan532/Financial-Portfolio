// @vitest-environment jsdom
// Task #929: All my investments, Equity, MF and ETF portfolio are the approved design of 25 Dec 2026, drawn from the member's own lists and the server's answers.
// Every company, fund and ETF here is invented (__fixtures__/made.ts).
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeAll, describe, expect, it } from "vitest";
import { dataOf, draw, type Drawn } from "./__fixtures__/draw";
import { made, type Made } from "./__fixtures__/made";
import { addressOf, goalOf, goalWords, movedTo, queryOf } from "./PortfolioPages";
import { newsOf, noNames, pressOf } from "./shared";
import type { PageKey } from "./types";

const HERE = __dirname, FRONTEND = join(HERE, "../.."), PAGES: PageKey[] = ["all", "equity", "mf", "etf"];
const VIEWS: Record<PageKey, string[]> = { all: [""], equity: ["portfolio", "diversification", "risk"], mf: ["funds", "mix", "risk"], etf: ["etfs", "inside", "risk"] };

beforeAll(() => {
  window.matchMedia = ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
  window.scrollTo = (() => {}) as typeof window.scrollTo;
  const w = window as unknown as Record<string, unknown> & { CSS?: { escape?: (s: string) => string } };
  w.CSS = { ...w.CSS, escape: (v: string) => v.replace(/[^\w-]/g, (c) => "\\" + c) };
  w.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
  w.IntersectionObserver ??= class { observe() {} unobserve() {} disconnect() {} takeRecords() { return []; } };
  // jsdom measures nothing and draws no canvas
  Range.prototype.getBoundingClientRect = () => ({ x: 0, y: 0, width: 0, height: 0, top: 0, left: 0, right: 0, bottom: 0, toJSON() {} });
  const pen = new Proxy({} as Record<string, unknown>, { get: (t, k) => t[k as string] ?? (k === "measureText" ? () => ({ width: 0 }) : () => {}), set: (t, k, v) => { t[k as string] = v; return true; } });
  HTMLCanvasElement.prototype.getContext = (() => pen) as never;
});
let last: Drawn | null = null;
const show = (page: PageKey, m: Made, view = "", step = "all") => { last?.engine.destroy(); last = draw(page, dataOf(page, made(m)), { view: view || null, step }); return last; };
afterEach(() => { last?.engine.destroy(); last = null; document.body.innerHTML = ""; localStorage.clear(); });

const MEMBERS: [string, Made][] = [
  ["nothing yet", { n: 0 }], ["1 holding of each", { n: 1, funds: 1, etfs: 1 }], ["5", { n: 5, funds: 3, etfs: 3 }], ["30", { n: 30, funds: 6, etfs: 6 }], ["100", { n: 100, funds: 12, etfs: 12 }],
  ["two accounts", { n: 12, funds: 4, etfs: 4, accounts: 2 }], ["no buy prices", { n: 8, funds: 3, etfs: 3, bare: "price" }], ["no quantities", { n: 8, funds: 3, etfs: 3, bare: "qty" }],
  ["one sector", { n: 6, oneSector: true }], ["little known yet", { n: 5, funds: 3, etfs: 3, thin: true }],
];

describe("words for the screen in hand (#660, F8)", () => {
  const was = window.innerWidth, wide = (w: number) => Object.defineProperty(window, "innerWidth", { value: w, configurable: true, writable: true });
  const tips = () => [...new Map([...document.querySelectorAll<HTMLElement>("[data-tip]")].filter((e) => /\b(click|hover|point at)\b/i.test(e.dataset.tip!)).map((e) => [e.dataset.tip, e])).values()].map((e) => { e.dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); return document.querySelector(".tipx")?.textContent ?? ""; }).join(" ");
  afterEach(() => wide(was));
  it("a phone never speaks of a mouse, and a wide screen keeps the approved words", () => {
    const M = /\b(click|hover|point at)\b/i;
    for (const [w, mouse] of [[390, false], [1440, true]] as const) { wide(w); let seen = "";
      for (const page of PAGES) for (const view of VIEWS[page]) seen += show(page, { n: 12, funds: 4, etfs: 4 }, view).text() + tips();
      expect(M.test(seen), `${w}: ${M.exec(seen)?.[0]}`).toBe(mouse); }
  }, 30_000);   // it draws every page in every view at two widths: over five seconds on a busy machine
});

describe("accounts: rename and remove (kept from the pages before)", () => {
  type List = { PF: { eq: { s: string; ac: string; q: number | null; buys?: { ac?: string }[] }[]; sx: { k: string; ac: string }[] }; ACC: { id: string; n: string }[] };
  const q = <T extends Element>(x: string) => document.querySelector<T>(x)!, press = (x: string) => q<HTMLElement>(x).click(), saved = () => last!.calls.filter((c) => c[0] === "save").map((c) => c[1][0] as List);
  it("one account: it can be renamed, not removed", () => {
    const d = show("equity", { n: 5 }, "portfolio"); press("[data-a=more]");
    expect(q("[data-a=acren]").textContent).toBe("Rename this account"); expect(q("[data-a=acrem]")).toBeNull();
    press("[data-a=acren]"); q<HTMLInputElement>("#acn").value = "  "; press("[data-a=acrenok]");
    expect(q("#acer").textContent).toBe("Give the account a name."); expect(saved()).toEqual([]);
    q<HTMLInputElement>("#acn").value = "Long term"; press("[data-a=acrenok]");
    expect(saved()[0].ACC.map((x) => x.n)).toEqual(["Long term"]); expect(q(".dlg")).toBeNull(); expect(d.errors).toEqual([]);
  });
  it("two accounts: no name twice; removing one leaves the other whole, and Undo brings it back", () => {
    const m = made({ n: 12, accounts: 2 }), data = dataOf("equity", m), [one, two] = data.list.acc, was = structuredClone(data.list) as unknown as List["PF"];
    last = draw("equity", data, { view: "portfolio" }); last.engine.open("acren", two.id);
    q<HTMLInputElement>("#acn").value = one.n.toUpperCase(); press("[data-a=acrenok]"); expect(q("#acer").textContent).toMatch(/^You already have an account called/); expect(saved()).toEqual([]);
    last.engine.open("acrem", two.id); expect(q(".dlg .bd").textContent).toContain("Nothing changes at your broker."); press("[data-a=acremok]");
    const now = saved()[0], inOne = was.eq.filter((h) => (h.buys?.length ? h.buys.some((b) => (b.ac ?? h.ac) === one.id) : h.ac === one.id)).map((h) => h.s);
    expect(now.ACC.map((x) => x.id)).toEqual([one.id]); expect(now.PF.eq.map((h) => h.s)).toEqual(inOne); expect(inOne.length).toBeGreaterThan(0); expect(inOne.length).toBeLessThan(12);
    expect(now.PF.eq.every((h) => h.ac === one.id && (h.buys ?? []).every((b) => (b.ac ?? h.ac) === one.id))).toBe(true); expect(now.PF.sx.some((x) => x.ac === two.id)).toBe(false);
    press("[data-a=undo]"); expect(saved()[1].ACC.map((x) => x.id)).toEqual([one.id, two.id]); expect(saved()[1].PF.eq).toHaveLength(12); expect(last.errors).toEqual([]);
  });
});

describe("every section draws for every kind of member", () => {
  for (const [name, m] of MEMBERS) it(name, () => {
    for (const page of PAGES) for (const view of VIEWS[page]) {
      const d = show(page, m, view), t = d.text();
      expect(d.errors, `${page} ${view}`).toEqual([]);
      expect(t.length, `${page} ${view}`).toBeGreaterThan(80);
      expect(t, `${page} ${view}`).not.toMatch(/undefined|NaN|\[object|Infinity|\bnull\b/);
    }
  }, 60_000);
});

describe("the words follow the figures", () => {
  it("counts and grammar follow the number", () => {
    for (const n of [1, 2, 5]) for (const page of PAGES) expect(show(page, { n, funds: n, etfs: n }, VIEWS[page][0]).text(), `${page} ${n}`).not.toMatch(/\b1 (shares|funds|ETFs|sizes|companies|industries|sectors|weeks|days|years)\b/);
  });
  it("the short section says how many lines it has, and the pairs section how many pairs", () => {
    const t = show("equity", { n: 8 }, "diversification").text();
    expect(t).toContain("All 28 pairs");
    expect(t).toMatch(/The whole view in (one line|(two|three|four|five|six|seven|eight) lines)/);
    expect(t).not.toContain("in a few lines");
  });
  it("no sentence of the design's sample member is in the page's code", () => {
    const code = readFileSync(join(HERE, "engine.js"), "utf8");
    for (const s of ["7.6 of 41 shares", "Fairly spread, but big swings", "All 820 pairs", "7th of 28", "1.33× in another", "Yours on 17 Dec", "363 companies"]) expect(code).not.toContain(s);
  });
  it("a list with no quantities shows no money and says what to add", () => {
    for (const page of PAGES) for (const view of VIEWS[page]) { const t = show(page, { n: 6, funds: 3, etfs: 3, bare: "qty" }, view).text(); expect(t, `${page} ${view}`).not.toMatch(/₹0\b(?!\.)/); }
    expect(show("equity", { n: 6, bare: "qty" }, "risk").text()).toContain("Add quantities to see it in rupees");
  });
  it("every page carries the one disclaimer and no advice", () => {
    for (const page of PAGES) { const t = show(page, { n: 8, funds: 4, etfs: 4 }, VIEWS[page][0]).text(); expect(t, page).toMatch(/not (investment )?advice|not a recommendation/i); expect(t, page).not.toMatch(/\b(you should|we recommend|buy now|sell now)\b/i); }
  });
});

describe("In the news", () => {
  const tab = (d: Drawn) => [...d.root.querySelectorAll<HTMLButtonElement>("button")].find((b) => /^In the news/.test(b.textContent ?? ""));
  it("is a second tab of What changed on Equity and on All my investments, with each headline's outlet, date and page", () => {
    for (const page of ["equity", "all"] as PageKey[]) {
      const d = show(page, { n: 8, funds: 3, etfs: 3, press: true }), b = tab(d);
      expect(b?.textContent, page).toMatch(/^In the news (· 2|2 new)$/);      // the third names a person, so it is left out
      b!.click();
      const t = d.text(), links = [...d.root.querySelectorAll<HTMLAnchorElement>('a[href^="https://press.example/"]')];
      expect(t, page).toContain("Opens a plant in Pune"); expect(t, page).toContain('Wins a "green" award & a grant'); expect(t, page).toContain("24 Dec"); expect(t, page).not.toContain("Arun Mehta");
      expect(links.map((x) => [x.textContent, x.target, x.rel]), page).toEqual([["The Daily Ledger", "_blank", "noopener noreferrer"], ["The Daily Ledger", "_blank", "noopener noreferrer"]]);
      expect(d.errors, page).toEqual([]);
    }
  });
  it("is not there while no headline names a share, and never on funds or ETFs", () => {
    expect(tab(show("equity", { n: 8 }))).toBeUndefined();
    for (const page of ["mf", "etf"] as PageKey[]) expect(tab(show(page, { n: 8, funds: 3, etfs: 3, press: true }, VIEWS[page][1])), page).toBeUndefined();
  });
  it("leaves out a page that is not https and a share that is not on the list", () => {
    const row = { s: "AAA", d: "2026-12-24", t: "Opens a plant", o: "The Daily Ledger", u: "https://press.example/1" };
    expect(pressOf({ open: true, days: 7, rows: [row, { ...row, u: "javascript:alert(1)" }, { ...row, s: "BBB" }] }, ["AAA"])).toEqual([{ s: "AAA", iso: "2026-12-24", d: "24 Dec", t: "Opens a plant", o: "The Daily Ledger", u: "https://press.example/1" }]);
    expect(pressOf(undefined, ["AAA"])).toEqual([]);
  });
});

describe("one header and one set of tabs (S1, A6)", () => {
  it("every page has the four tabs with All my investments among them", () => {
    for (const page of PAGES) { const tabs = [...show(page, { n: 5, funds: 3, etfs: 3 }).root.querySelectorAll("nav.tabs button")].map((b) => b.textContent ?? ""); expect(tabs.length, page).toBe(4); expect(tabs[0], page).toMatch(/^All my investments/); }
  });
});

describe("a part that did not come (failed, locked, waiting)", () => {
  it("fails with its reason and Try again, and the rest of the page stays", () => {
    const m = made({ n: 6 }), d0 = dataOf("equity", m);
    last = draw("equity", { ...d0, st: { ...d0.st, risk: { s: "fail", why: "It could not be loaded just now." } } }, { view: "risk", step: "all" });
    expect(last.text()).toContain("Try again");
    const b = [...last.root.querySelectorAll<HTMLElement>("button")].find((x) => x.textContent?.includes("Try again"))!; b.click();
    expect(last.calls.some(([k]) => k === "retry")).toBe(true);
    expect(last.root.querySelector("nav.tabs")).toBeTruthy();
  });
  it("a part another plan has keeps its place and names the plan", () => {
    const d0 = dataOf("equity", made({ n: 6 }));
    last = draw("equity", { ...d0, st: { ...d0.st, tilt: { s: "lock", title: "This part comes with Gold", why: "Style tilt is part of Gold." } } }, { view: "diversification", step: "all" });
    expect(last.text()).toContain("This part comes with Gold");
    expect(last.text()).toContain("Style tilt");
  });
});

describe("filings say what happened, without people's names (S7)", () => {
  it("a change of a person reads as the change and the post", () => {
    expect(noNames("Appointment of Mr Asha Bela Rao as Chief Executiv…", true)).toBe("Appointment: Chief Executive Officer");
    expect(noNames("Appointment of Ms Tara Rose Dale Finn as an Additional Director (N…", true)).toBe("Appointment: Additional Director");
    expect(noNames("Resignation of Ravi Bela from the post of Company Secretary & Compliance Officer", true)).toBe("Resignation: Company Secretary and Compliance Officer");
    expect(noNames("Re-appointment of Dr. A. B. Rao", true)).toBe("Re-appointment");
    expect(noNames("Resignation of Director/KMP/SMP…", true)).toBe("Resignation of Director/KMP/SMP…");
    expect(noNames("Shri Ravi Bela joins the board", true)).toBe("Management change");
  });
  it("other filings lose only the names", () => {
    expect(noNames("Agreement with Mr. Ravi Bela and Ms. Tara Bela (the founders)")).toBe("Agreement with individuals (the founders)");
    expect(noNames("Order from Dr Rao")).toBe("Order from an individual");
    expect(noNames("Credit Rating by CARE Ratings")).toBe("Credit Rating by CARE Ratings");
    expect(noNames("Bagging/Receiving of orders/contracts")).toBe("Bagging/Receiving of orders/contracts");
  });
  it("in New for you too", () => {
    const n = newsOf({ items: [{ id: "a", k: "Companies", on: "", h: "Two filings", m: "", y: "", st: ["", ""], a: { t: "changed" }, sh: [], p: 0, read: false, li: [{ d: "2026-12-20", s: "X", n: "X", t: "Appointment of Mr Ravi Bela as Director" }] }] })!;
    expect(n.items[0].li![0].t).toBe("Appointment: Director");
    expect(newsOf(undefined)).toBeNull();
  });
});

describe("a list just saved stays on screen until the site's answer carries it", () => {
  it("an answer from before the save does not put the old list back", () => {
    const m = made({ n: 5, funds: 3, etfs: 2 }), old = dataOf("mf", m), d = draw("mf", old), qty = () => d.root.querySelector('[data-a="rowm"][data-v="f2"]')!.closest("tr")!.textContent!;
    const was = qty(), next = { ...old, list: { ...old.list, mf: old.list.mf.filter((h) => h.id !== "f0") } };
    d.engine.update({ ...next, busy: true, rev: 2 });                         // a save is on its way: whatever arrives is not taken yet
    expect(d.root.querySelector('[data-a="rowm"][data-v="f0"]')).not.toBeNull();
    d.engine.update({ ...next, busy: false, rev: 3 });                        // the site's own answer after it is
    expect(d.root.querySelector('[data-a="rowm"][data-v="f0"]')).toBeNull();
    expect(was).toBeTruthy(); expect(d.errors).toEqual([]);
  });
});

describe("the AI summary's switch", () => {
  const tabs = (page: PageKey, m: ReturnType<typeof made>) => { const d = draw(page, dataOf(page, m)); d.engine.open("pn", "a"); return [...document.querySelectorAll('[data-a="aitab"]')].map((b) => b.textContent); };
  it("offers every list the member has, on every page", () => {
    for (const p of ["all", "equity", "mf", "etf"] as const) expect(tabs(p, made({ n: 5, funds: 2, etfs: 2 })), p).toEqual(["Everything", "Equity", "Mutual funds", "ETFs"]);
    expect(tabs("equity", made({ n: 5, funds: 0, etfs: 0 }))).toEqual(["Equity"]);
    expect(tabs("equity", made({ n: 5, funds: 2, etfs: 0 }))).toEqual(["Everything", "Equity", "Mutual funds"]);
  });
});

describe("a list that is not here is never taken for an empty one", () => {
  const paste = async (over: object, lists: unknown) => {
    const m = made({ n: 3, funds: 2, etfs: 2 }), full = dataOf("equity", m), d0 = { ...full, loaded: { eq: true, mf: false, etf: false }, list: { ...full.list, mf: [], etf: [] } };
    const d = draw("equity", d0, {}, { match: async (l: unknown[]) => l.map(() => ({ k: "etf", x: { id: "NEWETF", n: "New Gold ETF", p: 10 } })), lists: async () => (lists === "ok" ? { data: { ...full, loaded: { eq: true, mf: true, etf: true } }, why: {} } : { data: d0, why: { etf: "ETF portfolio is part of a higher plan." } }), ...over } as never);
    d.engine.open("add", "paste"); (document.getElementById("pst") as HTMLTextAreaElement).value = "New Gold ETF,5,10";
    d.engine.open("find"); await new Promise((z) => setTimeout(z, 20));
    return { d, full };
  };
  it("a pasted ETF on the Equity page is added to the ETFs already there", async () => {
    const { d, full } = await paste({}, "ok"); d.engine.open("pcommit");
    const [now, was] = d.calls.find((c) => c[0] === "save")![1] as { PF: { etf: { id: string }[] } }[];
    expect(was.PF.etf.map((h) => h.id)).toEqual(full.list.etf.map((h) => h.id));
    expect(now.PF.etf.map((h) => h.id)).toEqual([...full.list.etf.map((h) => h.id), "NEWETF"]);
    expect(d.errors).toEqual([]);
  });
  it("when that list cannot be read, the line is left out and nothing is saved", async () => {
    const { d } = await paste({}, "no");
    expect(document.querySelector('.dlg [data-a="pcommit"]:not([disabled])')).toBeNull();
    expect(d.calls.filter((c) => c[0] === "save")).toEqual([]);
    expect(document.querySelector(".dlg")!.textContent).toContain("ETF portfolio is part of a higher plan.");
  });
  it("on All my investments a list that did not come is named, with Try again, and never reads as an empty one", () => {
    const m = made({ n: 5, funds: 0, etfs: 3 }), note = "Your mutual funds could not be loaded just now, so they are missing from this page and its totals.";
    const off = draw("all", { ...dataOf("all", m), note, loaded: { eq: true, mf: false, etf: true } });
    expect(off.text()).toContain(note); expect(off.text()).toContain("Your funds could not be loaded just now."); expect(off.text()).not.toMatch(/No funds yet/); expect(off.root.querySelector('[data-a="retry"][data-v="all"]')).not.toBeNull();
    expect(draw("all", dataOf("all", m)).text()).toMatch(/No funds yet/);
  });
  it("a page whose list did not come says so, and does not invite the member to begin", () => {
    for (const p of ["mf", "etf"] as const) {
      const d = draw(p, { ...dataOf(p, made({ n: 0, funds: 0, etfs: 0 })), loaded: { eq: true, mf: false, etf: false }, st: { all: { s: "fail", why: "This part could not be loaded just now." } } });
      expect(d.text()).toMatch(/Your (funds|ETFs) could not be loaded/); expect(d.text()).not.toMatch(/to begin/); expect(d.root.querySelector('[data-a="retry"]')).not.toBeNull();
    }
  });
});

describe("a company inside a fund that the member does not hold", () => {
  it("opens its own report page", () => {
    const d = show("mf", { n: 1, funds: 2 }, "mix", "trends"); d.engine.open("co", "INSIDEONLY");
    expect(d.calls.at(-1)).toEqual(["go", ["/stocks/INSIDEONLY"]]);
  });
});

describe("addresses", () => {
  it("saved links keep working", () => {
    expect(queryOf("equity", "?view=risk&step=build&pf=two", "")).toEqual({ pf: "two", view: "risk", step: "build", open: null });
    expect(queryOf("equity", "?tab=risk", "")).toMatchObject({ view: "risk" });
    expect(queryOf("equity", "", "#dividends")).toMatchObject({ open: "divd" });
    expect(movedTo("all", "?tab=mf&step=over")).toBe("/mf-portfolio?step=over");
    expect(movedTo("all", "?tab=equity")).toBe("/holdings");
    expect(movedTo("all", "?tab=other")).toBeNull();
    expect(movedTo("mf", "?tab=mf")).toBeNull();
  });
  it("the page writes the address the packs name", () => {
    expect(addressOf("equity", "d", "tilt")).toBe("/holdings?view=diversification&step=tilt");
    expect(addressOf("equity", "p", "shares", "all")).toMatch(/^\/holdings\?/);
  });
  it("opens the section an address names", () => {
    const d = show("equity", { n: 6 }, "risk", "build");
    expect(d.root.querySelector(".sec")?.getAttribute("data-s") ?? d.text()).toMatch(/build|How it is built/);
  });
  it("the goal and comfort words go there and back", () => {
    for (const [g, c] of [["Under 3 years", "Low"], ["5 to 7 years", "High"]]) expect(goalWords(goalOf(g, c))).toEqual({ goal: g, comf: c });
    expect(goalWords(goalOf())).toEqual({ goal: undefined, comf: undefined });
  });
});

describe("the stylesheet is the packs' own", () => {
  const css = readFileSync(join(HERE, "portfolio-pages.css"), "utf8"), SRC = join(FRONTEND, "../docs/design/portfolio-pages-929/source/styles.css");
  it.runIf(existsSync(SRC))("equals what the port script makes from the pack", () => {
    expect(() => execFileSync("node", ["scripts/port-portfolio-pack-css.mjs", "--check"], { cwd: FRONTEND, stdio: "pipe" })).not.toThrow();
  });
  it("no rule reaches outside the four pages", () => {
    for (const f of ["portfolio-pages.css", "portfolio-pages-site.css"]) {
      const text = readFileSync(join(HERE, f), "utf8").replace(/\/\*[\s\S]*?\*\//g, ""), out: string[] = [];
      for (const m of text.matchAll(/([^{}]+)\{/g)) { const s = m[1].trim(); if (!s || s.startsWith("@") || /^(from|to|[\d.]+%)/.test(s)) continue; if (!/#content\.pf-pages|#pf-layer|body\.pf-bigo/.test(s)) out.push(s); }
      expect(out, f).toEqual([]);
    }
    expect(css.length).toBeGreaterThan(100_000);
  });
});

describe("the bars that stick (S3), inside the site's own frame", () => {
  const css = readFileSync(join(process.cwd(), "src/portfolioPages/portfolio-pages.css"), "utf8");
  const rules = [...css.replace(/\/\*[\s\S]*?\*\//g, "").matchAll(/([^{}]+)\{([^{}]*)\}/g)].filter((m) => /\) \.(tool|sbar)$/.test(m[1].trim()));   // not the table drawn in the whole window
  it("sit under the measured header, never at a typed number", () => {
    const tops = rules.flatMap((m) => [...m[2].matchAll(/(?:^|\s)top: ([^;]+);/g)].map((t) => t[1]));
    expect(tops.length).toBe(4); expect(new Set(tops)).toEqual(new Set(["calc(var(--pf-hb, 65px) - 1px)"]));
  });
  it("a bar the site has slid away is measured where it belongs, so the section bar does not come back over the table", () => {
    const d = show("equity", { n: 12 }, "portfolio", "shares"), tool = d.root.querySelector<HTMLElement>(".tool")!, bar = d.root.querySelector<HTMLElement>(".sbar")!;
    const at = (e: Element, top: number, h: number) => { e.getBoundingClientRect = () => { const t = top + (parseFloat(((e as HTMLElement).style.translate || "").split(" ")[1]) || 0); return { top: t, bottom: t + h, height: h, left: 0, right: 390, width: 390, x: 0, y: t, toJSON: () => ({}) }; }; };
    Object.defineProperty(bar, "offsetHeight", { value: 60 }); at(tool, 0, 51); at(tool.closest(".sec")!, -300, 1200); at(bar, 0, 60);
    dispatchEvent(new Event("scroll")); expect(bar.classList.contains("gone")).toBe(true);
    tool.style.translate = "0px -111px"; dispatchEvent(new Event("finlit:bars-moved"));
    expect(bar.classList.contains("gone")).toBe(true); expect(tool.classList.contains("stuck")).toBe(true);
  });
  it("the column headings stay when the site slides its bars away on a phone", () => { expect(show("equity", { n: 12 }, "portfolio", "shares").root.querySelector(".th")?.hasAttribute("data-bar-keep")).toBe(true); });
});

describe("the AI summary card (A5, S4) and its ready questions", () => {
  const pt = (id: string, quadrant: string) => ({ id, quadrant, text: `Point ${id}.`, page: "holdings", severity: 2, score: 1, how: { metric: "Largest share", value: "18%", yardstick: "10% is the line", source: "Your list", date: "2026-12-24" } });
  const summary = { id: "x1", status: "ok", headline: "One share leads the list.", snapshot: { text: "Six shares in five sectors." }, points: { S: [pt("s1", "S"), pt("s2", "S")], W: [pt("w1", "W")], O: [], T: [pt("t1", "T")] }, skipped: [{ focus: "Yearly return", why: "Needs buy dates." }], notes: [], dates: [{ text: "Prices 24 Dec 2026" }] };
  const card = (page: PageKey) => { const d = draw(page, { ...dataOf(page, made({ n: 6, funds: 3, etfs: 3 })), ai: { [page]: { data: summary, at: "24 Dec 2026, 21:00" } } }); if (!d.root.querySelector("#ai")) d.engine.open("pn", "a"); return d; };
  const asks = (d: Drawn) => [...d.root.querySelectorAll(".aqb")].map((b) => b.textContent);
  it("has every part, with buttons only in an open point", () => {
    const t = card("equity"), ai = t.root.querySelector("#ai")!;
    for (const w of ["Look at these first", "Ask about your shares", "Your goal is", "Comfort with swings", "Strengths", "Weaknesses", "Threats", "Opportunities: checked, nothing stands out.", "1 check we could not run", "it is not advice"]) expect(ai.textContent, w).toContain(w);
    expect(ai.querySelectorAll('[data-a="vote"]').length).toBe(0);
  });
  it("says so when the summary counts fewer holdings than the list shows (#660, M10), and nothing when they agree", () => {
    const line = (count: number) => { const d = draw("equity", { ...dataOf("equity", made({ n: 6 })), ai: { equity: { data: { ...summary, snapshot: { text: `\u20b910 L in ${count} stocks`, count } }, at: "24 Dec 2026, 21:00" } } }); if (!d.root.querySelector("#ai")) d.engine.open("pn", "a"); return d.root.querySelector("#ai .pp")!.textContent; };
    expect(line(4)).toBe("\u20b910 L in 4 stocks. This summary counts 4 of the 6 shares in your list."); expect(line(6)).toBe("\u20b910 L in 6 stocks");
  });
  it("asks the approved questions on each page and answers them from the page's own figures", () => {
    const d = card("all"); expect(asks(d)).toEqual(["What if the market falls 10%?", "Which companies do I hold twice?", "How much is outside India?", "Which part is healthiest?"]);
    d.engine.open("aiq", "3"); expect(d.root.querySelector(".ans")!.textContent).toMatch(/Prism Fundamental \d+, .*Mutual Fund Score \d+.*read by cost, \d\.\d\d% a year/);
  });
  it("asks the approved questions on Equity, MF and ETF too", () => {
    expect(asks(card("etf"))).toEqual(expect.arrayContaining(["What do they cost me a year?", "How much follows the US?", "Which ETF moves my money most?"]));
    expect(asks(card("mf"))).toEqual(expect.arrayContaining(["Do two of my funds do one job?", "What do my funds cost me?", "Which fund ranks lowest?"]));
    expect(asks(card("equity"))).toEqual(expect.arrayContaining(["What if the market falls 10%?", "Which shares swing my list most?", "Where did my loss come from?", "Which shares score lowest?"]));
  });
  it.each(PAGES)("%s: every answer is a whole sentence, with no gap in it", (p) => {
    const x = card(p), n = asks(x).length; expect(n).toBeGreaterThan(1);
    for (let i = 0; i < n; i++) { x.engine.open("aiq", String(i)); const t = x.root.querySelector(".ans")?.textContent ?? ""; expect(t.length).toBeGreaterThan(5); expect(t).not.toMatch(/NaN|undefined|null/); }
    expect(x.errors).toEqual([]);
  });
});
