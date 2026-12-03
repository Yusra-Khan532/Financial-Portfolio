// Table cells of the Advanced stock screener. A missing figure says why (a dash or a lock, with the reason in words), never zero.
import { Link } from "react-router";
import { Icon } from "../../lib/icons";
import { MINUS, nf } from "../../lib/format";
import { asOfText } from "../../lib/scoreBands";
import { ratingOfScore, trendWord, type Item } from "../../lib/scoreScreen";
import { prismWordBand, scoreBand } from "../../lib/scoreBands";
import { LABEL_WORD, PRISM_STATUS_WORD, hasPrism, prismCell, prismReason } from "../../lib/scorePrism";
import { formatSigned, trendTone } from "../../lib/trendTone";

/** The Prism rating: the score with its rating word under it, in the rating's colour (task #258, SPEC §4; the word follows the score: Strong 80+, Healthy 65-79,
 *  Average 50-64, Weak 35-49, Poor below 35); a company without one says why and (Gold) links to its Prism page, which starts the calculation. */
export const PrismScore = ({ r, gold }: { r: Item; gold: boolean }) => {
  if (hasPrism(r)) {
    const shown = Math.round(r.prism_final as number), tone = prismWordBand(shown), rating = ratingOfScore(shown), word = LABEL_WORD[rating];   // the number, its colour and its word from one value (task #502 D2: the colour follows the word)
    return (<span className="pzs pzs-w"><span className={"ssp pzs-n " + tone}>{shown}</span><b className={"pzs-bw pzs-bw-" + rating.toLowerCase().replace(" ", "")}>{word}</b>{r.prism_status && r.prism_status !== "RATED" && <small className="pzs-st">{PRISM_STATUS_WORD[r.prism_status] ?? r.prism_status}</small>}</span>);
  }
  const why = prismReason(r, gold), cell = prismCell(r, gold);
  if (cell === "locked") return <span className="ssp na" title={why}><Icon name="lock" /><span className="sr">Not available: {why}</span></span>;
  return (<span className="pzs-no" title={why}>{cell === "not-yet" ? "Not rated yet" : "Not rated"}<span className="pzs-i" aria-hidden="true"><Icon name="info" /></span><span className="sr">: {why}</span>
    {cell === "not-yet" && <Link to={`/prism/${encodeURIComponent(r.symbol)}`} className="pzs-go" aria-label={`Rate ${r.symbol} with Prism now`}>Rate now</Link>}</span>);
};
export const PrismPart = ({ r, v, gold }: { r: Item; v: number | null | undefined; gold: boolean }) => {
  if (v != null) return <span className={"ssp pzs-n " + scoreBand(v)}>{Math.round(v)}</span>;
  const why = prismReason(r, gold, "part");
  const showWhy = hasPrism(r) && prismCell(r, gold) !== "locked";   // an unrated row already says so in its Prism cell
  return <span className="ssp na" title={why}>{prismCell(r, gold) === "locked" ? <Icon name="lock" /> : <>{MINUS}{showWhy && <small className="ss-why">Not scored</small>}</>}<span className="sr">Not available: {why}</span></span>;
};
/** A technical view (task #64, V-6): the signed score, -100 to +100, in a coloured pill, a bar from the centre, and the site's word for it under them
 *  (never the model's own word). The pill's colour follows the same word, so the two never disagree. */
export const PrismTrend = ({ r, score, gold, col }: { r: Item; score: number | null | undefined; gold: boolean; col: "st" | "lt" }) => {
  const word = trendWord(score);
  if (word && score != null) {
    // task #504 (file 45, S2/S4): the colour follows the view's own word on its -100..+100 scale (not the 0-100 Prism bands); round first, then sign (no "−0")
    const v = Math.max(-100, Math.min(100, score)), tone = trendTone(score) ?? "flat", shown = formatSigned(score);
    return (<span className="pzs-tv" title={`${word} (${shown} on a scale of ${MINUS}100 to +100)${r.prism_tech_at ? `, as of ${asOfText(r.prism_tech_at)}` : ""}`}>
      <span className={"pzs-tp " + tone}>{shown}</span>
      <span className="pzs-tb" aria-hidden="true"><i className={tone} style={{ left: `${v < 0 ? 50 + v / 2 : 50}%`, width: `${Math.abs(v) / 2}%` }} /></span>
      <small>{word}</small></span>);
  }
  const why = prismReason(r, gold, col);
  return <span className="ssp na" title={why}>{prismCell(r, gold) === "locked" ? <Icon name="lock" /> : <>{MINUS}<small className="ss-why">Not calculated</small></>}<span className="sr">Not available: {why}</span></span>;
};
export const Dash = ({ why }: { why: string }) => <span title={why}>{MINUS}<span className="sr"> not available: {why}</span></span>;
export const med = (v: number | null) => (v == null ? null : nf(v, v % 1 ? 1 : 0));
