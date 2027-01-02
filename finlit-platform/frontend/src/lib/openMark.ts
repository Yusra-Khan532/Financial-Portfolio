import { useEffect, useRef } from "react";
/** Marks a row of drop-down cards "is-open" while one of them is open: the cards of a row are equally tall until then (25 Dec 2026). A class set here, not a
 *  CSS :has(details[open]): on a page this long each :has() rule is worked out again at every redraw, and a few of them made one press take five seconds. */
export function useOpenMark<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const el = ref.current; if (!el) return;
    const mark = () => el.classList.toggle("is-open", !!el.querySelector("details[open]"));
    mark(); el.addEventListener("toggle", mark, true);
    return () => el.removeEventListener("toggle", mark, true);
  });
  return ref;
}
