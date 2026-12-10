// Task #621, pack 04 (Hide amounts): the setting and the mask behind the eye switch on Dashboard, All my investments and the Equity, MF and ETF portfolios.
//
// The setting: one per device, in localStorage "p1-hide" ("1" hidden). Every switch on every page reads it, so one press covers all five pages.
//
// The mask: while amounts are hidden, every rupee amount inside a part marked data-p1-hide reads "₹ ••••": its text, and its title, aria-label and
// tooltip text, so nothing on the page or read aloud carries the amount. A part marked data-p1-keep inside it (a share price, a NAV, a company's
// figures) is left as it is, as are percentages, counts and scores, which carry no ₹. A part marked data-p1-amt is money written without the ₹ sign
// (a chart's rupee axis): every number in it is masked. Typing boxes are never touched. The mask works on what the page draws, after React draws it,
// so a figure added later (a new price, an opened row, a tooltip) is masked before the screen paints it; nothing is fetched or worked out twice.
// Showing again puts back the exact text that was there.

const KEY = "p1-hide", EV = "p1-hide";
export const MASK = "₹ ••••";
const DOTS = "••••";
const UNIT = "(?:\\s?(?:[Ll]akhs?|[Cc]rores?|Cr|cr|L|K|k)\\b)?";
/** A rupee amount with its sign: ₹3,89,302 · −₹5.20 L · ₹1.2 Cr · +₹460 */
export const AMOUNT = new RegExp(`[+−-]?₹\\s?[+−-]?\\s?\\d[\\d,]*(?:\\.\\d+)?${UNIT}`, "g");
/** Any figure (inside data-p1-amt): a number not followed by % or another digit, with its unit. */
const FIGURE = new RegExp(`[+−-]?(?:₹\\s?)?\\d[\\d,]*(?:\\.\\d+)?${UNIT}(?![\\d%.])`, "g");
const LEAD = new RegExp(`^(\\s*)[+−-]?\\d[\\d,]*(?:\\.\\d+)?${UNIT}`);
const ATTRS = ["title", "aria-label", "aria-description", "alt", "data-tip", "data-title"];
const SKIP = "input,textarea,select,script,style,[contenteditable=''],[contenteditable='true']";

// ------------------------------------------------------------------------------------------------ the setting
let memory: boolean | null = null;   // a private window without storage: the choice lasts for the visit
export function readHidden(): boolean {
  if (memory != null) return memory;
  try { return localStorage.getItem(KEY) === "1"; } catch { return false; }
}
export function setHidden(v: boolean): void {
  try { localStorage.setItem(KEY, v ? "1" : "0"); memory = null; } catch { memory = v; }
  if (typeof window !== "undefined") window.dispatchEvent(new Event(EV));
}
export function subscribe(f: () => void): () => void {
  const st = (e: StorageEvent) => { if (e.key === KEY) f(); };   // another tab of this device
  window.addEventListener(EV, f); window.addEventListener("storage", st);
  return () => { window.removeEventListener(EV, f); window.removeEventListener("storage", st); };
}

// ------------------------------------------------------------------------------------------------ the mask
type Rec = { orig: string; masked: string };
const texts = new Map<Text, Rec>();
const attrs = new Map<Element, Map<string, Rec>>();
let observer: MutationObserver | null = null;
let users = 0;

/** "hide": inside a part to mask; "amt": inside money without the ₹ sign; null: left alone. */
function scope(el: Element | null): "hide" | "amt" | null {
  if (!el || el.closest(SKIP)) return null;
  // a tooltip drawn at the end of the page (a portal) belongs to the button that opened it (aria-describedby)
  const tip = el.closest("[role=tooltip][id]");
  if (tip && !tip.closest("[data-p1-hide],[data-p1-keep]")) {
    const owner = [...document.querySelectorAll("[aria-describedby]")].find((b) => b.getAttribute("aria-describedby")!.split(/\s+/).includes(tip.id));
    return owner ? scope(owner) : null;
  }
  const s = el.closest("[data-p1-hide],[data-p1-keep]");
  if (!s || s.hasAttribute("data-p1-keep")) return null;
  const a = el.closest("[data-p1-amt],[data-p1-keep]");
  return a && a.hasAttribute("data-p1-amt") && s.contains(a) ? "amt" : "hide";
}

