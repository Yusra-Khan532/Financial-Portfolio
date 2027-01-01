import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { analyticsActive, choose, openCookieSettings, useConsent } from "../lib/analytics";
import { useOverlayOpen } from "../lib/oneOverlay";
import "../styles/cookie.css";

/** Task #685: the cookie choice. Shown at the foot of the window until the visitor chooses (and again from "Cookie settings" in the footer).
 *  Accept and Decline are the same size and style, side by side: declining is as easy as accepting. Nothing is loaded from Google before Accept
 *  (lib/analytics.ts). Not a dialog: the page stays usable behind it, and no choice means nothing is sent.
 *  Task #961, fix 15: one line, under 56 px, above the phone's bottom bar; Details opens the full text and the privacy link (open at once from Cookie
 *  settings). It steps aside while something the visitor opened is on screen (lib/oneOverlay.ts). */
export function CookieBanner() {
  const { choice, open, focus } = useConsent();
  const busy = useOverlayOpen();
  const [details, setDetails] = useState(false);
  const first = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (focus > 0) { setDetails(true); first.current?.focus(); } }, [focus]);   // opened from Cookie settings: the keyboard lands on the choice
  useEffect(() => { if (!open) setDetails(false); }, [open]);
  if (!analyticsActive() || !open || busy) return null;
  return (
    <section className="ck-banner" aria-label="Cookie choice">
      <div className="ck-in">
        {details && <div className="ck-text" id="ck-text">
          <p>If you accept, Google Analytics shows us which pages people use, so we can improve them. Nothing
          is sent to Google unless you choose Accept. You can change your choice at any time under Cookie settings at the foot of every page.
          {choice && <span className="ck-now"> Your choice now: {choice === "accepted" ? "Accepted" : "Declined"}.</span>}
          </p>{" "}
          <Link to="/legal/privacy#google-analytics">Privacy policy</Link>
        </div>}
        <div className="ck-row">
          <b className="ck-q">Analytics cookies?</b>
          <div className="ck-btns">
            <button ref={first} type="button" className="btn ck-btn" onClick={() => choose("accepted")}>Accept</button>
            <button type="button" className="btn ck-btn" onClick={() => choose("declined")}>Decline</button>
          </div>
          <button type="button" className="ck-more" aria-expanded={details} aria-controls={details ? "ck-text" : undefined} onClick={() => setDetails((v) => !v)}>Details</button>
        </div>
      </div>
    </section>
  );
}

/** "Cookie settings" for the footers and the privacy notice: opens the banner again. Only on the live site, where there is a choice to make. */
export function CookieSettingsLink({ className = "ck-link", label = "Cookie settings" }: { className?: string; label?: string }) {
  if (!analyticsActive()) return null;
  return <button type="button" className={className} onClick={openCookieSettings}>{label}</button>;
}
