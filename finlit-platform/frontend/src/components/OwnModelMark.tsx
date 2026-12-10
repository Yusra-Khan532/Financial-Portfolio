// Task #542 (dev pack 5.4.2, item 56): the "FinLit's own model" mark, the small gold crown beside FinLit Prism and the Mutual Fund Score. One component, so
// it looks and reads the same wherever either model is named: the company header, the fund and ETF pages, the two screeners, home and the portfolios.
// It keeps the class `px-crown` (the premium layer hides every other crown and keeps this one). `inline` sits it after a word; without it the card that
// holds it places it (the MF and ETF portfolio score cards pin it to their corner, mf389.css and mi391.css).
import "../styles/scorebadge.css";
import { Icon } from "../lib/icons";

export const OWN_MODEL = "FinLit’s own model";

export function OwnModelMark({ inline = true }: { inline?: boolean }) {
  return (
    <span className={"px-crown" + (inline ? " pxc-in" : "")} role="img" aria-label={OWN_MODEL} title={OWN_MODEL}>
      <Icon name="crown" size={16} />
    </span>
  );
}
