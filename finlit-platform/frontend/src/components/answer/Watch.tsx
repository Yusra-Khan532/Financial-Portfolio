import type { Watch as W } from "../../lib/answerDoc";

/** The measures, and the dated event, that will show the next change. Never a price level. */
export function Watch({ b }: { b: W }) {
  return <section className="ans-watch"><h4 className="ans-h">What to watch</h4>
    <ul>{b.items.map((w, i) => <li key={i}><b>{w.measure}</b>{w.when && <span className="ans-when"> {w.when}</span>}{w.why && <span className="ans-means"> {w.why}</span>}</li>)}</ul></section>;
}
