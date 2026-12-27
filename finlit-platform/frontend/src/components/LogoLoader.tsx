// The FinLit mark and its loading animation. Task #553 (the team's developer pack of 6 Dec 2026, "the loading screen still shows the old logo"):
// the mark of 01-logo/finlit-mark-{light,dark}.svg (shapes in ./markPaths.ts) replaces the 28 Nov 2026 logo with the walking figure.
//  <FinLitLogo/>   the mark as a still picture
//  <LogoLoader/>   the same mark building itself: the three faces of the prism come in one after another, then the gold arrow sweeps up across
//                  them, as in the landing page's opening animation (about 1.6 s of a 2.4 s loop)
// Pure CSS on inline SVG (src/styles/logo-loader.css, linked from index.html and bundled by Vite with a content hash in its file name, so a visitor can never
// get an old copy of it next to new markup; the same mark also shows before any script has run). Colours follow the theme: the pack's light and
// dark files (--ll-f1/--ll-f2/--ll-f3/--ll-gold). Reduced motion: the finished mark, still. The loader markup is checked against the splash in index.html by a test.
import { MARK_ARROW, MARK_BOTTOM, MARK_LEFT, MARK_RIGHT, MARK_VIEWBOX } from "./markPaths";
import { useEffect } from "react";
import { SlowNote, useSlow } from "./LoadState";
import { routeTitle } from "../lib/routeTitle";
import { isLongPage } from "../lib/nav";
import { servedTitle } from "../lib/title";
import { textFirst } from "../lib/textFirst";
import { TextWhileLoading } from "../stock/ServerCopy";

export function LogoMark({ play = false, className = "" }: { play?: boolean; className?: string }) {
  return (
    <svg className={("ll " + (play ? "ll-play " : "") + className).trim()} viewBox={MARK_VIEWBOX} aria-hidden="true" focusable="false">
      <g className="ll-all">
        <polygon className="ll-f1" points={MARK_LEFT} />
        <polygon className="ll-f3" points={MARK_RIGHT} />
        <polygon className="ll-f2" points={MARK_BOTTOM} />
        <path className="ll-gold ll-arrow" d={MARK_ARROW} />
      </g>
    </svg>
  );
}

/** The mark as a still picture. */
export function FinLitLogo({ className = "" }: { className?: string }) {
  return <LogoMark className={className} />;
}

type Size = "sm" | "md" | "lg" | "xl";

/** The mark building itself, with a line for screen readers. `size`: sm (beside a line of text), md, lg (a section), xl (the splash). */
export function LogoLoader({ size = "md", label = "Loading", className = "" }: { size?: Size; label?: string; className?: string }) {
  return (
    <span className={("ll-stack " + className).trim()} role="status" aria-live="polite">
      <LogoMark play className={"ll-" + size} />
      <span className="ll-sr">{label}</span>
    </span>
  );
}

/** A whole page or section that is still loading: the mark, centred. Task #660 (SW-28): after 10 s it adds "Taking longer than usual." and a
 *  Retry that asks again for what is still waiting (or reloads the page when it is the page's own code that has not arrived). */
export function PageLoading({ label = "Loading", size = "lg", route = false }: { label?: string; size?: Size; /** the router's loading screen: it names the page being opened in the tab (task #660, SW-16) */ route?: boolean }) {
  const slow = useSlow(true);
  useEffect(() => { if (route) document.title = servedTitle() ?? routeTitle(location.pathname); }, [route]);
  // task #666: the page opened with the server's text on screen: it stays, and no logo comes over it, while the page's code loads
  const text = route ? textFirst(location.pathname) : null;
  if (text) return <TextWhileLoading page={text} note={slow ? <SlowNote /> : label} after={slow ? 0 : 20_000} />;
  const box = <div className="ll-full"><div className="ll-stack"><LogoLoader size={size} label={label} />{slow && <SlowNote />}</div></div>;
  // S6 (task #666): while a long page's code loads, the loader keeps a screen's height below its logo box (which does not move), so the page
  // note, the questions and the footer under it wait below the fold. They sat on a phone's screen and were pushed off it when the report came:
  // a layout shift of 0.22 on /stocks/TCS (Pixel 5, 18 Dec 2026). Since 22 Dec 2026 the other kinds of page that always run past a screen too
  // (lib/nav isLongPage: funds, the screener, the Glossary, Learn docs, IPOs, investors, the SIP calculator; 0.12 to 0.16 each). Never every page:
  // a short one (Sector Pulse for a visitor) would then shift the other way.
  return route && isLongPage(location.pathname) ? <div className="ll-route">{box}</div> : box;
}

/** Beside a line of text, for a small wait ("Calculating…"). */
export function InlineLoading({ children }: { children: React.ReactNode }) {
  return <span className="ll-inline"><LogoLoader size="sm" label="Loading" />{children}</span>;
}
