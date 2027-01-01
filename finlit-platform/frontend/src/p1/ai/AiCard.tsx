// Task #621, pack 07 (FinLit AI card): what FinLit AI can and cannot do, under the greeting and above the ask box of the FinLit AI window, and the
// line under a fixed reply. Behind the p1_ai_card switch (lib/features): with it off, nothing here draws and the window is exactly as before.
import { Icon } from "../../lib/icons";   // the site's one icon set (task #626)
import { useFeature } from "../../lib/features";
import "../p1.css";
import "./ai.css";
import { NewTag } from "../../components/NewTag";

export const CAN = ["Explain any figure on the page you are on", "Define a term, with its formula", "Find a company, fund or tool",
  "Compare companies’ numbers", "Sum up a filing or a result"] as const;
export const CANNOT = ["Tell you to buy, sell or hold", "Give price targets", "Say where a price will go", "See your broker account"] as const;
/** What the server sends with a fixed reply (ask/advice.py FIXED); shown as written. */
export const FIXED_LINE = "Fixed reply · not counted in your answers";

/** The can / cannot card. `narrow`: the small window, one column. */
export function AiCanCard({ narrow = false }: { narrow?: boolean }) {
  const on = useFeature("p1_ai_card");
  if (!on) return null;
  return <div className="p1-root" data-p1="ai">
    <div className={"p1-can" + (narrow ? " p1m-narrow" : "")} role="note" aria-label="What FinLit AI can and cannot do">
      <div><p className="p1-canh">FinLit AI can <NewTag of="aiCard" className="p1-new" /></p>
        <ul>{CAN.map((t) => <li key={t}><Icon name="check" size={16} className="p1-cani" />{t}</li>)}</ul></div>
      <div className="p1m-no"><p className="p1-canh">It does not</p>
        <ul>{CANNOT.map((t) => <li key={t}><Icon name="close" size={16} className="p1-cani" />{t}</li>)}</ul></div>
    </div>
  </div>;
}

/** Under a fixed reply: it was a fixed reply and did not use one of the member's answers, and FinLit AI describes, it does not advise. */
export function FixedReplyNote({ note, fixed }: { note?: string; fixed?: string }) {
  const on = useFeature("p1_ai_card");
  if (!on || !(note || fixed)) return null;
  return <div className="p1-root" data-p1="ai"><p className="p1-fixed">{note && <b>{note}</b>}{fixed && <span>{fixed}</span>}</p></div>;
}
