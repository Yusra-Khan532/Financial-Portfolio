// Task #554: the query builder draws its red wavy underlines in a mirror layer (.qb-mirror) that sits behind the textarea. The underline is only
// in the right place when the mirror lays the text out exactly like the textarea: same font, size, line height, spacing, padding, wrapping width
// and scroll position. Before, the mirror kept the page's 13px text while the site-wide rule (typescale.css) sets every textarea to 16px, so each
// line drifted 5.1px and, by line 5, the underline sat a whole line too high. The mirror now takes these values from the textarea's own
// computed style, so the two can never drift apart again, whatever a stylesheet, a breakpoint or the browser changes.

/** Every computed property that moves text inside the box. Colours, backgrounds and borders' colours are left to the stylesheet. */
export const MIRROR_PROPS = [
  "font-family", "font-size", "font-weight", "font-style", "font-stretch", "font-variant", "font-feature-settings", "font-variation-settings",
  "font-kerning", "font-optical-sizing", "line-height", "letter-spacing", "word-spacing", "tab-size", "text-indent", "text-transform", "text-rendering",
  "white-space", "overflow-wrap", "word-break", "hyphens", "direction", "box-sizing",
  "padding-top", "padding-left", "padding-bottom",
  "border-top-width", "border-right-width", "border-bottom-width", "border-left-width",
  "border-top-style", "border-right-style", "border-bottom-style", "border-left-style",
] as const;

const px = (v: string) => parseFloat(v) || 0;

/** The space the textarea's own vertical scrollbar takes (0 with overlay scrollbars, as on phones and macOS by default; about 15px on Windows). */
export function scrollbarWidth(ta: HTMLTextAreaElement, cs: CSSStyleDeclaration = getComputedStyle(ta)): number {
  const w = ta.offsetWidth - ta.clientWidth - px(cs.borderLeftWidth) - px(cs.borderRightWidth);
  return w > 0 ? w : 0;
}

const last = new WeakMap<HTMLElement, string>();

/** Lay the mirror out like the textarea: copy its text metrics, give it the same outer box, keep the scrollbar's room on the right (so long
 *  lines wrap at the same place) and the same scroll position. Borders are copied as transparent so the text starts at the same point. */
export function syncMirror(ta: HTMLTextAreaElement, mirror: HTMLElement): void {
  const cs = getComputedStyle(ta);
  const box: [string, string][] = MIRROR_PROPS.map((p) => [p, cs.getPropertyValue(p)]);
  box.push(["border-color", "transparent"], ["padding-right", `${px(cs.paddingRight) + scrollbarWidth(ta, cs)}px`],
    ["top", `${ta.offsetTop}px`], ["left", `${ta.offsetLeft}px`], ["width", `${ta.offsetWidth}px`], ["height", `${ta.offsetHeight}px`],
    ["right", "auto"], ["bottom", "auto"]);
  // write only when something changed, so typing does not restyle the mirror on every key (task #522 kept the box to one layout per key)
  const sig = box.map(([, v]) => v).join("|");
  if (last.get(mirror) !== sig) { for (const [p, v] of box) mirror.style.setProperty(p, v); last.set(mirror, sig); }
  if (mirror.scrollTop !== ta.scrollTop) mirror.scrollTop = ta.scrollTop;
  if (mirror.scrollLeft !== ta.scrollLeft) mirror.scrollLeft = ta.scrollLeft;
}
