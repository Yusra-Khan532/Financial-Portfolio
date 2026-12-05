// @vitest-environment jsdom
// Task #333 part D (developer file 30: addition 4, polish 3 and 4, second pass 1 and 8, final 4 and 6): the map's filters and playback, the hover card, and the mood
// chart week by week.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import board from "../../../lib/__fixtures__/pulse-board-6nov.json";
import history from "../../../../public/demo/sector-history.json";
import type { Board } from "../../../lib/sectors";
import type { IndustryMap } from "../../../lib/sectorExtra";
import type { SectorHistory } from "../../../lib/sectorHistory";

const B = board as unknown as Board, H = history as unknown as SectorHistory;
const M: IndustryMap = { words: {} as never, insights: [], rows: B.rows.slice(0, 6).map((r, i) => ({ name: r.name, slug: r.slug, state: (["crash", "bouncing", "sold_off", "sold_off", "losing", "rising"] as const)[i], state_word: "x", rising: 20 + i * 12, below_high: -5 - i * 4, corner: null })) };
const PLAY = { weeks: ["2026-10-23", "2026-10-30", "2026-11-06"], groups: M.rows.map((r, i) => ({ slug: r.slug, name: r.name, rising: [10 + i, 15 + i, r.rising], below_high: [-30, -25, r.below_high], state: ["washout", "washout", "thrust_c"] })) };
vi.mock("../../../lib/api", async (orig) => ({ ...(await orig<typeof import("../../../lib/api")>()), apiGet: vi.fn((url: string) => url.startsWith("/api/sector-playback") ? Promise.resolve(PLAY) : new Promise(() => {})) }));
import { MoodWeeks, SectorMap } from "./PulseMap";
import { TodayMinute } from "./PulseSimple";

afterEach(cleanup);
const wrap = (el: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{el}</MemoryRouter></QueryClientProvider>);
// task #537 (dev pack 47 J6): each dot is a link (a.spx-md) holding a hit area, the ring (yours) and the dot coloured by its state
const dots = () => document.querySelectorAll("svg[data-testid=map-chart] a.spx-md circle.spx-md-d");
const labels = () => document.querySelectorAll("svg[data-testid=map-chart] text.spx-ml");

