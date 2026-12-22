import { Link } from "react-router";
import { useFundHouses } from "../lib/fundHouses";
import "../styles/fundhouse.css";

/** Task #921: every fund house under the list of funds, each a page of its funds. Nothing is drawn until the list is in, and nothing when it is not at hand. */
export function FundHouses() {
  const houses = useFundHouses().data?.houses;
  if (!houses?.length) return null;
  return (
    <section className="fh-sec" aria-labelledby="fh-h">
      <h2 id="fh-h">Fund houses, A to Z</h2>
      <ul className="fh-list">{houses.map((h) => <li key={h.slug}><Link to={`/funds/house/${h.slug}`}>{h.name}</Link> <span className="faint">({h.count})</span></li>)}</ul>
    </section>
  );
}

/** Task #921 (PR D): from a fund up to its house's page, as in the server's breadcrumb. Nothing when the house has no page or the list is not at hand. */
export function HouseLink({ amc }: { amc: string }) {
  const h = useFundHouses().data?.houses?.find((x) => x.name === amc);
  return h ? <> · <Link to={`/funds/house/${h.slug}`}>{h.name}: all funds</Link></> : null;
}
