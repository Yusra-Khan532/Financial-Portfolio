// Task #927: the offer documents of an IPO (DRHP, RHP, prospectus). One small list says which issue holds which document, so every place that shows
// an IPO draws the same button from the same answer; the reader page asks for one issue in full. Links only: the PDF is streamed from its source.
import { useQuery } from "@tanstack/react-query";
import { apiGet } from "./api";

export type DocType = "DRHP" | "UDRHP" | "DRAFT PROSPECTUS" | "RHP" | "PROSPECTUS";
/** docs: the IPO record's number -> the documents held, as letters, the one the button opens first. */
export type IpoDocIndex = { docs: Record<string, string>; notPublic: number[] };
export type IpoDoc = { id: number; type: DocType; label: string; date: string | null; source: string; sourceUrl: string; bytes: number | null; ranges: boolean;
  pages: number | null; firstParts: number[]; checked: string | null };
export type IpoDocs = { id: number; name: string; board: "mainboard" | "sme" | null; docs: IpoDoc[]; part: number; notPublic: boolean };

const TYPE: Record<string, { type: DocType; words: string; slug: string }> = {
  D: { type: "DRHP", words: "DRHP", slug: "drhp" }, U: { type: "UDRHP", words: "UDRHP", slug: "udrhp" }, F: { type: "DRAFT PROSPECTUS", words: "draft prospectus", slug: "draft-prospectus" },
  R: { type: "RHP", words: "RHP", slug: "rhp" }, P: { type: "PROSPECTUS", words: "prospectus", slug: "prospectus" } };
const LETTER = Object.fromEntries(Object.entries(TYPE).map(([k, v]) => [v.type, k])) as Record<DocType, string>;
export const docSlug = (t: DocType) => TYPE[LETTER[t]].slug;
export const docWords = (t: DocType) => TYPE[LETTER[t]].words;
const ORDER = "DUFRP";           // what the button opens: the DRHP when it is held

export const useIpoDocIndex = () => useQuery({ queryKey: ["ipo-docs"], queryFn: () => apiGet<IpoDocIndex>("/api/ipo-docs"), staleTime: 300_000, retry: 1 });
export const useIpoDocs = (id: number) => useQuery({ queryKey: ["ipo-docs", id], queryFn: () => apiGet<IpoDocs>(`/api/ipo-docs/ipo/${id}`), enabled: id > 0, staleTime: 300_000, retry: 1 });

export type DocButton = { kind: "read"; label: string } | { kind: "none"; label: string; why: string };
/** What the place of the button says for one IPO. A document is named as what it is; an IPO without one says so. Pure: tested. */
export function docButton(x: IpoDocIndex, id: number | null | undefined): DocButton {
  const held = id && id > 0 ? x.docs[String(id)] : undefined;
  const first = held && [...ORDER].find((c) => held.includes(c));
  if (first) return { kind: "read", label: `Read ${TYPE[first].words}` };
  if (id && x.notPublic.includes(id)) return { kind: "none", label: "DRHP not public yet", why: "The company filed its draft confidentially; it becomes public later" };
  return { kind: "none", label: "DRHP not available yet", why: "FinLit holds no checked link to this IPO's offer document yet; new ones are looked for every day" };
}

/** The document the reader opens: the one in the address (?doc=rhp), else the one the button names. Pure: tested. */
export function docOpened(docs: IpoDoc[], asked: string | null): IpoDoc | null {
  return docs.find((d) => docSlug(d.type) === asked) ?? [...ORDER].map((c) => docs.find((d) => d.type === TYPE[c].type)).find(Boolean) ?? null;
}
const STAGE: Record<DocType, number> = { DRHP: 0, "DRAFT PROSPECTUS": 0, UDRHP: 1, RHP: 2, PROSPECTUS: 3 };
/** The newest later document of the same issue, when the one on screen is not it. Pure: tested. */
export function newerDoc(docs: IpoDoc[], on: IpoDoc): IpoDoc | null {
  const later = docs.filter((d) => STAGE[d.type] > STAGE[on.type] && !(d.date && on.date && d.date < on.date));
  return later.sort((a, b) => STAGE[b.type] - STAGE[a.type])[0] ?? null;
}
export const readerPath = (id: number, t?: DocType) => `/ipo/${id}/drhp${t ? `?doc=${docSlug(t)}` : ""}`;
export const READER_PATH = /^\/ipo\/\d+\/drhp\/?$/;
