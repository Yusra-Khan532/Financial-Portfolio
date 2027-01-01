// Task #927: which document the button names, which one the reader opens, and when a newer one is offered.
import { describe, expect, it } from "vitest";
import { docButton, docOpened, docSlug, newerDoc, READER_PATH, readerPath, type DocType, type IpoDoc } from "./ipoDocs";

const x = { docs: { "1": "DRP", "2": "R", "3": "P", "4": "F", "5": "U" }, notPublic: [6] };
const doc = (id: number, type: DocType, date: string | null = null): IpoDoc => ({ id, type, label: type, date, source: "SEBI", sourceUrl: "https://www.sebi.gov.in/a.pdf", bytes: 1, ranges: true, pages: 1, firstParts: [0], checked: null });

describe("the button (task #927)", () => {
  it.each([[1, "Read DRHP"], [2, "Read RHP"], [3, "Read prospectus"], [4, "Read draft prospectus"], [5, "Read UDRHP"]])("IPO %i says %s: never one document under another's name", (id, label) => {
    expect(docButton(x, id)).toEqual({ kind: "read", label });
  });
  it("no document: plain words that say so, and a confidential filing is told apart", () => {
    expect(docButton(x, 99)).toMatchObject({ kind: "none", label: "DRHP not available yet" });
    expect(docButton(x, null)).toMatchObject({ kind: "none", label: "DRHP not available yet" });
    expect(docButton(x, 6)).toMatchObject({ kind: "none", label: "DRHP not public yet" });
  });
});
describe("the reader's document (task #927)", () => {
  const d = doc(1, "DRHP", "2026-06-27"), r = doc(2, "RHP", "2026-10-29"), p = doc(3, "PROSPECTUS", "2026-11-04");
  it("opens what the button names, or the one in the address", () => {
    expect(docOpened([p, r, d], null)).toBe(d); expect(docOpened([p, r, d], "rhp")).toBe(r); expect(docOpened([p, r], "drhp")).toBe(r); expect(docOpened([], null)).toBeNull();
  });
  it("offers the newest later document only", () => {
    expect(newerDoc([p, r, d], d)).toBe(p); expect(newerDoc([p, r, d], r)).toBe(p); expect(newerDoc([p, r, d], p)).toBeNull();
    expect(newerDoc([d, doc(4, "RHP", "2025-01-01")], d)).toBeNull();            // an older issue's paper is not newer
  });
  it("one address per IPO, and one per document", () => {
    expect(readerPath(7)).toBe("/ipo/7/drhp"); expect(readerPath(7, "DRAFT PROSPECTUS")).toBe("/ipo/7/drhp?doc=draft-prospectus"); expect(docSlug("RHP")).toBe("rhp");
    expect(READER_PATH.test("/ipo/7/drhp")).toBe(true); expect(READER_PATH.test("/ipo/7")).toBe(false);
  });
});
