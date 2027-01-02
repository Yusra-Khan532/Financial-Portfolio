// @vitest-environment jsdom
// Task #660 (F3): long pages open short on a phone; nothing is removed from the page, and every hiding rule is inside the phone's width.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { mountSipPulse } from "../../sippulse/engine";
import SIP from "../../sippulse/fixture550.json";
import { FOLD_ROWS, FoldList, FoldSection, useFold } from "./Fold";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.location.hash = ""; });
const css = readFileSync(resolve(process.cwd(), "src/styles/fold660.css"), "utf8");
const rows = (n: number) => Array.from({ length: n }, (_, i) => <li key={i}>Row {i + 1}</li>);

describe("a list", () => {
  it("shows 8 rows and says how many more there are; the folded ones stay in the page; the button opens and closes it", () => {
    render(<FoldList total={50}>{rows(50)}</FoldList>);
    const ul = screen.getByRole("list"); expect(ul.children).toHaveLength(50); expect(ul.className).toBe("fold660");
    fireEvent.click(screen.getByRole("button", { name: "Show 42 more" })); expect(ul.className).toBe("");
    fireEvent.click(screen.getByRole("button", { name: "Show 8 again" })); expect(ul.className).toBe("fold660");
  });
  it("8 rows or fewer have no button, and a search shows every match", () => {
    render(<FoldList total={FOLD_ROWS}>{rows(8)}</FoldList>); expect(screen.queryByRole("button")).toBeNull(); cleanup();
    const T = () => { const f = useFold(30, "", true); return <ul className={f.cls}>{f.more}</ul>; };
    render(<T />); expect(screen.queryByRole("button")).toBeNull(); expect(screen.getByRole("list").className).toBe("");
  });
  it("only a phone hides anything", () => {
    const phone = css.slice(css.indexOf("@media (max-width: 720px)")); expect(css.slice(0, css.indexOf("@media"))).not.toContain(".fold660 >");
    expect(phone).toContain(`.fold660 > :nth-child(n + ${FOLD_ROWS + 1}) { display: none; }`); expect(css).toMatch(/\.fsec660, \.fsec660-b \{ display: contents; \}/);
  });
});

describe("a section", () => {
  it("is one line with its figure; a tap opens it; its content is in the page all along", () => {
    render(<FoldSection title="Year by year" line="3 estimated years"><p>The table</p></FoldSection>);
    const b = screen.getByRole("button", { name: /Year by year/ }); expect(b.textContent).toContain("3 estimated years"); expect(b.getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByText("The table")).toBeTruthy(); fireEvent.click(b); expect(b.getAttribute("aria-expanded")).toBe("true");
  });
  it("a link to something inside opens it", () => {
    Element.prototype.scrollIntoView = () => {}; window.location.hash = "#deep";
    render(<FoldSection title="A" line="b"><p id="deep">x</p></FoldSection>); expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("true");
  });
});

describe("SIP Pulse", () => {
  const phone = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on && q.includes("max-width: 720px"), media: q, addEventListener() {}, removeEventListener() {} }));
  const mount = () => { const h = document.createElement("div"); document.body.append(h); return { h, page: mountSipPulse(h, SIP as never, { tour: false }) }; };
  beforeEach(() => { window.scrollTo = () => {}; });
  it("on a phone sections 2 to 5 are closed lines, the Overview stays open, and the bar at the top opens a part", () => {
    phone(true); const { h, page } = mount();
    const f = () => [...h.querySelectorAll<HTMLButtonElement>(".spl-fo")]; expect(f().map((b) => b.dataset.v)).toEqual(["spl-health", "spl-moved", "spl-sectors", "spl-means"]);
    expect(f().every((b) => b.getAttribute("aria-expanded") === "false")).toBe(true); expect(h.querySelector("#spl-moved-body #spl-c-db, #spl-moved-body .spl-card")).toBeTruthy();
    fireEvent.click(f()[1]); expect(f()[1].getAttribute("aria-expanded")).toBe("true"); expect(h.querySelector<HTMLElement>("#spl-moved-body")!.hidden).toBe(false);
    fireEvent.click(h.querySelector('.spl-snav a[data-nav="spl-means"]')!); expect(f()[3].getAttribute("aria-expanded")).toBe("true");
    page.destroy(); h.remove();
  });
  it("the tour opens the sections it walks through and folds them again when it ends; one the reader opened stays", () => {
    const states = (h: HTMLElement) => [...h.querySelectorAll(".spl-fo")].map((b) => b.getAttribute("aria-expanded")).join(), press = (h: HTMLElement, q: string) => fireEvent.click(h.querySelector(q)!);
    phone(true); const { h, page } = mount();
    page.startTour(); expect(states(h)).toBe("true,true,true,true"); press(h, '[data-tour="skip"]'); expect(states(h)).toBe("false,false,false,false");
    press(h, '.spl-fo[data-v="spl-moved"]'); page.startTour(); press(h, '[data-tour="skip"]'); expect(states(h)).toBe("false,true,false,false");
    page.startTour(); for (let i = 0; i < 4; i++) press(h, '[data-tour="next"]');                                  // step 5 stands in SIP health
    press(h, ".spl-px"); expect(states(h)).toBe("true,true,false,false");
    page.startTour(); press(h, '.spl-snav a[data-nav="spl-means"]'); press(h, '[data-tour="skip"]'); expect(states(h)).toBe("true,true,false,true");
    page.destroy(); h.remove();
  });
  it("a computer shows every section as before", () => { phone(false); const { h, page } = mount(); expect(h.querySelectorAll(".spl-fo, .spl-fb")).toHaveLength(0); page.destroy(); h.remove(); });
});
