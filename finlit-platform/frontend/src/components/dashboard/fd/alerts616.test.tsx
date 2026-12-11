// @vitest-environment jsdom
// Task #616 (pack 03): Alerts. README: folds away, header "N new" and Hide/Show; opens by itself only on a new alert since the last look, otherwise folded
// to one line; Triggered (with date chips; "None set by you yet") and "N of your 30 industries changed state" (from → to, share of your shares) with a
// link to Sector Pulse; Automatic N, Set by you N, Create an alert; phone switch Triggered · Your industries.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Notice } from "../../../lib/alerts";
import { badge, counts, fired, isNew, tagOf, whenWord } from "../../../lib/fdAlerts";
import { FD_OWN, normaliseFdLayout, fdPreset } from "../../../lib/fdLayout";
import type { YourGroup } from "../../../lib/yourSectors";
import type { GroupRow } from "../../../lib/sectors";
import { AlertsBody, AlertsFolded, AlertsTools, indsHead, type AlertsData, type Inds } from "./Alerts";

afterEach(cleanup);
const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");
const N = (id: number, o: Partial<Notice>): Notice => ({ id, alertId: null, symbol: null, kind: "alert", title: "", body: "", link: null, push: false, read: false, createdAt: "2026-12-10T05:00:00Z", ...o });
const NOTES = [
  N(1, { symbol: "RELIANCE", title: "Sector rotation: Petroleum Products", body: "Its industry, Petroleum Products, moved from Ahead and gaining to Ahead but slowing.", link: "/sectors/rotation", createdAt: "2026-11-20T10:00:00Z", read: true }),
  N(2, { symbol: "RELIANCE", title: "RELIANCE: profit grew much faster than revenue", body: "Profit grew much faster than revenue in the September quarter.", link: "/stocks/RELIANCE#quarter", createdAt: "2026-12-09T04:00:00Z" }),
  N(3, { alertId: "a1", symbol: "TCS", title: "TCS crossed ₹3,000", body: "TCS closed at ₹3,012, above your line of ₹3,000.", link: "/stocks/TCS", createdAt: "2026-12-11T04:00:00Z" }),
  N(4, { kind: "screen", title: "Your screen changed" }),
];
const row = (slug: string, name: string) => ({ slug, name, state_code: "neutral" } as unknown as GroupRow);
const G = (slug: string, name: string, was: YourGroup["was"], key: YourGroup["key"], value: number): YourGroup => ({ row: row(slug, name), was, key, shares: [], value });
const INDS: Inds = { state: "ok", n: 30, total: 1000, week: "2026-12-04", changed: [G("auto-components", "Auto Components", "bouncing", "sold_off", 48), G("finance", "Finance", "crash", "losing", 32),
  G("healthcare-services", "Healthcare Services", "crash", "rising", 32), G("capital-markets", "Capital Markets", "rising", "sold_off", 25), G("banks", "Banks", "rising", "losing", 20)] };
const list = fired(NOTES);
const DATA: AlertsData = { list, nNew: 2, own: 0, ready: true, inds: INDS };

describe("the alerts' words (lib/fdAlerts)", () => {
  it("tells FinLit's automatic alerts from the member's own, by kind", () => {
    expect(list.map((f) => [f.tag, f.auto])).toEqual([["Your alert", false], ["Results", true], ["Sector Rotation", true]]);
    expect(tagOf({ alertId: null, title: "Bulk deal in INFY", link: null })).toBe("Deals");
    expect(counts(list)).toEqual({ auto: 2, mine: 1 });
  });
  it("counts as new what came after the last look, or the unread ones when there was no look", () => {
    expect(list.filter((f) => isNew(f, "2026-12-08T00:00:00Z")).map((f) => f.id)).toEqual([3, 2]);
    expect(list.filter((f) => isNew(f, null)).map((f) => f.id)).toEqual([3, 2]);
    expect(badge(2)).toBe("2 new");
    expect(badge(0)).toBe("0 new");
  });
  it("dates each alert plainly (India time)", () => {
    const now = new Date("2026-12-11T09:00:00Z");
    expect(whenWord("2026-12-11T04:00:00Z", now)).toBe("Today");
    expect(whenWord("2026-12-10T04:00:00Z", now)).toBe("Yesterday");
    expect(whenWord("2026-12-09T04:00:00Z", now)).toBe("2 days ago");
    expect(whenWord("2026-11-20T10:00:00Z", now)).toBe("20 Nov");
  });
  it("heads the industries column with how many of the member's industries changed, and the week", () => {
    expect(indsHead(INDS)).toBe("5 of your 30 industries changed state · week to 4 Dec");
  });
});

