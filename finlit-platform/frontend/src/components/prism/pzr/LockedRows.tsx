// 25 Dec 2026 (founder: "can we blur these so they are not visible to the user, it is possible than nobody or no AI model can unblur it?"): the measures that
// are counted but not listed, shown as blurred rows. There is NOTHING under the blur: the rows are empty shapes, the same two for every company, part and
// horizon, so switching the blur off, reading the page's code or sharpening a screenshot gives plain bars. Never put a real name, value, reading or the real
// number of measures in here, blurred or not: a blur is only a drawing, whatever is under it reaches the reader's browser.
import { Icon } from "../../../lib/icons";

export function LockedRows({ note }: { note: string }) {
  return (
    <div className="pzr-lock">
      <div className="pzr-lock-w" aria-hidden="true">
        <div className="pzr-lock-b"><span><i /><i /><i /></span><span><i /><i /><i /></span></div>
        <span className="pzr-lock-c"><Icon name="lock" />Kept private</span>
      </div>
      <p className="pzr-lock-t"><b>FinLit's own measures, not shown on any plan.</b> {note}</p>
    </div>
  );
}
