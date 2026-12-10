// @vitest-environment jsdom
// Task #594 (Chinmay, 7 Dec 2026: "add this in blog section", the blog handoff): the blog home's filters (QA_CHECKLIST "Blog home"), the article's
// buttons (QA "Article"), the styles kept inside the blog, and the handoff's copy kept word for word. Information only, not investment advice.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("../lib/siteApi", async (orig) => ({ ...(await orig<typeof import("../lib/siteApi")>()), getContent: vi.fn(async () => []) }));
const sent: string[] = [];
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()), apiSend: vi.fn(async (_m: string, _p: string, b: { email: string }) => { sent.push(b.email); return { status: "subscribed" }; }) }));

import { BLOG_ARTICLES, emailOk, readFilter, sections, articleCard, writeFilter, countText, NO_FILTER } from "../lib/blog594";
import { initArticle, nextSize, speechChunks } from "../lib/blog594Page";
import { BlogHome } from "./Blog594";
import glossary from "../content/blog594/glossary.json";

const here = (f: string) => readFileSync(join(__dirname, "..", f), "utf8");
afterEach(() => { cleanup(); document.body.innerHTML = ""; });
window.scrollTo = (() => {}) as typeof window.scrollTo;                                     // jsdom draws nothing to scroll
document.addEventListener("click", (e) => { if ((e.target as Element)?.closest?.("a")) e.preventDefault(); });   // and has no page to open: links that the article leaves to the browser stop here

let where = "";
function Where() { const l = useLocation(); where = l.pathname + l.search; return null; }
function home(at = "/blog") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="/blog" element={<><BlogHome /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>);
}
const visibleCards = (c: HTMLElement) => [...c.querySelectorAll<HTMLElement>(".blg-card")].filter((x) => !x.closest("section[hidden]")).map((x) => x.getAttribute("href"));

