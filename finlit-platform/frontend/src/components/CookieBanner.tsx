import { useEffect, useRef } from "react";
import { Link } from "react-router";
import { analyticsActive, choose, openCookieSettings, useConsent } from "../lib/analytics";
import "../styles/cookie.css";

/** Task #685: the cookie choice. Shown at the foot of the window until the visitor chooses (and again from "Cookie settings" in the footer).
 *  Accept and Decline are the same size and style, side by side: declining is as easy as accepting. Nothing is loaded from Google before Accept
 *  (lib/analytics.ts). Not a dialog: the page stays usable behind it, and no choice means nothing is sent. */
export function CookieBanner() {
  const { choice, open, focus } = useConsent();
  const first = useRef<HTMLButtonElement>(null);
  useEffect(() => { if (focus > 0) first.current?.focus(); }, [focus]);   // opened from Cookie settings: the keyboard lands on the choice
  if (!analyticsActive() || !open) return null;
  return (
    <section className="ck-banner" aria-label="Cookie choice">
      <div className="ck-in">
        <div className="ck-text">
          <p>
          <b>May we use analytics cookies?</b> If you accept, Google Analytics shows us which pages people use, so we can improve them. Nothing
          is sent to Google unless you choose Accept. You can change your choice at any time under Cookie settings at the foot of every page.
          {choice && <span className="ck-now"> Your choice now: {choice === "accepted" ? "Accepted" : "Declined"}.</span>}
          </p>{" "}
          <Link to="/legal/privacy#google-analytics">Privacy notice</Link>
        </div>
        <div className="ck-btns">
          <button ref={first} type="button" className="btn ck-btn" onClick={() => choose("accepted")}>Accept</button>
          <button type="button" className="btn ck-btn" onClick={() => choose("declined")}>Decline</button>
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
