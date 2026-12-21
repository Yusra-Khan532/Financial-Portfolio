"""Task #553 (the team's developer pack of 6 Dec 2026, point 5: "replace the logo in e-mails"): the designed mail opens with the new FinLit lockup, the
pack's PNG for mail clients, from the live site's /brand/ folder; the old logo (the 28 Nov 2026 artwork with the walking figure) is in no mail."""
import hashlib
import re
from pathlib import Path

from finlit import mailer

UNSUB = "https://finlitventures.com/api/mail/unsubscribe?t=1.abc"
FRONT = Path(__file__).resolve().parents[2] / "frontend"


def html_of(m):
    return next(p for p in m.walk() if p.get_content_type() == "text/html").get_content()


def test_the_designed_mail_opens_with_the_new_lockup_from_the_site():
    m = mailer.build_message("FinLit is open", "Hi {name},\n\nYour account: https://finlitventures.com/account", "You get this because you have a FinLit account.",
                             "a@x.in", "Asha", UNSUB, "Open FinLit", "https://finlitventures.com", fmt="html")
    html = html_of(m)
    imgs = re.findall(r"<img [^>]*>", html)
    assert len(imgs) == 1                                                                   # the logo, and nothing else to load
    img = imgs[0]
    assert 'src="https://finlitventures.com/brand/finlit-lockup-light@1x.png?v=900"' in img  # absolute: mail clients load it from the live site
    assert 'alt="FinLit Ventures"' in img and 'width="163"' in img and 'height="48"' in img  # task #900: 1250 x 367 at 48 high; the name when pictures are off
    assert html.index("<img") < html.index("Hi Asha,")                                     # at the top, above the words
    assert '<a href="https://finlitventures.com" style="text-decoration:none"><img' in html


def test_no_mail_carries_the_old_logo_and_the_text_mails_stay_text():
    old = re.compile(r"finlit-ventures-logo|finlit-logo|walking|pdf-logo")
    for fmt in ("html", "plain", "personal"):
        m = mailer.build_message("S", "Hi there,\n\nWelcome.", "Why.", "a@x.in", None, UNSUB, "Open", "https://finlitventures.com", fmt=fmt)
        raw = m.as_string()
        assert not old.search(raw), fmt
        if fmt != "html":
            assert "<img" not in raw and "text/html" not in raw, fmt                         # a personal note and a plain mail have no picture
    assert not old.search(Path(mailer.__file__).read_text())


def test_the_logo_file_is_the_packs_and_the_console_preview_may_show_it():
    png = FRONT / "public" / "brand" / "finlit-lockup-light@1x.png"
    b = png.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n" and (int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")) == (1250, 367)   # task #900
    assert hashlib.sha256(b).hexdigest() == "b6a41fb05d4a539f01d3fa45e815784f34e8637b0273830ac008dc64b23e7cef"   # task #900: made from the team's light PNG (make-logo-900.py)
    assert "img-src https://finlitventures.com" in mailer.PREVIEW_CSP and "default-src 'none'" in mailer.PREVIEW_CSP and "script" not in mailer.PREVIEW_CSP
