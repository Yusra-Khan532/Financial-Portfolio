// Task #621, pack 05 (What this number assumes): the panel's words, one place per tool (the pack's api.md: "Rows are written per tool in one file of
// templates, reviewed by the owner"). The figures in each row come from the page's own state, so they always equal what the page shows. Plain strings
// and HTML-escaped markup, so Stress Lab (drawn as HTML in its own shadow root) and the React pages build the same panel.

/** The row labels the pack's README names, in its order. */
export const LABELS = ["Starts from", "Changes", "Holds the same", "Leaves out", "Data to"] as const;
export type Label = (typeof LABELS)[number];
export type Row = { label: Label; value: string };

export const TITLE = "What this number assumes";
export const FOOT = "Illustrative, not a forecast and not advice.";
/** The link to each tool's own full Assumptions section. */
export const LINK = { stress: "Every assumption, with its source → section 7", outlook: "Every assumption, with its source → How this estimate is built", reverse: "Every assumption, with its source → Save & export" } as const;
export type Tool = keyof typeof LINK;

/** "Leaves out", written per tool from what each model really does (the model owner reviews these lines). */
export const LEAVES_OUT: Record<Tool, string> = {
  stress: "Anything the company itself announces (new orders, wage deals, one-off items), competitors, product mix, currency hedges and knock-on effects on the economy.",
  outlook: "Anything not in the reported years: new plants or products, acquisitions, price or tax changes ahead, and one-off items in the estimate years.",
  reverse: "Dividends and buybacks along the way, new shares issued, acquisitions, leases (not added to net debt) and one-off items.",
};

/** FinLit's model details never shown in the panel (the pack's api.md: a unit test fails the build on any of these). */
export const FORBIDDEN = /weight|cut-?off|look-?back|\d+ (days|weeks|months) (window|period)/i;

/** A row value marks the member's own inputs. */
export const YOURS = "(your input)";

const esc = (s: unknown) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c] as string);

/** The panel as HTML (Stress Lab draws its page from HTML strings). `go`: the data attribute its link carries, `open`: folded or not. */
export function panelHtml(rows: Row[], tool: Tool, open: boolean, newTag: boolean): string {
  return `<div class="p1-root" data-p1="assume"><details class="p1-as"${open ? " open" : ""} data-p1as="1"><summary><span>${TITLE}</span>${newTag ? '<span class="p1-new">New</span>' : ""}<span class="p1-ash" aria-hidden="true"><span class="p1m-h">Hide ▴</span><span class="p1m-s">Show ▾</span></span></summary>` +
    `<dl>${rows.map((r) => `<dt>${esc(r.label)}</dt><dd>${esc(r.value)}</dd>`).join("")}</dl>` +
    `<div class="p1-asf"><span>${FOOT}</span><button type="button" class="p1-asgo" data-p1go="${tool}">${esc(LINK[tool])}</button></div></details></div>`;
}

/** Light up the page's own Assumptions section for a moment (the class is removed and set again, so a second click lights it again). */
export function flash(el: Element | null | undefined): void {
  if (!el) return;
  el.classList.remove("p1-flash");
  void (el as HTMLElement).offsetWidth;
  el.classList.add("p1-flash");
  window.setTimeout(() => el.classList.remove("p1-flash"), 2000);
}
