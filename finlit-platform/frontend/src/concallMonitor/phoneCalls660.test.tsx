// @vitest-environment jsdom
// Task #660 (P11): the calls as a plain list on a phone; the cards stay on a computer.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Call } from "../lib/concalls";
import { toDeckCall } from "./calls";
import { DeckWall } from "./DeckWall";
import { callLine } from "./PhoneCalls";

const C = (o: Partial<Call>): Call => ({ id: "1", symbol: "MATANGI", name: "Matangi Rubber", date: "2026-12-29", time: "15:00", timeLabel: "3:00 pm", dateNote: null, timeNote: null, kind: "Investor call", quarter: "Q2 FY27",
  upcoming: false, schedule: null, listen: {}, transcript: {}, ppt: {}, summary: {}, ...o });
const wide = (phone: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: phone && q.includes("720"), addEventListener() {}, removeEventListener() {} }));
const show = (c: Call[], onOpen = vi.fn()) => { render(<DeckWall calls={c.map(toDeckCall)} selectedId={null} onOpen={onOpen} onOnlyDay={() => {}} dayFiltered={false} />); return onOpen; };
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

it("gives the day, the time and the quarter, and leaves out what is not known", () => {
  expect(callLine(toDeckCall(C({})))).toBe("Tue, 29 Dec · 3:00 pm · Q2 FY27");
  expect(callLine(toDeckCall(C({ timeLabel: null, quarter: null })))).toBe("Tue, 29 Dec");
});

it("on a phone, has a button only for what can be opened", () => {
  wide(true);
  const doc = { link: "https://nsearchives.nseindia.com/d.pdf", title: null, filed: "2026-12-29", pages: 9 };
  const onOpen = show([C({ ppt: { doc }, summary: { link: doc.link }, listen: { audio: "https://example.com/a.mp3" } }), C({ id: "2", name: "Fractal Analytics" })]);
  expect(screen.getByRole("link", { name: /Investor presentation of Matangi/ }).getAttribute("href")).toBe(doc.link);
  expect(screen.getByRole("link", { name: /Recording of the Matangi/ })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /AI summary of the Matangi/ }));
  expect(onOpen).toHaveBeenCalledWith("1", expect.anything());
  expect(screen.queryByRole("link", { name: /Fractal/ })).toBeNull();
  expect(document.body.textContent).toContain("Nothing to open yet");
  expect(document.querySelector(".cdw-card")).toBeNull();
});

it("on a computer the cards stay", () => {
  wide(false);
  show([C({})]);
  expect(document.querySelector(".cdw-card")).toBeTruthy();
  expect(document.querySelector(".pl660")).toBeNull();
});
