// The sector page and the industry page (/sectors/:slug), as dev pack 47 v4.4 draws them (task #537, README K5 and L7): one page for both kinds, on the pack's
// design system (.sx-new, styles/sectors-premium.css). The kind rides in the address: ?show=sectors (or the pack's ?kind=sector) is a sector of the Sectors view;
// anything else, a bare /sectors/{slug} included, is the industry group, as every existing link expects. Every figure is the server's (GET /api/sectors/:slug,
// /api/sectors/:slug/year, /api/rotation/:slug). Describes, never advises; the disclaimer stays.
import { Link, Navigate, useParams, useSearchParams } from "react-router";
import { useDocTitle } from "../lib/title";
import { failureText, useSectorPage, type Show } from "../lib/sectors";
import { useIndustryYear } from "../lib/sectorExtra";
import { useRotationCard } from "../lib/rotation";
import { short } from "../lib/pulsePack";
import { Blank } from "../components/sectors/Parts";
import { SectorKindWords } from "../components/sectors/pack/Common";
import { SectorPage, kindOf } from "../components/sectors/pack/SectorPage";
import { GlobalLinksSlot } from "../components/world/GlobalLinksSlot";
import "../styles/sectors.css";
import "../styles/sectors-pack.css";
import "../styles/sector-pages.css";
import { SectorGoldOnly } from "../components/sectors/SectorGoldOnly";
import "../styles/sectors-premium.css";   // task #537 (dev-47 4.4): the pages' design system, after every sheet it adjusts
import "../styles/sectors-premium-4.4.2.css";   // task #542 (R10): the team's patch 4.4.2 (pinned Sector and Alert backgrounds, Sector column 200 px, phone cards, Today in one minute under 960 px)
import "../styles/sectorind660z.css";   // task #660 (16-ph4): this page's links get a 24 px tap height on a phone, nothing moves
import { tw, useShowWords } from "../lib/groupWords";

const DISCLAIMER = tw("Describes price data for NSE industries; not a recommendation to buy, sell or hold any security. Sources: NSE daily files and industry classification; company sizes by FinLit's rule (Large above ₹75,000 Cr, Mid ₹25,000–75,000 Cr, Small ₹10,000–25,000 Cr, Micro below ₹10,000 Cr). Prices adjusted for splits, bonuses and rights.");

/** Industry groups that were renamed: the old address of the industry opens the new one. Capital Goods was an industry group until 15 Nov 2026 and is also
 *  one of NSE's 19 sectors, so only the industry address moves; /sectors/capital-goods?show=sectors stays the sector's page (task #537). */
const MOVED: Record<string, string> = { "capital-goods": "agricultural-commercial-construction-vehicles" };

/** The page, with the sector pages' note kinds (Heads-up, Worth watching: dev-47 G7, task #537). */
export function SectorIndustryPage() {
  const { slug = "" } = useParams();
  const [params] = useSearchParams();
  if (kindOf(params) === "industry" && MOVED[slug]) return <Navigate to={`/sectors/${MOVED[slug]}`} replace />;
  return <SectorGoldOnly title={kindOf(params) === "sector" ? "Sector" : "Industry"} description="One industry or sector on NSE: what its stocks are doing, a year of readings, its stocks ranked and its sub-industries."><SectorKindWords><SectorIndustryBody /></SectorKindWords></SectorGoldOnly>;
}
function SectorIndustryBody() {
  const { slug = "" } = useParams();
  const [params] = useSearchParams();
  const kind = kindOf(params), show: Show = kind === "sector" ? "sectors" : "industries";     // a sector page of the Sectors view (task #192)
  useShowWords(show);
  const q = useSectorPage(slug, show), yq = useIndustryYear(slug, show), rq = useRotationCard(slug, true, show);
  const p = q.data, rot = rq.data && rq.data.reading !== false ? rq.data : undefined;
  const unit = kind === "sector" ? "sector" : "industry";
  useDocTitle(p ? short(p.name) : kind === "sector" ? "Sector" : "Industry", p ? `${short(p.name)} on NSE: what its stocks are doing, a year of readings, how it compares with the other ${unit === "sector" ? "sectors" : "industries"}, its stocks and its sub-industries.` : undefined);
  return (
    <div className="wrap sx sp sx-new spx-secp" data-testid="sector-industry" data-kind={kind}>
      {q.isLoading && <div className="sx-skel sp-sec" role="status" aria-label={`Loading the ${unit}`} />}
      {q.isError && <div className="sp-sec"><Blank title={q.error?.status === 404 ? `No such ${unit}` : `This ${unit} is not available right now`} reason={failureText(q.error)}><Link className="btn" to={`/sectors?show=${show}`}>Back to Sector Pulse</Link></Blank></div>}
      {p && (
        <>
          <SectorPage p={p} y={yq.data} yErr={yq.isError} rot={rot} rotNote={rq.data?.note ?? (rq.isError ? "The Sector Rotation reading could not be read just now." : null)} kind={kind} show={show} />
          <GlobalLinksSlot kind="sector" id={slug} show={show} />{/* task #647: Global Desk Part 18 (D116), hidden while the desk is closed */}
          <p className="spx-disc sp-disclaimer">{tw(DISCLAIMER)}</p>
        </>
      )}
    </div>
  );
}
