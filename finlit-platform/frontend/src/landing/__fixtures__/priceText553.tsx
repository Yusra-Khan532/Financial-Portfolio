// Task #553: every piece of the landing page and /plans that carries a paid plan's price or a note about prices, read off the drawn page. Used by
// golive553.test.tsx to hold "with SHOW_PRICES true, today's prices and notes come back unchanged" against prices553-before.json, which the same
// reader made from the code as it was before task #553 (main at 79e481e, with its pricesLive: true, as pages/Home.tsx and pages/Plans.tsx passed it).
// Tool counts are read as "N of M" (task #553 adds a tool, so they move by one on purpose) and the plans by name, not by their place on the page.
import { act, cleanup, render } from "@testing-library/react";
import type { ComponentType, ReactNode } from "react";

type Init = (opts: Record<string, unknown>) => () => void;
const noop = { navigate: () => {}, searchIndex: async () => ({ rows: [] }), quote: async () => null };
const setWidth = (w: number) => Object.defineProperty(window, "innerWidth", { configurable: true, writable: true, value: w });
const counts = (s: string) => s.replace(/\d+ of \d+/g, "N of M");

function draw(init: Init, node: ReactNode, opts: Record<string, unknown>, width: number) {
  setWidth(width);
  const { container } = render(<main>{node}</main>);
  let stop = () => {};
  act(() => { stop = init({ ...noop, ...opts }); });
  return { container, stop: () => { stop(); cleanup(); } };
}

/** `extra` is added to every initGoLive call (the code before task #553 needs pricesLive: true to show its prices). */
export function priceText(init: Init, Markup: ComponentType<{ tour: { src: string; poster: string } }>, Compare: ComponentType, extra: Record<string, unknown> = {}) {
  const tour = { src: "/landing/finlit-tour-dark-720p.mp4", poster: "/landing/golive/tour-dark-poster.jpg" };
  const out: Record<string, string> = {};
  const notes = (c: HTMLElement, at: string) => {
    out[`${at} notes summary`] = c.querySelector(".lq-notes summary small")?.textContent ?? "";
    for (const k of ["lq-foot", "lq-room", "lq-n2"]) out[`${at} ${k}`] = c.querySelector(`.lq-notes .${k}`)?.innerHTML ?? "";
  };
  const head = (c: HTMLElement, at: string) => {
    for (const p of c.querySelectorAll(".lq-head .lq-p")) {
      const name = p.querySelector("b")!.textContent!.trim();
      out[`${at} head ${name} price`] = p.querySelector(".lq-pr")!.outerHTML;
      const sub = p.querySelector(".lq-sub");
      if (sub) out[`${at} head ${name} sub`] = sub.outerHTML;
    }
  };
  // the landing page, computer
  let d = draw(init, <Markup tour={tour} />, extra, 1440);
  head(d.container, "landing");
  out["landing lead"] = d.container.querySelector(".lq-ls")?.textContent ?? "";
  act(() => { (d.container.querySelector("[data-cq=groups]") as HTMLElement).click(); });
  out["landing add-ons"] = [...new Set([...d.container.querySelectorAll(".lq-ao2")].map((a) => a.outerHTML))].sort().join("\n");
  notes(d.container, "landing");
  for (const b of d.container.querySelectorAll<HTMLElement>("[data-goplan]")) out[`landing persona ${b.dataset.goplan} price`] = b.querySelector(".lp-go-p em")?.textContent ?? "";
  d.stop();
  // the landing page, phone: each plan's card
  d = draw(init, <Markup tour={tour} />, extra, 390);
  const tabs = () => [...d.container.querySelectorAll<HTMLElement>(".lp-pp-b")];
  for (let i = 0; i < tabs().length; i++) {
    act(() => { tabs()[i].click(); });
    const pv = d.container.querySelector(".lq-pv")!;
    out[`phone ${pv.querySelector(".lq-pv-t b")!.textContent!.trim()} price`] = pv.querySelector(".lq-pr")!.outerHTML;
  }
  d.stop();
  // /plans (five columns and the combined plan's card)
  d = draw(init, <Compare />, { ...extra, combinedCard: true }, 1440);
  head(d.container, "plans");
  out["plans combined save"] = d.container.querySelector(".lq-bun-save")?.textContent ?? "";
  out["plans combined price"] = d.container.querySelector(".lq-bun-p .lq-pr")?.outerHTML ?? "";
  out["plans combined up"] = counts(d.container.querySelector(".lq-bun-up")?.textContent ?? "");
  notes(d.container, "plans");
  d.stop();
  return out;
}
