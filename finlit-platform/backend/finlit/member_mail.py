"""Task #668 (launch pipeline L2): one-click unsubscribe on the member mails sent through auth/mailer.py.

Which mails are which (measured 18 Dec 2026, every place the backend sends mail):
  * Account mails, never with an unsubscribe (a person asked for them, or the account needs them): sign-up confirmation, password reset
    (code and link), "you already have an account", "mobile number already linked" (auth/routes.py, auth/mailer.py), the receipt of a payment
    the member made (billing/service.py), and the team's own
    "Raise a Query" notice to the team inbox (page_feedback.py) and the daily list of errors to the same team (errortrack.py, task #672).
  * Member mails that are not account mails, through this module: the weekly digest (digest.py), rule alerts and the built-in alerts that share
    alertengine.deliver (rotation, target and P&L flags), saved-screen alerts (screens.py), basket alerts (screener/basket_log.py) and Mutual Fund
    Score alerts (mfscore/scorehist.py). While mailpolicy.ALERT_EMAILS is off (the owner, 19 Nov 2026) none of these is sent at all; this is
    what they carry when it is on.
  * Already designed with the unsubscribe pair: the Console's mails (mailer.py) and the world alerts (world/alerts_job.py).
  * No mail: the job and data-health notices (jobs/alerts.py) are in the bell only.

The same scheme as mailer.py, no second one: the member's row on the mail list (mail_contacts, added as "FinLit members" when missing, as
mailer.sync_members and the world alerts do), the signed token of that row (mailer.unsub_url), the one-click POST /api/mail/unsubscribe that marks the
row unsubscribed, and the same two headers (mailer.unsubscribe_headers). What it turns off follows what mailer.py records: the address, so every mail
that is not an account mail stops (these five, the Console's mails and the world alerts). Account mails still arrive; the footer says so.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from . import mailer as list_mail

log = logging.getLogger("finlit.member_mail")

# The footer's second line: what the link stops, in plain words (the /unsubscribe page says the same, frontend/src/pages/Unsubscribe.tsx)
SCOPE = "It stops FinLit's alert, digest and news mails to this address; account mails you ask for, such as a password reset, still arrive."


def footer(why: str, url: str) -> str:
    """The footer under a member mail, in mailer.py's words ("<why>", then "Unsubscribe: <link>"), with what the link stops."""
    return f"--\n{why.strip()}\nUnsubscribe: {url}\n{SCOPE}"


async def _contact(conn: Any, email: str) -> Optional[Dict[str, Any]]:
    """The address's row on the mail list, added as a FinLit member when missing (the world alerts' rule): its id signs the link, its status says
    whether it may be mailed."""
    await conn.execute("INSERT INTO mail_contacts (email, source) VALUES (lower($1), $2) ON CONFLICT (email) DO NOTHING", email, list_mail.MEMBERS)
    row = await conn.fetchrow("SELECT id, status FROM mail_contacts WHERE email = lower($1)", email)
    return dict(row) if row else None


async def send(db: Any, mailer: Any, to: str, subject: str, body: str, why: str, settings: Any = None) -> str:
    """Send one member mail that is not an account mail, with the footer link and the one-click headers; never to an address that unsubscribed.
    `db` is a pool or a connection. Returns "sent", or why not. Raises what the mailer raises (each caller already keeps going on mail trouble)."""
    if not to or "@" not in to:
        return "not sent: no address"
    if settings is None:
        from .config import get_settings
        settings = get_settings()
    if hasattr(db, "acquire"):
        async with db.acquire() as conn:
            c = await _contact(conn, to)
    else:
        c = await _contact(db, to)
    if not c:
        return "not sent: no address"
    if c["status"] != "active":
        return f"not sent: the address is {c['status']}"
    url = list_mail.unsub_url(settings, int(c["id"]))
    await mailer.send(to, subject, f"{body.rstrip()}\n\n{footer(why, url)}\n", headers=list_mail.unsubscribe_headers(url))
    return "sent"
