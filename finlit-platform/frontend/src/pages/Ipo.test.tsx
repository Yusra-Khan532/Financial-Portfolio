// @vitest-environment jsdom
// IPO calendar: the details show the facts that are in the data, listing-day arithmetic, compliance wording, the GMP record and ?open=<id>.
// Task #716: the page is the team's IPO dashboard pack now (ipoDashboard/); the layout tests of task #307 moved to ipoDashboard/dashboard716.test.tsx.
// Task #329: the calendar is now the first view (Open and upcoming) of the one IPOs page; the Listed table holds the last 30 days only, its seven columns
// sort, and "See the N →" opens the second view (the new page's own rules: pages/ipos329.test.tsx).
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Ipo } from "../lib/ipo";
import { listingMove, timeline } from "../lib/ipo";

const st = vi.hoisted(() => ({ data: [] as unknown[], gmp: undefined as unknown, board: "" }));
const HIST = vi.hoisted(() => ({ items: [] as unknown[], asOf: "2026-10-20", updatedAt: null, note: "",
  sources: { issue: { name: "InvestorGain", url: "https://www.investorgain.com/", what: "" }, nse: { name: "NSE", url: null, what: "" }, prices: { name: "NSE", url: null, what: "" } } }));
// task #927: no offer document is held in these tests (the button has its own: components/ipo/ReadDrhp.test.tsx)
vi.mock("../lib/ipoDocs", async (orig) => ({ ...(await orig<typeof import("../lib/ipoDocs")>()), useIpoDocIndex: () => ({ data: { docs: {}, notPublic: [] }, isError: false }) }));
vi.mock("../lib/deals", async (orig) => ({ ...(await orig<typeof import("../lib/deals")>()), useIpoDeals: () => ({ data: undefined, isLoading: true, isError: false }) }));
vi.mock("../lib/ipo", async (orig) => ({ ...(await orig<typeof import("../lib/ipo")>()), useIpos: () => ({ data: st.data, isLoading: false, isError: false }),
  useGmpRecord: (b: string) => { st.board = b; return { data: st.gmp, isLoading: false, isError: false }; } }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../lib/ipoHistory", async (orig) => ({ ...(await orig<typeof import("../lib/ipoHistory")>()), useIpoHistory: () => ({ data: HIST, isLoading: false, isError: false }) }));
vi.mock("../components/ChartHelp", () => ({ ChartHelp: () => null }));
import { IpoPage } from "./Ipo";

const mk = (o: Partial<Ipo>): Ipo => ({ id: 1, name: "Acme Ltd", symbol: null, kind: "mainboard", sector: null, status: "upcoming", openDate: "2026-11-03", closeDate: "2026-11-05", listingDate: null, priceLow: null, priceHigh: null, lotSize: null, issueSizeCr: null, listingPrice: null, note: null, link: null, ...o });
const bare = mk({ id: 1, name: "Bare Co", status: "upcoming" });
const rich = mk({ id: 2, name: "Rich Co", status: "open", sector: "Foods", symbol: "RICH", priceLow: 95, priceHigh: 100, lotSize: 150, issueSizeCr: 600, updatedAt: "2026-10-29T10:00:00+00:00", source: "FinEdge",
  details: { exchange: ["NSE", "BSE"], registrar: "Link Intime", leadManagers: ["Axis Capital"], subscription: { qib: 12.5, retail: 3.2, overall: 6.1 }, allotmentDate: "2026-11-06", refundDate: "2026-11-09", freshIssueCr: 400, ofsCr: 200, promoterPrePct: 80, promoterPostPct: 60, objectives: ["Repay borrowings"], docs: { rhp: "https://example.org/rhp.pdf" } } });
const listed = mk({ id: 3, name: "Listed Co", status: "listed", openDate: "2026-10-01", closeDate: "2026-10-05", listingDate: "2026-10-09", priceLow: 90, priceHigh: 100, lotSize: 100, listingPrice: 112.5, source: "FinEdge" });
beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-10-20T12:00:00")); st.data = [bare, rich, listed]; st.gmp = undefined; });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe("helpers", () => {
  it("listing move is arithmetic on the two prices, against the stated issue price when sent", () => {
    expect(listingMove(listed)).toMatchObject({ issue: 100, listing: 112.5, rupees: 12.5, pct: 12.5, basis: "upper end of the price band" });
    expect(listingMove({ ...listed, details: { issuePrice: 95 } })?.basis).toBe("issue price");
    expect(listingMove(bare)).toBeNull();
  });
  it("timeline keeps only dates that exist, in order", () => {
    expect(timeline(rich).map((s) => s.key)).toEqual(["open", "close", "allot", "refund"]);
    expect(timeline(bare).map((s) => s.key)).toEqual(["open", "close"]);
  });
});