describe("the four articles of the handoff", () => {
  it("are all there, each with its page, share image and PDF", () => {
    expect(BLOG_ARTICLES.map((a) => a.slug).sort()).toEqual(["gold-silver-etf-inflows-2026", "rbi-repo-rate-hike-december-2026", "sip-stoppage-ratio-october-2026", "what-is-repo-rate"]);
    const files = readdirSync(join(__dirname, "..", "content", "blog594"));
    const pub = (p: string) => readdirSync(join(__dirname, "..", "..", "public", "blog", p));
    for (const a of BLOG_ARTICLES) {
      expect(files).toContain(`${a.slug}.html`);
      expect(pub("og")).toContain(`${a.slug}.png`);
      expect(pub("pdf")).toContain(`${a.slug}.pdf`);
      expect(here(`content/blog594/${a.slug}.html`)).toContain(`href="/blog/pdf/${a.slug}.pdf" download="FinLit-${a.slug}.pdf"`);   // QA: Download PDF saves FinLit-<slug>.pdf
    }
  });
  it("keep the handoff's disclaimer in every article, and say no buy, sell or hold anywhere but in it", () => {
    for (const a of BLOG_ARTICLES) {
      const h = here(`content/blog594/${a.slug}.html`);
      expect(h).toContain("Not investment advice and not a recommendation to buy, sell or hold any security or fund.");
      const text = h.replace(/<[^>]+>/g, " ").replace(/Not investment advice and not a recommendation to buy, sell or hold any security or fund\./g, "");
      expect(text, a.slug).not.toMatch(/\b(you should (buy|sell)|buy now|strong buy|price target|target price|best (fund|stock|etf)s?)\b/i);
    }
  });
  it("link inside the site without a trailing slash, never to the handoff's own copies of the header or footer", () => {
    for (const a of BLOG_ARTICLES) {
      const h = here(`content/blog594/${a.slug}.html`);
      expect(h).not.toMatch(/href="\/blog\/[a-z0-9-]+\/"|site-header|site-footer|href="\/assets\//);
      expect(h.replace('<h1 class="ui-title ui-title--read">', "<h1>")).not.toMatch(/class="(?!blg-)[^"]*"/);   // every class is the blog's own (blg-), but the title's
      expect(h).toContain('<h1 class="ui-title ui-title--read">');      // the site's long-read title class, so luxe.css's phone rule for unclassed titles leaves it alone
      for (const tag of h.match(/<[a-z][^>]*>/g) ?? []) {             // no attribute written twice on one tag (the PDF link once had two download= attributes)
        const names = [...tag.matchAll(/\s([a-z][\w:-]*)=/g)].map((m) => m[1]);
        expect(new Set(names).size, tag).toBe(names.length);
      }
    }
  });
});

describe("the blog's styles stay inside the blog", () => {
  const css = here("content/blog594/blog594.css").replace(/\/\*[\s\S]*?\*\//g, "");
  it("every rule sits under .blg and every class is blg-<name>", () => {
    const sels = [...css.matchAll(/(?:^|})\s*([^{}@][^{}]*)\{/g)].map((m) => m[1].trim()).filter((s) => !/^(from|to|\d|@)/.test(s));
    expect(sels.length).toBeGreaterThan(200);
    for (const s of sels) for (const one of s.split(",")) expect(one.trim(), one).toMatch(/^(\.blg\b|:root:has\(\.blg\))/);
    expect(css.match(/\.(?!blg)[a-z][\w-]*/gi) ?? []).toEqual([]);
  });
  it("the site's fonts carry the blog's two families (handoff step 8), and the handoff's own copies of the header and footer are gone", () => {
    expect(css).toContain("--serif:var(--font-serif)");
    expect(css).toContain("--sans:var(--font-sans)");
    expect(css).not.toMatch(/blg-site-header|blg-site-footer|blg-menu-btn|@font-face/);
  });
  it("the site-wide rules that reach into a page by part of a class name are put back inside the blog", () => {
    const site = here("styles/blog594-site.css");
    expect(site).toMatch(/:root:root \.blg \.blg-chip \{ border-radius: var\(--ui-r-pill\); \}/);
    expect(site).toMatch(/:root\[data-theme="dark"\] \.blg\.blg-article \{/);
    // the site's 24px phone title (mobile-app.css) gives way to the handoff's article title (36px on a phone)
    expect(site).toMatch(/:root:root main \.blg \.blg-a-head h1 \{ font-size: var\(--fs-blg-title\) !important;/);
    expect(here("styles/mobile-app.css")).toMatch(/:root:root main h1:not\(\.ui-title--marketing\) \{ font-size: var\(--fs-24\) !important/);
  });
});

describe("blog home filters (QA: Blog home)", () => {
  it("a category chip shows only its section; All Articles shows every section and the Latest card", () => {
    const { container } = home();
    expect(visibleCards(container)).toHaveLength(4);
    expect(container.querySelector("#blg-latest")).not.toBeNull();
    fireEvent.click(screen.getByRole("tab", { name: "Explainers" }));
    expect(visibleCards(container)).toEqual(["/blog/what-is-repo-rate"]);
    expect(container.querySelector("#blg-latest")).toBeNull();
    expect(screen.getByRole("tab", { name: "Explainers" }).getAttribute("aria-selected")).toBe("true");
    expect(where).toBe("/blog?cat=Explainers");                                  // the filter is kept in the address
    fireEvent.click(screen.getByRole("tab", { name: "All Articles" }));
    expect(visibleCards(container)).toHaveLength(4);
  });
  it("Everything / Articles / Reports & data filter the cards and the count follows", () => {
    const { container } = home();
    expect(container.querySelector(".blg-count")?.textContent).toBe("4 articles");
    fireEvent.click(screen.getByRole("button", { name: "Reports & data" }));
    expect(visibleCards(container).sort()).toEqual(["/blog/gold-silver-etf-inflows-2026", "/blog/sip-stoppage-ratio-october-2026"]);
    expect(container.querySelector(".blg-count")?.textContent).toBe("2 articles");
    expect(screen.getByRole("button", { name: "Reports & data" }).getAttribute("aria-pressed")).toBe("true");
    expect(where).toBe("/blog?type=report");
  });
  it("search filters as you type; an unmatched word shows the empty state, and Show all articles resets everything", () => {
    const { container } = home();
    const box = screen.getByLabelText("Search posts");
    fireEvent.change(box, { target: { value: "gold" } });
    expect(visibleCards(container)).toEqual(["/blog/gold-silver-etf-inflows-2026"]);
    expect(container.querySelector(".blg-count")?.textContent).toBe("1 article");
    fireEvent.change(box, { target: { value: "zzzz" } });
    expect(screen.getByText("Nothing matches that yet").closest("section")?.hidden).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "Show all articles" }));
    expect(visibleCards(container)).toHaveLength(4);
    expect((box as HTMLInputElement).value).toBe("");
    expect(where).toBe("/blog");
  });
  it("filters survive a reload through the address (?cat=, ?type=, ?q=), and See all opens that category", () => {
    const { container } = home("/blog?cat=Hot+Topics&type=report&q=sip");
    expect(visibleCards(container)).toEqual(["/blog/sip-stoppage-ratio-october-2026"]);
    cleanup();
    const again = home();
    fireEvent.click(screen.getByRole("button", { name: "See all Industry Insights" }));
    expect(visibleCards(again.container)).toEqual(["/blog/gold-silver-etf-inflows-2026"]);
  });
  it("the address reader ignores what it does not know, and the writer drops what is not chosen", () => {
    expect(readFilter("?cat=Nope&type=x&q=a")).toEqual({ cat: "all", type: "all", q: "a" });
    expect(readFilter("", "#cat-industry-insights").cat).toBe("Industry Insights");
    expect(writeFilter(NO_FILTER)).toBe("");
    expect(writeFilter({ cat: "Hot Topics", type: "report", q: "" })).toBe("?cat=Hot+Topics&type=report");
    expect(countText(1)).toBe("1 article");
    const secs = sections(BLOG_ARTICLES.map(articleCard), { cat: "Explainers", type: "all", q: "" });
    expect(secs.filter((s) => s.shown).map((s) => s.name)).toEqual(["Explainers"]);
  });
  it("the newsletter rejects abc inline and sends a real address to the mail list", async () => {
    const { container } = home();
    const input = container.querySelector<HTMLInputElement>("#blg-nl-h")!;
    fireEvent.change(input, { target: { value: "abc" } });
    fireEvent.submit(input.form!);
    expect(container.querySelector(".blg-msg")?.textContent).toBe("Enter a full email address, like you@example.com.");
    expect(container.querySelector(".blg-msg")?.classList.contains("blg-bad")).toBe(true);
    fireEvent.change(input, { target: { value: "reader@example.com" } });
    await act(async () => { fireEvent.submit(input.form!); });
    expect(sent).toContain("reader@example.com");
    expect(container.querySelector(".blg-msg")?.textContent).toMatch(/^Subscribed\./);
    expect(emailOk("a@b.co") && !emailOk("a@b")).toBe(true);
  });
});

describe("the article's buttons (QA: Article)", () => {
  const mount = (slug = "rbi-repo-rate-hike-december-2026") => {
    const root = document.createElement("div");
    root.className = "blg-holder";
    root.innerHTML = here(`content/blog594/${slug}.html`);
    document.body.appendChild(root);
    const go = vi.fn();
    const subscribe = vi.fn(async () => "Subscribed.");
    const undo = initArticle(root, { glossary: glossary as unknown as Record<string, [string, string]>, go, subscribe, canonical: `https://finlitventures.com/blog/${slug}` });
    return { root, go, undo, subscribe };
  };
  it("a highlighted word opens its meaning as a dialog; Esc and the close button close it and focus goes back", () => {
    const { root, undo } = mount();
    const word = root.querySelector<HTMLElement>(".blg-gl")!;
    const pop = root.querySelector<HTMLElement>("#blg-popover")!;
    expect(pop.getAttribute("role")).toBe("dialog");
    fireEvent.click(word);
    expect(pop.hidden).toBe(false);
    expect(word.getAttribute("aria-expanded")).toBe("true");
    expect(pop.querySelector("strong")?.textContent).toBe((glossary as Record<string, string[]>)[word.dataset.term!][0]);
    expect(document.activeElement).toBe(pop.querySelector("button"));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(pop.hidden).toBe(true);
    expect(document.activeElement).toBe(word);
    fireEvent.click(word); fireEvent.click(pop.querySelector("button")!);
    expect(pop.hidden).toBe(true);
    fireEvent.click(word); fireEvent.click(document.body);                    // a click outside closes it
    expect(pop.hidden).toBe(true);
    undo();
  });
  it("A- / A+ change the reading size between 15 and 24 px and remember it", () => {
    localStorage.removeItem("finlit-fs");
    const { root, undo } = mount();
    const up = root.querySelector<HTMLElement>('[data-size="up"]')!;
    for (let i = 0; i < 12; i++) fireEvent.click(up);
    expect(root.querySelector<HTMLElement>(".blg-prose")!.style.getPropertyValue("--fs")).toBe("24px");
    expect(localStorage.getItem("finlit-fs")).toBe("24");
    expect(nextSize(15, false)).toBe(15);
    undo();
  });
  it("Was this helpful? swaps to a thank-you line; the Keep reading tabs switch with the mouse and the arrow keys", () => {
    const { root, undo } = mount();
    fireEvent.click(root.querySelector<HTMLElement>('.blg-helpful [data-vote="yes"]')!);
    expect(root.querySelector<HTMLElement>(".blg-helpful .blg-thanks")!.textContent).toBe("Thanks. Glad it helped.");
    const tabs = [...root.querySelectorAll<HTMLElement>('[role="tablist"][data-tabs] [role="tab"]')];
    expect(tabs).toHaveLength(3);
    fireEvent.keyDown(tabs[0], { key: "ArrowRight" });
    expect(tabs[1].getAttribute("aria-selected")).toBe("true");
    expect(root.querySelector<HTMLElement>(`#${tabs[1].getAttribute("aria-controls")}`)!.hidden).toBe(false);
    expect(root.querySelector<HTMLElement>(`#${tabs[0].getAttribute("aria-controls")}`)!.hidden).toBe(true);
    fireEvent.click(tabs[2]);
    expect(tabs[2].getAttribute("aria-selected")).toBe("true");
    undo();
  });
  it("every citation number points at a source that exists, and every source opens in a new tab", () => {
    for (const a of BLOG_ARTICLES) {
      const { root, undo } = mount(a.slug);
      const cites = [...root.querySelectorAll<HTMLAnchorElement>('sup a[href^="#src-"]')];
      expect(cites.length).toBeGreaterThan(0);
      for (const c of cites) expect(root.querySelector(c.getAttribute("href")!), c.getAttribute("href")!).not.toBeNull();
      for (const s of root.querySelectorAll<HTMLAnchorElement>(".blg-sources a")) expect(s.target).toBe("_blank");
      undo(); document.body.innerHTML = "";
    }
  });
  it("a site link opens inside the app; the PDF and outside sources are left to the browser; the newsletter is wired", async () => {
    const { root, go, subscribe, undo } = mount();
    fireEvent.click(root.querySelector<HTMLAnchorElement>('.blg-crumbs a[href="/blog"]')!);
    expect(go).toHaveBeenCalledWith("/blog");
    go.mockClear();
    fireEvent.click(root.querySelector<HTMLAnchorElement>("a[download]")!);
    fireEvent.click(root.querySelector<HTMLAnchorElement>('.blg-sources a')!);
    expect(go).not.toHaveBeenCalled();
    const form = root.querySelector<HTMLFormElement>(".blg-news form")!;
    form.querySelector<HTMLInputElement>("input")!.value = "abc";
    fireEvent.submit(form);
    expect(form.querySelector(".blg-msg")!.textContent).toBe("Enter a full email address, like you@example.com.");
    form.querySelector<HTMLInputElement>("input")!.value = "me@example.com";
    await act(async () => { fireEvent.submit(form); });
    expect(subscribe).toHaveBeenCalledWith("me@example.com");
    undo();
  });
  it("Listen splits the text into whole sentences the device's voice can read; without a voice the error line shows", () => {
    const parts = speechChunks("One. ".repeat(100));
    expect(parts.every((p) => p.length <= 225)).toBe(true);
    const { root, undo } = mount();
    const had = "speechSynthesis" in window;
    fireEvent.click(root.querySelector<HTMLElement>("#blg-listen")!);
    if (!had) expect(root.querySelector<HTMLElement>(".blg-tts-err")!.style.display).toBe("block");
    undo();
  });
});