/** Fixed illustrations that are never the member's money, left as written: a cost "on ₹1 lakh" (about ₹420 a year on ₹1 lakh) and FinLit's size
 *  scale (Large above ₹75,000 Cr, Mid ₹25,000 to 75,000 Cr, Small ₹10,000 to 25,000 Cr). */
const EXAMPLE = /(?:[Aa]bout )?₹[\d,]+(?: a year)? on ₹\d+ lakh|₹\d+ lakh\b|₹(?:10,000|25,000|75,000)(?:\s?(?:to|–|-)\s?(?:25,000|75,000))?\s?(?:Cr|crore)\b/g;

export function maskText(s: string, figures = false): string {
  if (figures) return s.replace(FIGURE, (m) => (m.includes("₹") ? MASK : DOTS));
  let out = "", at = 0;
  for (const m of s.matchAll(EXAMPLE)) { out += s.slice(at, m.index).replace(AMOUNT, MASK) + m[0]; at = m.index! + m[0].length; }
  return out + s.slice(at).replace(AMOUNT, MASK);
}

function doText(t: Text) {
  const cur = t.nodeValue ?? "", rec = texts.get(t);
  if (rec && cur === rec.masked) return;
  if (!/\d/.test(cur)) return;
  const sc = scope(t.parentElement);
  if (!sc) return;
  let out = maskText(cur, sc === "amt");
  // ₹ and the figure drawn as two pieces of text (JSX ₹{n}): the figure after a ₹ is the amount
  let prev = t.previousSibling;
  while (prev && prev.nodeType === Node.COMMENT_NODE) prev = prev.previousSibling;
  if (out === cur && prev instanceof Text && /₹\s*$/.test(prev.nodeValue ?? "") && LEAD.test(cur)) {
    out = cur.replace(LEAD, (_m, sp: string) => `${sp || (/\s$/.test(prev.nodeValue ?? "") ? "" : " ")}${DOTS}`);
  }
  if (out !== cur) { texts.set(t, { orig: cur, masked: out }); t.nodeValue = out; }
}

function doAttr(el: Element, name: string) {
  const cur = el.getAttribute(name);
  if (cur == null || !/\d/.test(cur)) return;
  const map = attrs.get(el), rec = map?.get(name);
  if (rec && cur === rec.masked) return;
  const sc = scope(el);
  if (!sc) return;
  const out = maskText(cur, sc === "amt");
  if (out === cur) return;
  (map ?? attrs.set(el, new Map()).get(el)!).set(name, { orig: cur, masked: out });
  el.setAttribute(name, out);
}

function scan(node: Node) {
  if (node instanceof Text) { doText(node); return; }
  if (!(node instanceof Element)) return;
  const all = [node, ...node.querySelectorAll("*")];
  for (const el of all) {
    for (const a of ATTRS) if (el.hasAttribute(a)) doAttr(el, a);
    for (const c of el.childNodes) if (c instanceof Text) doText(c);
  }
}

function prune() {
  for (const t of texts.keys()) if (!t.isConnected) texts.delete(t);
  for (const e of attrs.keys()) if (!e.isConnected) attrs.delete(e);
}

function start() {
  if (observer || typeof MutationObserver === "undefined") return;
  scan(document.body);
  observer = new MutationObserver((list) => {
    for (const m of list) {
      if (m.type === "characterData") doText(m.target as Text);
      else if (m.type === "attributes") doAttr(m.target as Element, m.attributeName!);
      else m.addedNodes.forEach(scan);
    }
    if (texts.size > 4000) prune();
  });
  observer.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
}

function stop() {
  observer?.disconnect(); observer = null;
  for (const [t, r] of texts) if (t.nodeValue === r.masked) t.nodeValue = r.orig;
  for (const [el, m] of attrs) for (const [a, r] of m) if (el.getAttribute(a) === r.masked) el.setAttribute(a, r.orig);
  texts.clear(); attrs.clear();
}

/** One page part asks for the mask (on) or lets it go; the mask runs while any part asks. Returns the release. */
export function holdMask(): () => void {
  users += 1; start();
  let done = false;
  return () => { if (done) return; done = true; users -= 1; if (users <= 0) { users = 0; stop(); } };
}