describe("The map: filters (polish 4, final 6)", () => {
  it("one tick button per state with its count, in a fixed order; Only my industries; Names", () => {
    wrap(<SectorMap m={M} b={B} mine={new Set([M.rows[0].slug])} />);
    const f = screen.getByRole("group", { name: "Show on the map" });
    expect(within(f).getAllByRole("button").map((b) => b.textContent!.replace("✓", ""))).toEqual(["Bouncing back after a deep fall 1", "Bouncing back 1", "Rising together 1", "No clear signal 0", "Losing steam 1", "Below trend 2", "Only my industries", "Names"]);
    expect(f.querySelector(".sx-mapkey")!.textContent).toBe("Ringed dot: in your portfolio");     // task #448 (02 §3 Map): the ring is explained beside the toggles
    expect(screen.getByTestId("map-chart").getAttribute("role")).toBe("group");
    expect(dots()).toHaveLength(6);
    fireEvent.click(within(f).getByRole("button", { name: /Below trend/ }));
    expect(dots()).toHaveLength(4);
    expect(within(f).getByRole("button", { name: /Below trend/ }).getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(within(f).getByRole("button", { name: /Only my industries/ }));
    expect(dots()).toHaveLength(1);
    expect(dots()[0].closest("a")!.querySelector("circle.spx-md-ring.sx-mdot")).toBeTruthy();   // the member's own dot is ringed
    fireEvent.click(within(f).getByRole("button", { name: /Only my industries/ }));
    expect(labels().length).toBeGreaterThan(0);
    fireEvent.click(within(f).getByRole("button", { name: /Names/ }));
    expect(labels()).toHaveLength(0);
  });
});

describe("The map: playback (addition 4)", () => {
  it("opens on the latest close; the slider moves every dot to that week, colours it by its reading then and hides the names", async () => {
    wrap(<SectorMap m={M} b={B} mine={new Set()} />);
    expect(document.querySelector(".sx-mapkey")).toBeNull();                                           // no shares: no ring, no key
    const slider = await screen.findByRole("slider");
    expect((slider as HTMLInputElement).value).toBe("2");
    expect(screen.getByText("6 Nov 2026")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Play" })).toBeTruthy();
    const before = dots()[0].getAttribute("cx");
    fireEvent.change(slider, { target: { value: "0" } });
    expect(screen.getByText("23 Oct 2026")).toBeTruthy();
    expect(dots()[0].getAttribute("cx")).not.toBe(before);
    expect(dots()[0].getAttribute("data-state")).toBe("sold_off");            // Sold off at that close
    expect(dots()[0].getAttribute("class")).toContain("spx-s-W");             // coloured by the stylesheet's state colour
    expect(labels()).toHaveLength(0);
    fireEvent.change(slider, { target: { value: "2" } });
    expect(labels().length).toBeGreaterThan(0);
  });
  it("Play runs through the weeks and stops at the latest", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    wrap(<SectorMap m={M} b={B} mine={new Set()} />);
    await waitFor(() => expect(screen.getByRole("slider")).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Play" }));
    expect(screen.getByRole("button", { name: "Pause" })).toBeTruthy();
    await act(async () => { vi.advanceTimersByTime(15_000); });
    expect((screen.getByRole("slider") as HTMLInputElement).value).toBe("2");
    expect(screen.getByRole("button", { name: "Play" })).toBeTruthy();
    vi.useRealTimers();
  });
});

describe("Today's bars answer on hover (task #537, K9; the squares they replace had the hover card of second pass 1)", () => {
  it("pointing at a part of This week names the state, its count and change on last week, its groups and the member's share; the other parts dim; leaving closes it", () => {
    const r0 = B.rows[0];
    wrap(<TodayMinute b={B} h={H} yours={new Map([[r0.slug, 28]])} />);
    const now = document.querySelectorAll(".spx-wk-b")[1] as HTMLElement;   // Last week, then This week
    const part = [...now.querySelectorAll<HTMLElement>("i")].find((i) => i.getAttribute("aria-label")!.length > 0)!;
    fireEvent.mouseEnter(part);
    const card = screen.getByRole("tooltip");
    expect(card.textContent).toMatch(/^This week · /);
    expect(card.textContent).toMatch(/\d+ (groups?|industr(y|ies)) /);
    expect(part.classList.contains("is-hl")).toBe(true);
    expect(now.classList.contains("spx-hov")).toBe(true);
    const own = [...now.querySelectorAll<HTMLElement>("i")].find((i) => { fireEvent.mouseEnter(i); return /Yours: /.test(screen.getByRole("tooltip").textContent!); });
    expect(own).toBeTruthy();
    expect(screen.getByRole("tooltip").textContent).toContain("28%");
    fireEvent.mouseLeave(own!);
    expect(screen.queryByRole("tooltip")).toBeNull();
    expect(now.classList.contains("spx-hov")).toBe(false);
  });
  it("each of the last 8 weeks answers on focus too, with its turning-up and not-rising groups", () => {
    wrap(<TodayMinute b={B} h={H} />);
    const weeks = document.querySelectorAll<HTMLElement>(".spx-mm2-w");
    expect(weeks.length).toBe(Math.min(8, H.week_ends!.length));
    expect(weeks[weeks.length - 1].classList.contains("is-now")).toBe(true);
    fireEvent.focus(weeks[0]);
    const card = screen.getByRole("tooltip");
    expect(card.textContent).toMatch(/^Week to \d+ \w+Turning up: \d+.*Not rising: \d+/);
    expect(weeks[0].getAttribute("tabindex")).toBe("0");
    fireEvent.blur(weeks[0]);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });
});

describe("The market's mood, week by week (task #448, 02 §3 Over time: one chart, one slider)", () => {
  it("a lead from the latest and four-weeks-ago closes; one column per weekly close as a single slider; the readout follows the picked week", () => {
    wrap(<MoodWeeks h={H} />);
    expect(screen.getByRole("heading", { level: 2 }).textContent).toMatch(/^The market's mood, week by week/);
    const ends = H.week_ends!, n = ends.length;
    const at = (j: number, ks: string[]) => H.groups.filter((g) => g.states[ends[j]] && ks.includes(g.states[ends[j]] as string)).length;
    const up = at(n - 1, ["rising", "bouncing", "crash"]), down = at(n - 1, ["losing", "sold_off"]);
    // task #537 (dev pack 47 H3): the lead is one bold line; the counts behind it join the title's i
    expect(document.querySelector(".sx-yr-lead")!.textContent).toBe(up < down ? "More industries are below trend than rising." : up > down ? "More industries are rising than below trend." : "As many industries are rising as below trend.");
    fireEvent.click(screen.getByRole("button", { name: /^About/ }));
    expect(document.body.textContent).toContain(`This week ${up} ${up === 1 ? "is" : "are"} turning up (rising or bouncing back) and ${down} ${down === 1 ? "is" : "are"} not rising (losing steam or below trend); four weeks ago it was ${at(n - 5, ["rising", "bouncing", "crash"])} and ${at(n - 5, ["losing", "sold_off"])}.`);
    // the key names the six states in the page's colours, grouped above and below the line; No clear signal is not drawn
    expect([...document.querySelectorAll(".spx-mood-key li")].map((l) => l.textContent)).toEqual(["Above the line, its stocks turning up", "Bouncing back after a deep fall", "Bouncing back", "Rising together", "Below the line, not rising", "Losing steam", "Below trend", "No clear signal: not drawn"]);
    expect(document.querySelectorAll(".spx-mood-col")).toHaveLength(n);
    expect(document.querySelectorAll(".spx-mood-col.is-now")).toHaveLength(1);
    const slider = screen.getByRole("slider", { name: "The market's mood, week by week: choose a week" });
    expect(slider.getAttribute("aria-valuenow")).toBe(String(n - 1));                 // opens on the latest week
    expect(screen.queryAllByRole("button").filter((b) => b.closest(".spx-mood-box"))).toHaveLength(0);   // the weeks are not separate buttons
    fireEvent.keyDown(slider, { key: "ArrowLeft" });
    expect(slider.getAttribute("aria-valuenow")).toBe(String(n - 2));
    expect(slider.getAttribute("aria-valuetext")).toMatch(/^\d+ [A-Z][a-z]{2}: \d+ [a-z ]+(, \d+ [a-z ]+)*$/);
    expect(screen.getByRole("tooltip").textContent).toMatch(/^Week to \d+ [A-Z][a-z]{2}/);   // the card for the picked week
    fireEvent.keyDown(slider, { key: "Home" });
    expect(slider.getAttribute("aria-valuenow")).toBe("0");
    expect(document.querySelector(".spx-mood-read")!.textContent).toMatch(/^\d+ [A-Z][a-z]{2} · \d+ [a-z ]+( · \d+ [a-z ]+)*$/);
    expect(document.body.textContent).not.toMatch(/\b19 sectors\b/);
  });
});

import { Standouts } from "./PulseSimple";
describe("Standout stocks: All · Strong · Early · In my industries (polish 7)", () => {
  it("each filter shows every matching row, with its count", () => {
    const flag = (symbol: string, group_slug: string, strong: boolean) => ({ symbol, name: symbol + " Ltd", group: group_slug, group_slug, tier: strong ? "full" : "early", tier_code: strong ? 2 : 1, sessions_ago: 0, new_today: true });
    const flags = Array.from({ length: 12 }, (_, i) => flag("S" + i, i < 3 ? B.rows[0].slug : B.rows[1].slug, i % 2 === 0));
    wrap(<Standouts b={{ ...B, leader_flags: flags } as unknown as Board} mine={new Set([B.rows[0].slug])} />);
    const show = screen.getByRole("group", { name: "Show" });
    expect(within(show).getAllByRole("button").map((x) => x.textContent)).toEqual(["All 12", "Strong 6", "Early 6", "In my industries 3"]);
    const rows = () => document.querySelectorAll(".sp-stand tbody tr").length;
    expect(rows()).toBe(8);
    fireEvent.click(within(show).getByRole("button", { name: /Strong/ })); expect(rows()).toBe(6);
    fireEvent.click(within(show).getByRole("button", { name: /In my industries/ })); expect(rows()).toBe(3);
  });
});
