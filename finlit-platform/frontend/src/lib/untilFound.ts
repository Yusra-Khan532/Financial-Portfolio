import { useLayoutEffect, type RefObject } from "react";

/** A shut box the browser's find-in-page can still reach, as a shut <details> is: a match opens it. Task #671: a fold whose line holds a link is a
 *  button and the link side by side, not a <summary> (a control inside a control, which a screen reader may not reach). Set here because React writes
 *  `hidden` as a plain boolean; a browser that does not know the value "until-found" simply hides the box. */
export function useUntilFound(box: RefObject<HTMLElement | null>, open: boolean, onOpen: (open: boolean) => void) {
  useLayoutEffect(() => {
    const el = box.current!;
    if (open) { el.removeAttribute("hidden"); return; }
    el.setAttribute("hidden", "until-found");
    const found = () => onOpen(true);
    el.addEventListener("beforematch", found);
    return () => el.removeEventListener("beforematch", found);
  }, [box, open, onOpen]);
}