describe("Alerts (README, qa)", () => {
  const tools = (d = DATA, open = true) => { const calls: string[] = []; render(<MemoryRouter><AlertsTools d={d} open={open} onToggle={() => calls.push("t")} menu={<a role="menuitem" href="/alerts">Open alerts</a>} /></MemoryRouter>); return calls; };
  it("the header: N new, Automatic N, Set by you N, Create an alert, Hide", () => {
    const calls = tools();
    expect(screen.getByText("2 new")).toBeTruthy();
    expect(screen.getByText("Automatic").textContent).toBe("Automatic 2");
    expect(screen.getByText("Set by you").textContent).toBe("Set by you 1");
    expect(screen.getByRole("link", { name: "Create an alert" }).getAttribute("href")).toBe("/alerts");
    const hide = screen.getByRole("button", { name: /^Hide/ });
    expect(hide.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(hide);
    expect(calls).toEqual(["t"]);
  });
  it("folded: the one line shows each alert and the industries line, and opens the section", () => {
    let opened = 0;
    render(<MemoryRouter><AlertsFolded d={DATA} onOpen={() => { opened++; }} /></MemoryRouter>);
    const b = screen.getByRole("button");
    expect(b.textContent).toMatch(/Your alertTCS.*ResultsRELIANCE.*Sector RotationRELIANCE.*5\sof your 30 industries changed state/);
    fireEvent.click(b);
    expect(opened).toBe(1);
  });
  it("open: Triggered with tags, companies and date chips, the 'None set by you yet' line and Open alerts", () => {
    render(<MemoryRouter><AlertsBody d={DATA} /></MemoryRouter>);
    const col = document.querySelector('[data-p="fired"]') as HTMLElement;
    const items = [...col.querySelectorAll(".fd-al li")];
    expect(items).toHaveLength(3);
    expect(items[1].textContent).toMatch(/^ResultsRELIANCE.*Profit grew much faster than revenue in the September quarter\.$/);
    expect(items[1].querySelector("a")!.getAttribute("href")).toBe("/stocks/RELIANCE#quarter");
    expect(within(col).getByText(/None set by you yet\. An alert can watch a price, a FinLit Prism score, a results date or a new filing\./)).toBeTruthy();
    expect(within(col).getByRole("link", { name: "Open alerts →" }).getAttribute("href")).toBe("/alerts");
  });
  it("open: the industries that changed state, from → to, with the share of the member's shares, 4 then Show all, and Sector Pulse", () => {
    render(<MemoryRouter><AlertsBody d={DATA} /></MemoryRouter>);
    const col = document.querySelector('[data-p="inds"]') as HTMLElement;
    expect(col.querySelector(".fd-wsh")!.textContent).toBe("5 of your 30 industries changed state · week to 4 Dec");
    let li = [...col.querySelectorAll(".fd-ch li")];
    expect(li).toHaveLength(4);
    expect(li[0].textContent).toBe("Auto Components4.8% of your sharesBouncing back→changed toBelow trend");
    fireEvent.click(within(col).getByRole("button", { name: "Show all 5 ▾" }));
    li = [...col.querySelectorAll(".fd-ch li")];
    expect(li).toHaveLength(5);
    expect(within(col).getByRole("link", { name: "Sector Pulse: your industries →" }).getAttribute("href")).toBe("/sectors");
  });
  it("below Gold the industries column says it comes with Sector Pulse on Gold", () => {
    render(<MemoryRouter><AlertsBody d={{ ...DATA, inds: { ...INDS, state: "locked", changed: [] } }} /></MemoryRouter>);
    expect(screen.getByText(/How your industries moved comes with FinLit Sector Pulse, on the Gold plan\./)).toBeTruthy();
    expect(screen.getByRole("link", { name: "See plans" }).getAttribute("href")).toBe("/plans");
  });
  it("phone: the switch Triggered · Your industries picks the column", () => {
    render(<MemoryRouter><AlertsBody d={DATA} /></MemoryRouter>);
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["Triggered", "Your industries"]);
    fireEvent.click(screen.getByRole("tab", { name: "Your industries" }));
    expect(document.querySelector(".fd-a2")!.getAttribute("data-ph")).toBe("inds");
    expect(read("components/dashboard/fd/fd.css")).toMatch(/\.fd \.fd-a2\[data-ph="fired"\] > \.fd-ac:not\(\[data-p="fired"\]\)/);
  });
  it("opens by itself only on a new alert; otherwise as left; Hide / Show is kept with the account's layout", () => {
    const dash = read("pages/Dashboard.tsx");
    expect(dash).toMatch(/const alOpen = alSet \?\? \(al\.nNew > 0 \|\| L\.alertsOpen\);/);
    expect(dash).toMatch(/setL\(\{ \.\.\.L, alertsOpen: next \}\)/);
    expect(fdPreset("long").alertsOpen).toBe(false);
    expect(normaliseFdLayout({ ...fdPreset("long"), alertsOpen: true }).alertsOpen).toBe(true);
    expect(read("components/dashboard/fd/Alerts.tsx")).toMatch(/useLastVisit\("dash-alerts"\)/);
    expect(FD_OWN.alerts?.has("alerts")).toBe(true);
  });
  it("describes what happened, never advises", () => {
    render(<MemoryRouter><AlertsBody d={DATA} /></MemoryRouter>);
    const text = document.body.textContent!.toLowerCase() + read("components/dashboard/fd/Alerts.tsx").toLowerCase() + read("lib/fdAlerts.ts").toLowerCase();
    expect(text).not.toMatch(/\b(buy|sell|should|recommend|accumulate)\b/);
  });
});
