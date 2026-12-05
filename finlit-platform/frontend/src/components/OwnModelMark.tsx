// Task #542 (dev pack 5.4.2, item 56): the "FinLit's own model" mark, the small gold crown beside FinLit Prism and the Mutual Fund Score. One component, so
// it looks and reads the same wherever either model is named: the company header, the fund and ETF pages, the two screeners, home and the portfolios.
// It keeps the class `px-crown` (the premium layer hides every other crown and keeps this one). `inline` sits it after a word; without it the card that
// holds it places it (the MF and ETF portfolio score cards pin it to their corner, mf389.css and mi391.css).
import "../styles/scorebadge.css";

export const OWN_MODEL = "FinLit’s own model";

export function OwnModelMark({ inline = true }: { inline?: boolean }) {
  return (
    <span className={"px-crown" + (inline ? " pxc-in" : "")} role="img" aria-label={OWN_MODEL} title={OWN_MODEL}>
      <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M3 8.2l4.6 3.9L12 5l4.4 7.1L21 8.2 19.3 18H4.7z" fill="currentColor" /></svg>
    </span>
  );
}
