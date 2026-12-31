// @vitest-environment jsdom
// The company's own legal documents (the owner, 31 Dec 2026) are on the site in full, one page each, and every footer links to them.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import docs from "../content/legalDocs.json";
import { COMPANY, REGISTERED } from "../content/site";
import { Legal } from "./Legal";

beforeEach(() => { Element.prototype.scrollIntoView = vi.fn(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const open = (path: string) => render(<MemoryRouter initialEntries={[path]}><Routes><Route path="/legal/:doc" element={<Legal />} /></Routes></MemoryRouter>).container;
const flat = (s: string) => s.replace(/\s+/g, " ");
const loaded = () => waitFor(() => expect(screen.queryByRole("status")).toBeNull());
const words = (doc: keyof typeof docs) => (docs[doc] as unknown as [string, (string | string[])[]][]).flatMap(([h, blocks]) => [h, ...blocks.flat()]).filter(Boolean).map((x) => x.replace(/^# /, ""));
const ALL = JSON.stringify(docs);

describe("the full legal documents", () => {
  it.each([["terms", "Terms of use", 36], ["privacy", "Privacy policy", 20], ["cookies", "Cookie policy", 1], ["refunds", "Refund and cancellation policy", 1], ["disclaimer", "Disclaimer", 1]] as const)(
    "/legal/%s shows every word of its document under the title %s", async (doc, title, parts) => {
      const box = open(`/legal/${doc}`);
      await loaded();
      expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(title);
      expect(docs[doc].length).toBe(parts);
      const said = flat(box.textContent!);
      for (const w of words(doc)) expect(said).toContain(flat(w));
      expect(said).not.toContain("Draft for review");
    });

  it("numbers its parts in order, so a clause can be linked to", async () => {
    for (const doc of ["terms", "privacy"] as const) expect(docs[doc].map(([h]) => Number(String(h).split(".")[0]))).toEqual(docs[doc].map((_, i) => i + 1));
    const box = open("/legal/terms#s16");
    await loaded();
    expect(box.querySelector("#s16 h3")!.textContent).toBe("16. Cancellation and refunds");
    expect([...box.querySelectorAll(".lgl-toc a")].map((a) => a.getAttribute("href"))).toEqual(["#short", ...docs.terms.map((_, i) => `#s${i + 1}`)]);   // every part is in the contents once, in order
  });

  it("has no blank left to fill in, one working address for complaints, and the company's name and office as registered", () => {
    expect(ALL).not.toMatch(/\[Insert|\bTBD\b|Bothvest|Coloney|4822002/);
    expect(new Set(ALL.match(/[\w.]+@[\w.]+\w/g))).toEqual(new Set([COMPANY.email]));
    expect(ALL).toContain(REGISTERED.name);
    expect(ALL).toContain(`Grievance Officer: Ms. ${REGISTERED.grievance}`);
    expect(ALL).toContain("482002");
  });

  it("is linked from every footer and from the other legal pages", () => {
    const read = (p: string) => readFileSync(join(__dirname, p), "utf8");
    for (const doc of ["cookies", "refunds", "disclaimer"]) {
      expect(read("../components/Layout.tsx").split(`to="/legal/${doc}"`).length - 1, doc).toBe(2);        // the landing page's footer and the site's
      expect(read("../components/mobile/MobileApp.tsx").split(`to="/legal/${doc}"`).length - 1, doc).toBe(1);
    }
    const tabs = [...open("/legal/disclosures").querySelectorAll(".lgl-tabs a")];
    expect(tabs.map((a) => a.getAttribute("href"))).toEqual(["terms", "privacy", "cookies", "refunds", "disclaimer", "disclosures"].map((d) => `/legal/${d}`));
    expect(tabs.filter((a) => a.getAttribute("aria-current") === "page").map((a) => a.textContent)).toEqual(["Disclosures"]);
  });

  it("on a phone the terms are a list of headings: a link to a part opens it, and one button opens them all", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
    const box = open("/legal/terms#s14");
    await loaded();
    const parts = () => [...box.querySelectorAll<HTMLDetailsElement>("details.lgl-part")];
    await waitFor(() => expect(parts().filter((p) => p.open).map((p) => p.id)).toEqual(["s14"]));      // the page opens it just after the text is there
    fireEvent.click(screen.getByRole("button", { name: "Open all" }));
    expect(parts().every((p) => p.open)).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Close all" }));
    expect(parts().some((p) => p.open)).toBe(false);
  });

  it("prints in full: every part opens before printing, and the page is let through the site's rule that hides pages on paper", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
    const box = open("/legal/terms"); await loaded();
    window.dispatchEvent(new Event("beforeprint"));
    expect(box.querySelectorAll("details.lgl-part:not([open])").length).toBe(0);
    expect(readFileSync(join(__dirname, "../styles/legal.css"), "utf8")).toContain("body:has(.lgl) > #root#root { display: block !important; }");
  });

  it("never hides a short document: the refund policy, the disclaimer and the disclosures are open on a phone too", async () => {
    vi.stubGlobal("matchMedia", () => ({ matches: false, addEventListener() {}, removeEventListener() {} }));
    for (const doc of ["refunds", "disclaimer", "cookies", "disclosures"]) { const box = open(`/legal/${doc}`); await loaded(); expect(box.querySelectorAll("details:not([open])").length, doc).toBe(0); cleanup(); }
  });
});
