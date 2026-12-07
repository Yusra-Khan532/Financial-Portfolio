// @vitest-environment jsdom
// Task #586 (team, 7 Dec 2026, /sip-pulse, SIP health: "give this a drop down box", the box "SIP figures: not shown, and why"). Before, the note was a
// <section> always open across the full width (three lines, five tags and a link above the charts). Now it is a drop-down like the page's own "Full
// sector table": closed at first, its title, warning mark and the count of blank figures in view, the reason, the list and AMFI's link one click away.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { mountSipPulse, type SipPulseData } from "./engine.js";
import fixture from "./fixture550.json";

const data = fixture as unknown as SipPulseData;
let host: HTMLDivElement | null = null;
let page: { destroy: () => void } | null = null;
const mount = (d: SipPulseData = data) => { host = document.createElement("div"); document.body.appendChild(host); page = mountSipPulse(host, d, { tour: false }); return host; };
afterEach(() => { page?.destroy(); host?.remove(); page = null; host = null; });

describe("task #586: the SIP note is a drop-down box", () => {
  it("is a <details>, closed at first, with the title, the mark, the count and the chevron in its summary (the bug: an open <section>)", () => {
    const d = mount().querySelector("#spl-c-sipna")!;
    expect(d.tagName).toBe("DETAILS");
    expect((d as HTMLDetailsElement).open).toBe(false);
    const s = d.querySelector(":scope > summary")!;
    expect(s.querySelector("b")!.textContent).toBe("SIP figures: not shown, and why");
    expect(s.querySelector(".spl-ico.spl-i-warn")).toBeTruthy();
    expect(s.querySelector(".spl-na-n")!.textContent).toBe(`${(data.flows as { sip: { measures: string[] }; sourcePage: string }).sip.measures.length} figures left blank`);
    expect(s.querySelector(".spl-chev")!.getAttribute("aria-hidden")).toBe("true");
    expect(d.classList.contains("spl-card") && d.classList.contains("spl-span2")).toBe(true);   // same card, same width in the grid
  });

  it("opening it shows every word it had: AMFI's reason, the five blank figures and the link to AMFI's monthly data", () => {
    const d = mount().querySelector<HTMLDetailsElement>("#spl-c-sipna")!;
    const body = d.querySelector(":scope > .spl-na-body")!;
    expect(body.textContent).toContain("AMFI publishes SIP figures");
    expect([...body.querySelectorAll(".spl-na-list li")].map((x) => x.textContent)).toEqual((data.flows as { sip: { measures: string[] }; sourcePage: string }).sip.measures);
    expect(body.querySelector("a.spl-link")!.getAttribute("href")).toBe((data.flows as { sip: { measures: string[] }; sourcePage: string }).sourcePage);
    expect(body.textContent).toContain("Until then this part uses what AMFI's data file holds");
    (d.querySelector("summary") as HTMLElement).click();
    expect(d.open).toBe(true);
  });

  it("the CSS: the summary is one row with no browser marker, the chevron turns, a phone gets a 44 px target", () => {
    const css = readFileSync(resolve(__dirname, "sippulse.css"), "utf8");
    expect(css).toMatch(/details\.spl-na-dd > summary \{ display: flex;[^}]*cursor: pointer; list-style: none; \}/);
    expect(css).toMatch(/details\.spl-na-dd > summary::-webkit-details-marker \{ display: none; \}/);
    expect(css).toMatch(/details\[open\] > summary \.spl-chev \{ transform: rotate\(225deg\); \}/);
    expect(css).toMatch(/@media \(max-width: 720px\) \{ details\.spl-na-dd > summary \{ min-height: 44px;/);
  });
});
