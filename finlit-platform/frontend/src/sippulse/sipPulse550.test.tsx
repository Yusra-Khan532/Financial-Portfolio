// @vitest-environment jsdom
// Task #550 (team, 6 Dec 2026): "add this in mutual fund and etf section naming it SIP pulse and add this in landing page accordingly with corrected
// total number of tools and video shall also be attached in it" (the design pack FinLit-SIP-Pulse). The checks: the page sits in the Mutual funds &
// ETFs menu group (and so on /tools), the landing page lists it with its recording, every tool count is worked out from the lists (44 with it, 45 since task #553 added News Journal), and the
// page draws AMFI's real figures from /api/mf/sip-pulse (fixture550.json: the answer built from AMFI's Oct 2025 to Oct 2026 files and the live fund
// rows of 6 Dec 2026), with every blank saying why and no advice words.
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { MENU } from "../lib/nav";
import { TOOL_GROUPS } from "../lib/mobileNav";
import { AREAS, PLANS, CLIPS, AREA_COUNT, TOOL_COUNT, countWord, inPlan } from "../landing/goliveData";
import { mountSipPulse, NOTES, type SipPulseData } from "./engine.js";
import fixture from "./fixture550.json";

const data = fixture as unknown as SipPulseData;
const root = resolve(__dirname, "../..");
let host: HTMLDivElement | null = null;
let page: { destroy: () => void } | null = null;
const mount = (d: SipPulseData = data) => { host = document.createElement("div"); document.body.appendChild(host); page = mountSipPulse(host, d, { tour: false }); return host; };
afterEach(() => { page?.destroy(); host?.remove(); page = null; host = null; });

