"""The search audit opens six pages in Chrome and compares the title and description after drawing with the server's (25 Dec 2026). Until #2647 the site's
own code replaced both on every public page and no check saw it; Google showed the slogan as our title."""
import asyncio
import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("seo_audit_drawn", Path(__file__).parents[1] / "scripts" / "seo_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

SENT = '<html><head><title>P&amp;G Share Price &amp; Financials | FinLit</title><meta name="description" content="Price, P&amp;L and\n peers."></head>' \
       '<body><div id="root"><main data-seo="1"><h1>P&amp;G</h1><p>Server text</p></main></div></body></html>'


def shown(title="P&amp;G Share Price &amp; Financials | FinLit", text="Price, P&amp;L and peers.", body="<h1>P&amp;G</h1><svg><title>Quality 71 of 100</title></svg>"):
    return f'<html><head><title>{title}</title><meta name="description" content="{text}"></head><body><div id="root"><main id="main">{body}</main></div></body></html>'


def run(monkeypatch, drawn, status=200, sent=SENT):
    """The audit of one page, /p: `drawn` is the browser's HTML, or the error it ends with; `sent` one server answer, or one per request."""
    monkeypatch.setattr(audit, "DRAWN", ["/p"])
    answers = iter(sent) if isinstance(sent, list) else None

    async def chrome(_url):
        if isinstance(drawn, Exception):
            raise drawn
        return drawn

    class Client:
        async def get(self, _url, **_):
            return SimpleNamespace(status_code=status, text=next(answers) if answers else sent)

    monkeypatch.setattr(audit, "chrome_dom", chrome)
    a = audit.Audit("http://x", 2, 12, pause=0)
    asyncio.run(a.drawn(Client()))
    return a


def test_a_page_that_keeps_the_servers_words_is_no_problem(monkeypatch):
    a = run(monkeypatch, shown())   # entities and line breaks are only another way to write the same text; a chart's own <title> is not the page's
    assert a.problems == []
    assert "- /p: title same; description same" in a.report_drawn() and "None." in a.report_drawn()


def test_a_page_that_replaces_them_is_reported_with_both_texts(monkeypatch):
    a = run(monkeypatch, shown("Research deeper · FinLit", "The slogan."))
    assert [(s, k) for s, k, _ in a.problems] == [("high", "drawn"), ("medium", "drawn")]
    title, text = (t for _, _, t in a.problems)
    assert "/p" in title and '"P&G Share Price & Financials | FinLit"' in title and '"Research deeper · FinLit"' in title
    assert '"Price, P&L and peers."' in text and '"The slogan."' in text
    assert "title **differs**; description **differs**" in a.report_drawn()


def test_a_figure_that_moved_between_the_two_readings_is_not_a_difference(monkeypatch):
    assert run(monkeypatch, shown(text="Price 2."), sent=[SENT.replace("Price, P&amp;L and\n peers.", "Price 1."), SENT.replace("Price, P&amp;L and\n peers.", "Price 2.")]).problems == []


@pytest.mark.parametrize("drawn, status, why", [
    (RuntimeError("not loaded within 90 s"), 200, "not loaded within 90 s"),
    ("<html><body>ERR_CONNECTION_RESET</body></html>", 200, "did not load"),
    (SENT, 200, "did not draw itself"),                          # the title is the server's only because nothing ran
    (shown(body='<p role="status">Loading</p>'), 200, "no heading"),
    (shown(body="<h1>This page did not finish loading</h1>"), 200, "did not finish loading"),
    (shown(), 503, "answers 503"),
])
def test_a_page_that_does_not_load_is_not_checked_and_never_passed(monkeypatch, drawn, status, why):
    a = run(monkeypatch, drawn, status)
    assert len(a.problems) == 1 and "NOT CHECKED" in a.problems[0][2] and why in a.problems[0][2]
    assert "**not checked**" in a.report_drawn() and "same" not in a.report_drawn()


def test_the_pages_are_opened_one_after_another_as_a_bot(monkeypatch):
    from finlit.visits import BOT
    assert BOT.search(audit.CHROME_UA)   # so they are not counted as visitors
    now = most = 0

    async def chrome(_url):
        nonlocal now, most
        now += 1
        most = max(most, now)
        await asyncio.sleep(0.005)
        now -= 1
        return shown()

    class Client:
        async def get(self, _url, **_):
            assert now == 0   # nor beside another request of the audit
            return SimpleNamespace(status_code=200, text=SENT)

    monkeypatch.setattr(audit, "chrome_dom", chrome)
    a = audit.Audit("http://x", 2, 12, pause=0)
    asyncio.run(a.drawn(Client()))
    assert most == 1 and [r["path"] for r in a.findings["drawn"]] == ["/", "/stocks/TCS", "/funds/120586", "/about", "/glossary", "/learn"] and a.problems == []


def test_chrome_that_is_missing_fails_or_hangs_gives_the_reason(monkeypatch, tmp_path):
    def exe(text):
        f = tmp_path / "chrome"
        f.write_text("#!/bin/sh\n" + text)
        f.chmod(0o755)
        monkeypatch.setenv("CHROME", str(f))
        return asyncio.run(audit.chrome_dom("http://x/p"))

    assert exe('for a; do :; done; echo "<html>$a</html>"') == "<html>http://x/p</html>\n"
    with pytest.raises(RuntimeError, match="code 3"):
        exe("exit 3")
    monkeypatch.setattr(audit, "CHROME_S", 0.2)
    with pytest.raises(RuntimeError, match="not loaded within"):
        exe("exec sleep 20")
    monkeypatch.delenv("CHROME")
    monkeypatch.setattr(audit.shutil, "which", lambda _x: None)
    with pytest.raises(RuntimeError, match="no Chrome"):
        asyncio.run(audit.chrome_dom("http://x/p"))