// Task #716 (the team's IPO dashboard pack) replaced the compact layout of task #307: cards, tabs, the Listed table and the details panel are now
// tested in ipoDashboard/dashboard716.test.tsx. What stays here is what this file always covered, on the new page: the details panel's facts and
// the listing-day arithmetic, no advice wording, the GMP record (now under the Listed tab) and ?open=<id>.
describe("IpoPage on the IPO dashboard (task #716; the compact layout of task #307 before it)", () => {
  it("details panel with every optional fact the API sends", () => {
    render(<IpoPage />, { wrapper: MemoryRouter });
    fireEvent.click(screen.getByRole("button", { name: "Open Rich Co IPO details" }));
    const dr = screen.getByRole("dialog");
    for (const t of ["Link Intime", "Axis Capital", "Qualified institutional buyers", "12.50x", "Fresh issue", "Offer for sale", "Promoter holding before", "Repay borrowings", "Allotment", "Refunds", "NSE, BSE"]) expect(within(dr).getAllByText(new RegExp(t)).length).toBeGreaterThan(0);
    expect(dr.textContent).toContain("150 shares (one lot) × ₹100 (upper end of the price band) = ₹15,000");
    expect(within(dr).getByRole("link", { name: /Red herring prospectus/ }).getAttribute("href")).toBe("https://example.org/rhp.pdf");
    expect(within(dr).queryByText("Listing-day performance")).toBeNull();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
  });
  it("details panel without optional fields: the pack's blanks, each with its reason (the pack shows Not stated / Not announced where the page before hid the row)", () => {
    render(<MemoryRouter initialEntries={["/ipo?tab=upcoming"]}><IpoPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Open Bare Co IPO details" }));
    const dr = screen.getByRole("dialog");
    for (const t of ["Issue breakdown", "Lead managers", "Documents", "Lot calculator"]) expect(within(dr).queryByText(t)).toBeNull();
    expect(dr.textContent).toContain("The lot size has not been announced yet, so the minimum amount is not known.");
    expect(dr.textContent).toContain("Allotment, refund and credit dates have not been sent by the data provider yet.");
    expect(dr.textContent).toContain("have not been sent by the data provider for this issue yet");
    expect(within(dr).getByText("Key dates")).toBeTruthy();
  });
  it("a listed issue shows the listing price against the issue price with both figures", () => {
    render(<MemoryRouter initialEntries={["/ipo?tab=listed"]}><IpoPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Listed Co: details" }));
    const dr = screen.getByRole("dialog");
    expect(within(dr).getByText("Listing-day performance")).toBeTruthy();
    expect(dr.textContent).toContain("+12.5%");
    expect(dr.textContent).toContain("Listing price ₹112.50 compared with the upper end of the price band ₹100: +₹12.50 per share.");
    expect(dr.textContent).toContain("Listing price compared with the issue price; not a return on any investment.");
  });
  it("uses no advice wording", () => {
    render(<MemoryRouter initialEntries={["/ipo?tab=listed"]}><IpoPage /></MemoryRouter>);
    fireEvent.click(screen.getByRole("button", { name: "Listed Co: details" }));
    expect(document.body.textContent).not.toMatch(/\b(buy|sell|subscribe now|apply now|good listing|recommend)\b/i);
  });
});

// "What GMP said vs what actually listed": the record behind it is InvestorGain's (backend finlit/ipogmp.py); the section works out ranges and categories.
const pt = (name: string, gmpPct: number, listingPct: number, extra = {}) => ({ id: name.length, name, symbol: null, board: "mainboard", issuePrice: 100, gmp: gmpPct,
  gmpPct, listingPrice: 100 + listingPct, listingPct, listingDate: "2026-11-03", subscription: 10, issueSizeCr: 200, verdict: "band", url: "https://www.investorgain.com/gmp/" + name + "/1/", ...extra });
const GMP = { board: "all", source: { name: "InvestorGain", url: "https://www.investorgain.com/" }, updatedAt: null, note: "",
  items: [pt("bls", 46, 65.33), pt("sfc", 4.7, 7.61), pt("far", 300, 20), pt("zed", 0, -2), pt("capd", 110, 90, { board: "sme" }), pt("ring", 40, 90.2, { board: "sme" })],
  summary: { count: 6, beat: 2, short: 1, band: 2, bandPts: 5, directionRight: 3, medianGap: 19.3, fit: { slope: 1.03, intercept: 2 } } };
const gmpSec = () => document.querySelector("#p4-gmp") as HTMLDetailsElement;
const listedPage = () => render(<MemoryRouter initialEntries={["/ipo?tab=listed"]}><IpoPage /></MemoryRouter>);
// jsdom does not open a <details> on a click of its summary; the browser does, then fires "toggle" (which the section listens to)
const openGmp = () => { act(() => { const d = gmpSec(); fireEvent.click(d.querySelector("summary")!); d.open = true; d.dispatchEvent(new Event("toggle")); }); };

describe("What GMP said vs what actually listed (task #307; under the Listed tab since task #716)", () => {
  it("is closed until opened, under the Listed table, with its one-line summary", () => {
    st.gmp = GMP;
    listedPage();
    expect(document.querySelector(".ipd-tw")!.compareDocumentPosition(gmpSec()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(gmpSec().open).toBe(false);
    expect(gmpSec().querySelector(".dw-accs")!.textContent).toBe("Of 6 issues, 2 (33%) listed within 5 points of what the GMP said, 2 higher and 1 lower. 1 SME issue with a GMP above 85% opened at the +90% cap. The typical gap was 19.7 points.");
    expect(gmpSec().querySelector(".p4-gr")).toBeNull();
    openGmp();
    expect(gmpSec().open).toBe(true);
    expect(within(gmpSec()).getByRole("link", { name: "InvestorGain" }).getAttribute("href")).toBe("https://www.investorgain.com/");
    expect(gmpSec().textContent).toMatch(/unofficial/); expect(gmpSec().textContent).toContain("Describes the past; not a forecast or advice.");
  });
  it("By GMP range (default): a row per range with its 100% bar, within 5 pts, median gap, 'See the N →' (opening the second view); few ranges marked; current issues under their range", () => {
    st.gmp = GMP; st.data = [bare, { ...rich, details: { ...rich.details, gmp: { rupees: 30, pct: 30, source: "InvestorGain" } } }, listed];
    listedPage(); openGmp();
    const rows = [...gmpSec().querySelectorAll(".p4-grr")];
    expect(rows.map((r) => r.querySelector(".p4-grl b")!.textContent)).toEqual(["Below 0%", "0%", "0–10%", "10–25%", "25–50%", "50–90%", "90% and above"]);
    const r25 = gmpSec().querySelector('.p4-grr[data-grow="r25"]')!;
    expect(r25.classList.contains("thin")).toBe(true); expect(r25.textContent).toContain("2 issues · Few");
    expect(r25.textContent).toContain("Current issues at this GMP: Rich Co +30.0%");
    expect(r25.querySelector(".p4-grw")!.textContent).toBe("0%within 5 pts");
    expect(gmpSec().querySelector('.p4-grr[data-grow="r90"] .s-cap')).toBeTruthy();
    fireEvent.click(within(r25 as HTMLElement).getByRole("button", { name: "See the 2 →" }));
    expect(screen.getByRole("button", { name: /^Every IPO since 2020/ }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getAllByRole("button", { name: /^Remove filter/ }).map((b) => b.textContent)).toEqual(["Status: Listed", "GMP said: 25–50%"]);
  });
  it("Table: Issue · Listed · GMP said · Listed vs issue · Gap (pts) · Subscribed · Result; the cap and the ring", () => {
    st.gmp = GMP;
    listedPage(); openGmp();
    fireEvent.click(within(gmpSec()).getByRole("button", { name: "Table" }));
    expect([...gmpSec().querySelectorAll("thead th")].map((t) => t.textContent)).toEqual(["Issue", "Listed", "GMP said", "Listed vs issue", "Gap", "Subscribed", "Result", "Offer document"]);
    const row = (n: string) => within(gmpSec()).getAllByRole("row").find((r) => r.textContent!.startsWith(n))!;
    expect(row("bls").textContent).toContain("+19.3 pts"); expect(row("bls").textContent).toContain("Listed higher");
    expect(row("capd").textContent).toContain("Opened at the +90% cap");
    expect(row("ring").textContent).toContain("Listed higher"); expect(row("ring").textContent).toContain("opened at the +90% cap");
  });
  it("Every issue: zoomed to most issues, the ±5-point band, no fit line, the SME cap line, hollow dots outside the zoom, the tip with the result and the gap", () => {
    st.gmp = GMP;
    listedPage(); openGmp();
    fireEvent.click(within(gmpSec()).getByRole("button", { name: "Every issue" }));
    expect(within(gmpSec()).getByRole("button", { name: "Most issues (GMP up to 50%)" }).getAttribute("aria-pressed")).toBe("true");
    expect(gmpSec().querySelector(".g-band")).toBeTruthy(); expect(gmpSec().querySelector(".g-fit")).toBeNull(); expect(gmpSec().querySelector(".g-capl")).toBeTruthy();
    expect(gmpSec().textContent).toContain("2 issues lie outside this view, drawn hollow at the edge");
    const dots = [...gmpSec().querySelectorAll(".g-dots circle")];
    expect(dots).toHaveLength(6);
    expect(dots.filter((c) => c.getAttribute("fill") === "none")).toHaveLength(2);
    expect(dots.find((c) => /^ring/.test(c.getAttribute("aria-label")!))!.getAttribute("stroke")).toBe("var(--gv-cap)");
    fireEvent.mouseEnter(dots.find((c) => /^sfc/.test(c.getAttribute("aria-label")!))!);
    expect(gmpSec().querySelector("#p4-gtip")!.textContent).toContain("Within 5 points · +2.9 pts");
    fireEvent.click(within(gmpSec().querySelector(".p4-gzr")! as HTMLElement).getByRole("button", { name: "All" }));
    expect(gmpSec().textContent).toContain("1 issue lies outside this view");               // a GMP of 300% is beyond even "All" (up to 150%)
  });
  it("filters: every option shows its count; chips with Clear these; the page's Type sets the section's Board", () => {
    st.gmp = GMP;
    listedPage(); openGmp();
    fireEvent.click(within(gmpSec()).getByRole("button", { name: /^Subscription/ }));
    expect([...screen.getByRole("dialog", { name: "Times subscribed" }).querySelectorAll(".dbx-opt")].map((o) => o.textContent)).toEqual(["Any subscription6", "Under 10x0", "10x – 50x6", "50x – 100x0", "Above 100x0"]);
    fireEvent.click(screen.getByRole("option", { name: /10x – 50x/ }));
    expect(gmpSec().querySelector(".p4-gch")!.textContent).toBe("10x – 50xClear these");
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "sme" } });
    expect(within(gmpSec().querySelector(".p4-gf .seg")! as HTMLElement).getByRole("button", { name: "SME" }).getAttribute("aria-pressed")).toBe("true");
    expect(gmpSec().querySelector(".ipo-gmp-lead")!.textContent).toContain("Of 2 issues");
  });
  it("the details' 'How close GMP came for past listings →' opens the section under Listed on By GMP range, sets the issue's board and highlights its range", () => {
    st.gmp = GMP; st.data = [{ ...rich, kind: "sme", details: { ...rich.details, gmp: { rupees: 30, pct: 30, source: "InvestorGain" } } }, listed];
    render(<IpoPage />, { wrapper: MemoryRouter });
    fireEvent.click(screen.getByRole("button", { name: "Open Rich Co IPO details" }));
    act(() => { fireEvent.click(screen.getByRole("button", { name: "How close GMP came for past listings →" })); });
    expect(screen.queryByRole("dialog", { name: "Rich Co" })).toBeNull();
    expect(screen.getByRole("tab", { name: /^Listed/ }).getAttribute("aria-selected")).toBe("true");
    expect(gmpSec().open).toBe(true);
    expect(within(gmpSec()).getByRole("button", { name: "By GMP range" }).getAttribute("aria-pressed")).toBe("true");
    expect(within(gmpSec().querySelector(".p4-gf .seg")! as HTMLElement).getByRole("button", { name: "SME" }).getAttribute("aria-pressed")).toBe("true");
    expect(gmpSec().querySelector(".p4-grr.hl")!.getAttribute("data-grow")).toBe("r25");
  });
  it("says so when there is no record yet", () => {
    st.gmp = { ...GMP, items: [], summary: { ...GMP.summary, count: 0 } };
    listedPage(); openGmp();
    expect(screen.getByText(/No listed issues with a GMP on record yet\./)).toBeTruthy();
  });
});

// Task #631 IP1 (UI/UX audit, 9 Dec 2026: "IPO cards on the Markets page open pages that say 'This IPO is not in our records'"): an IPO with no report
// yet is linked as /ipo?open=<id> (Markets cards, the calendar feed); its Details open at once, and the parameter goes.
describe("task #631: /ipo?open=<id> opens that IPO's Details", () => {
  it("opens the drawer for the IPO named in the link", () => {
    render(<MemoryRouter initialEntries={["/ipo?open=2"]}><IpoPage /></MemoryRouter>);
    const dr = screen.getByRole("dialog");
    expect(dr.textContent).toContain("Rich Co");
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();                  // closed, and not opened again (the parameter is gone)
  });
  it("an IPO that is not in the list leaves the page as it was, with no drawer and no error", () => {
    render(<MemoryRouter initialEntries={["/ipo?open=999"]}><IpoPage /></MemoryRouter>);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Open Rich Co IPO details" })).toBeTruthy();
  });
});

