// @vitest-environment jsdom
// The company's own legal documents (the owner, 31 Dec 2026) are on the site in full, one page each, and every footer links to them.
import { cleanup, render, screen } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import docs from "../content/legalDocs.json";
import { COMPANY, REGISTERED } from "../content/site";
import { Legal } from "./Legal";

afterEach(cleanup);
const open = (path: string) => render(<MemoryRouter initialEntries={[path]}><Routes><Route path="/legal/:doc" element={<Legal />} /></Routes></MemoryRouter>).container;
const flat = (s: string) => s.replace(/\s+/g, " ");
const words = (doc: keyof typeof docs) => (docs[doc] as unknown as [string, (string | string[])[]][]).flatMap(([h, blocks]) => [h, ...blocks.flat()]).filter(Boolean).map((x) => x.replace(/^# /, ""));
const ALL = JSON.stringify(docs);

describe("the full legal documents", () => {
  it.each([["terms", "Terms of use", 36], ["privacy", "Privacy policy", 20], ["cookies", "Cookie policy", 1], ["refunds", "Refund and cancellation policy", 1], ["disclaimer", "Disclaimer", 1]] as const)(
    "/legal/%s shows every word of its document under the title %s", async (doc, title, parts) => {
      const box = open(`/legal/${doc}`);
      await screen.findByText((_, el) => el?.tagName === "P" && flat(el.textContent!) === flat(words(doc).at(-1)!));
      expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(title);
      expect(docs[doc].length).toBe(parts);
      const said = flat(box.textContent!);
      for (const w of words(doc)) expect(said).toContain(flat(w));
      expect(said).not.toContain("Draft for review");
    });

  it("numbers its parts in order, so a clause can be linked to", async () => {
    for (const doc of ["terms", "privacy"] as const) expect(docs[doc].map(([h]) => Number(String(h).split(".")[0]))).toEqual(docs[doc].map((_, i) => i + 1));
    const box = open("/legal/terms");
    await screen.findByText("Contents");
    expect(box.querySelector("#s16 h3")!.textContent).toBe("16. Cancellation and refunds");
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
    const links = [...open("/legal/disclosures").querySelectorAll(".legal-more a")].map((a) => a.getAttribute("href"));
    expect(links).toEqual(["/legal/terms", "/legal/privacy", "/legal/cookies", "/legal/refunds", "/legal/disclaimer"]);
  });
});