describe("task #550: SIP Pulse in the Mutual funds & ETFs section", () => {
  it("the menu group lists it after ETFs, with a New tag day, and the tools page (built from the same groups) shows it", () => {
    const g = MENU.find((x) => x.id === "funds")!;
    // task #751 (B1) put Compare funds after the screener; SIP Pulse still comes after ETFs
    expect(g.items.map((i) => i.to)).toEqual(["/funds", "/funds/screener", "/funds/compare", "/etfs", "/sip-pulse"]);
    const it550 = g.items[4];
    expect([it550.label, it550.added]).toEqual(["SIP Pulse", "2026-12-06"]);
    expect(TOOL_GROUPS.find((x) => x.title === g.title)!.items.map((i) => i.to)).toContain("/sip-pulse");
  });
  it("the app has the route, the server knows the address (seo.py), and the page is free", () => {
    expect(readFileSync(resolve(root, "src/App.tsx"), "utf8")).toMatch(/<Route path="sip-pulse" element={<SipPulsePage \/>} \/>/);
    expect(readFileSync(resolve(root, "../backend/finlit/seo.py"), "utf8")).toMatch(/"sip-pulse": Page\("SIP Pulse:/);
    expect(readFileSync(resolve(root, "src/sippulse/SipPulse.tsx"), "utf8")).toMatch(/plan="free" title="SIP Pulse"/);
  });
});

describe("task #550: the landing page lists it, with the counts worked out and its recording", () => {
  it("Discover has SIP Pulse after Mutual Fund Score: free, its page, its New day and four tiles", () => {
    const d = AREAS.find((a) => a.id === "discover")!;
    const names = d.tools.map((t) => t[1]);
    expect(names.indexOf("SIP Pulse")).toBe(names.indexOf("Mutual Fund Score") + 1);
    const t = d.tools.find((x) => x[1] === "SIP Pulse")!;
    expect([t[2], t[6], t[7]]).toEqual(["Free", "/sip-pulse", "2026-12-06"]);
    expect(t[9]).toHaveLength(4);
  });
  it("the plans table has its row, in every plan; every count comes from the rows (45 tools and 19 on Free once task #553 added News Journal)", () => {
    const rows = PLANS.G.flatMap((g) => g.rows);
    const r = rows.find((x) => x.n === "SIP Pulse")!;
    expect(r.v).toEqual(["Y", "Y", "Y", "Y", "Y", "Y"]);
    expect(PLANS.n).toBe(rows.length);
    expect(PLANS.n).toBe(TOOL_COUNT);
    for (let k = 0; k < PLANS.P.length; k++) expect(PLANS.cnt[k]).toBe(rows.filter((x) => inPlan(x.v[k])).length);
    expect([TOOL_COUNT, AREA_COUNT, countWord(AREA_COUNT)]).toEqual([AREAS.reduce((s, a) => s + a.tools.length, 0), 6, "Six"]);
    // SIP Pulse counts in every plan: each count is one more than without it (task #553: the totals are never pinned, News Journal came after)
    expect(PLANS.cnt).toEqual(PLANS.P.map((_, k) => rows.filter((x) => x.n !== "SIP Pulse" && inPlan(x.v[k])).length + 1));
    // the counts are no longer typed anywhere
    expect(readFileSync(resolve(root, "src/landing/goliveData.js"), "utf8")).not.toMatch(/"n": 4\d,/);
    expect(readFileSync(resolve(root, "src/landing/r926/page.html"), "utf8")).not.toMatch(/Six areas\. \d+\+? tools/);
  });
  it("its recording and poster are on the site, named the way every tool's are (the ▶ Video badge of task #531)", () => {
    expect(CLIPS["SIP Pulse"]).toBe("/landing/golive/clips/sip-pulse.mp4");
    expect(existsSync(resolve(root, "public/landing/golive/clips/sip-pulse.mp4"))).toBe(true);
    expect(existsSync(resolve(root, "public/landing/golive/posters/sip-pulse.jpg"))).toBe(true);
  });
});

describe("task #550: the page draws AMFI's real figures", () => {
  it("the five parts, the 30-second summary and the section bar, from the October 2026 report", () => {
    const h = mount();
    expect([...h.querySelectorAll(".spl-shd h2")].map((x) => x.textContent)).toEqual(["1Overview", "2SIP health", "3Where money moved", "4Sector funds", "5What it means"]);
    const tl = h.querySelector("#spl-tldr")!.textContent!;
    expect(tl).toContain("Equity funds took in ₹32,994 Cr in October, +33.6% on a year ago");
    expect(tl).toContain("4 of 13 equity categories took in more than in September");
    expect(tl).toContain("Defence funds led and IT and technology lagged");
    expect(h.querySelectorAll(".spl-snav a")).toHaveLength(5);
  });
  it("26 tiles in four groups; each has its i note; the SIP tile says why it is blank", () => {
    const h = mount();
    expect([...h.querySelectorAll(".spl-grp h3")].map((x) => x.textContent)).toEqual(["Money coming in (equity funds)", "Investors", "Where the money went", "Whole industry"]);
    expect(h.querySelectorAll(".spl-groups .spl-kpi")).toHaveLength(26);
    for (const b of h.querySelectorAll<HTMLElement>(".spl-ib")) expect(NOTES[b.dataset.g!], b.dataset.g).toBeTruthy();
    const txt = h.querySelector("#spl-groups")!.textContent!;
    for (const s of ["₹83.39 L Cr", "23.3%", "4 of 13", "₹19,872 Cr", "₹9,517 Cr", "from ₹5,131 Cr", "₹11,300 Cr", "from ₹16,873 Cr", "72%", "₹12,974 Cr", "₹6,566 Cr", "silver up 57%", "₹3,514 Cr", "+31.4%", "₹3.96 L Cr", "28.78 Cr", "+15.80 lakh"]) expect(txt, s).toContain(s);
    const sip = [...h.querySelectorAll(".spl-kpi")].find((k) => k.textContent!.startsWith("SIP figures"))!;
    expect(sip.querySelector(".spl-kv")!.textContent).toBe("—");
    expect(sip.textContent).toContain("not in AMFI's data file");
    expect(h.querySelector("#spl-c-sipna")!.textContent).toContain("AMFI publishes SIP figures");
  });
  it("the charts draw, the sector table has every group, and a click on a sector fills the side panel", () => {
    const h = mount();
    for (const id of ["eq", "fol", "db", "sl", "eh", "smf", "st", "tm", "size", "rk", "rr", "sip3", "cost", "new"]) expect(h.querySelector(`#spl-ch-${id} svg`), id).toBeTruthy();
    expect(h.querySelectorAll("#spl-sboard tbody tr")).toHaveLength(19);
    expect(h.querySelector("#spl-sside h3")!.textContent).toBe("Defence");
    (h.querySelector('#spl-sboard tr[data-v="Banking and financial"]') as HTMLElement).click();
    expect(h.querySelector("#spl-sside h3")!.textContent).toBe("Banking and financial");
    expect(h.querySelector("#spl-sstrip")!.textContent).toContain("₹6.01 L Cr");
    // sorting the table by 1-year return puts the highest first
    (h.querySelector('#spl-sboard [data-act="sort"][data-v="r1"]') as HTMLElement).click();
    expect(h.querySelector("#spl-sboard tbody tr td")!.textContent).toBe("Defence");
  });
  it("sources and dates are shown, and the wording describes, never advises", () => {
    const h = mount();
    const disc = h.querySelector("#spl-disc")!.textContent!;
    expect(disc).toContain("For learning only, not investment advice.");
    expect(disc).toContain("AMFI Monthly Category Report, Oct 2025 to Oct 2026");
    expect(disc).toContain("fund returns to 4 Dec 2026; fund size Jul–Sep 2026 average");
    const clone = h.cloneNode(true) as HTMLElement;
    clone.querySelector("#spl-disc")!.remove();
    const words = clone.textContent! + " " + [...h.querySelectorAll("[data-tip]")].map((x) => x.getAttribute("data-tip")).join(" ") + " " + Object.values(NOTES).map((x) => x.join(" ")).join(" ");
    expect(words).not.toMatch(/\b(buy|sell|hold|reduce|avoid|accumulate|target|best|worst|multibagger|top pick)\b/i);
  });
  it("an empty answer shows each part's reason instead of numbers", () => {
    const h = mount({ ...data, status: "empty", flows: { status: "empty", reason: "AMFI's monthly category report has not been loaded yet." }, sectors: { status: "empty", reason: "The fund data has not been loaded yet." } });
    const t = h.textContent!;
    expect(t).toContain("AMFI's monthly category report has not been loaded yet.");
    expect(t).toContain("The fund data has not been loaded yet.");
    expect(h.querySelectorAll(".spl-groups .spl-kpi")).toHaveLength(0);
  });
  it("leaves nothing behind when the page closes", () => {
    const h = mount();
    page!.destroy(); page = null;
    expect(h.children).toHaveLength(0);
    expect(h.classList.contains("spl")).toBe(false);
  });
});

describe("task #660 (W11, 28 Dec 2026): a fall is never called a rise, and the page says which funds it counts", () => {
  const tile = (h: HTMLElement) => [...h.querySelectorAll(".spl-kpi")].find((k) => k.textContent!.startsWith("Largest rise"))!.textContent!;
  it("when every category took in less than the month before, the tile says so and names the smallest fall", () => {
    const d = structuredClone(data) as unknown as { flows: { cats: { id: string; g: string; v: (number | null)[] }[]; metrics: Record<string, unknown> } };
    for (const c of d.flows.cats) if (c.g === "eq") { const n = c.v.length; c.v[n - 2] = 500; c.v[n - 1] = c.id === "dy" ? 419.27 : 100; }
    d.flows.metrics.gainer = "dy";
    const t = tile(mount(d as unknown as SipPulseData));
    expect(t).toContain("None rose this month");
    expect(t).toMatch(/smallest fall: Dividend Yield, \u2212₹81/);
  });
  it("when one did rise it is named as before", () => { const t = tile(mount()); expect(t).not.toContain("None rose"); expect(t).toContain("+₹"); });
  it("both pages say which funds the equity figure counts", () => {
    expect(mount().textContent).toContain("counts open-ended equity funds only");
    expect(readFileSync(resolve(root, "src/pages/FundInsights.tsx"), "utf8")).toContain("close-ended and interval schemes too");
  });
});
