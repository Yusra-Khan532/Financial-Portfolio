// The plan comparison's markup (task #407, the team's go-live pack of 26 Nov 2026; on its own since task #410). ./golive.js fills it from ./goliveData.js.
// The landing page itself is landing/r926 since task #926 (its plans view has the same table inside the page's own markup).
/* eslint-disable */
import type { ReactNode } from "react";

/** Task #410: the plan comparison on its own for /plans, filled by ./golive.js from the same
 *  ./goliveData.js as the landing page's plans view: one source of truth for every plan, price, tool and limit. `heading` replaces the landing's h2 (the /plans page gives its h1). */
export function GoLiveCompare({ heading }: { heading?: ReactNode }) {
  return (
    <section className="sec lp-cmp" id="compare"><div className="wrap"><div className="xt-head lp-h2">{heading ?? <h2 className="ui-h2--marketing">Start free. <em>Add Prism when you need it.</em></h2>}<p className="lp-cq-lede"></p></div><div className="lq-bar"><p className="lq-key"><span><svg aria-hidden="true" fill="none" height="16" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" viewBox="0 0 20 20" width="16"><path d="M4 10.5l4 4 8-9" /></svg> in the plan</span><span><b>20 a week</b> in the plan, with this limit</span><span><i className="lq-no"></i> not in the plan</span><span><em className="lq-add">Add-on</em> not in the plan; you can buy just that tool</span></p><button className="lq-all" data-cq="groups" type="button">Open all areas</button></div><div id="lp-cq"></div><p className="lp-fine lp-cq-n"></p></div></section>
  );
}
