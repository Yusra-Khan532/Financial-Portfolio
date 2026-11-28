"""Task #466 (28 Nov 2026, "resolve the issue of concall monitor"): the AI Summary of a call showed Cloudflare's own words ("The origin web server
returned an invalid or incomplete response to Cloudflare...") instead of FinLit's reason. Cloudflare, in front of the server, puts its own page in place
of any 502 or 504 the server sends; the summary and the presentation's file answered 502 when the exchange did not give the file or the summary could not
be written. They now answer 503 with Retry-After (passed through to the page), and the presentation's frame gets a short page that says why and links
the exchange's own copy."""

import dataclasses
import re
from pathlib import Path

import pytest

from finlit.concall import api as A
from finlit.concall import service as S
from test_auth import app, new_client, signed_in  # noqa: E402,F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)
from test_concall_278 import LETTERS, _seed

LINK = "https://nsearchives.nseindia.com/corporate/RELIANCE_tr.pdf"


def test_no_concall_route_answers_a_status_cloudflare_replaces():
    src = Path(A.__file__).read_text(encoding="utf-8")
    code = "\n".join(line.split("#", 1)[0] for line in src.splitlines())      # comments may name the codes
    assert not re.search(r"\b(502|504)\b", code), "Cloudflare shows its own page for a 502/504 from the server: answer 503 instead"


async def _ready(app, monkeypatch):
    await _seed(app)

    async def pages_of(link):
        return [p.replace("{up}", "November 30, 2026") for p in LETTERS.get(link, ["No call."])]
    await S.run(app.state.store, pages_of=pages_of)
    from finlit.ask import docstore

    async def no_pages(store, link):
        return []
    monkeypatch.setattr(docstore, "get_pages", no_pages)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key=app.state.settings.anthropic_api_key or "test-key")


@pytest.mark.integration
async def test_the_exchange_not_giving_the_file_is_a_503_with_the_reason_and_no_summary_used(app, monkeypatch):
    await _ready(app, monkeypatch)
    from finlit.ask import pages as P

    async def refused(*a, **k):
        raise P.DamagedFile(LINK)
    monkeypatch.setattr(P, "_read_pages", refused)
    gold = await signed_in(app, "cc466a@example.com", plan="gold")
    r = await gold.post("/api/concalls/summary", json={"link": LINK})
    assert r.status_code == 503 and r.headers["retry-after"] == A.RETRY_AFTER and r.headers["cache-control"] == "no-store"
    body = r.json()["detail"]
    assert body["status"] == "not_given" and "none of your summaries was used" in body["detail"]


@pytest.mark.integration
async def test_a_summary_that_could_not_be_written_is_a_503_and_the_summary_is_given_back(app, monkeypatch):
    await _ready(app, monkeypatch)
    from finlit.ask import pages as P

    async def pages(*a, **k):
        return ["Page one: revenue grew 12%."], None
    monkeypatch.setattr(P, "_read_pages", pages)

    async def broken(request, row, pages, name):
        raise RuntimeError("the model did not answer")
    monkeypatch.setattr(A, "_write_summary", broken)
    gold = await signed_in(app, "cc466b@example.com", plan="gold")
    r = await gold.post("/api/concalls/summary", json={"link": LINK})
    assert r.status_code == 503 and r.headers["retry-after"] == A.RETRY_AFTER
    assert r.json()["detail"]["status"] == "not_written"
    from finlit.ask import quota
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE email = $1", "cc466b@example.com")
    assert await quota.used(app.state.store.pool, uid, quota.month_of(), "summary") == 0      # given back


@pytest.mark.integration
async def test_the_presentation_frame_says_why_and_links_the_exchange_when_the_file_is_not_given(app, monkeypatch):
    await _seed(app)

    async def pages_of(link):
        return [p.replace("{up}", "November 30, 2026") for p in LETTERS.get(link, ["No call."])]
    await S.run(app.state.store, pages_of=pages_of)
    from finlit.earnings import transcripts as T

    async def pdf(self, url, cap=None):
        raise T.FetchFailed("HTTP 404")
    monkeypatch.setattr(T.Fetcher, "pdf", pdf)
    r = await new_client(app).get("/api/concalls/file", params={"link": LINK})
    assert r.status_code == 503 and r.headers["content-type"].startswith("text/html") and r.headers["retry-after"] == A.RETRY_AFTER
    csp = r.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "frame-ancestors 'self'" in csp and r.headers["x-frame-options"] == "SAMEORIGIN"
    import base64
    import hashlib
    style = re.search(r"<style>(.*?)</style>", r.text).group(1)        # the one inline style is the one the policy's hash allows
    assert f"'sha256-{base64.b64encode(hashlib.sha256(style.encode()).digest()).decode()}'" in csp and "unsafe-inline" not in csp
    from html import unescape
    assert "did not give this file to FinLit just now (the exchange's site says the file is not there)" in unescape(r.text) and "HTTP 404" not in r.text
    assert f'href="{LINK}" target="_blank" rel="noopener noreferrer"' in r.text and "<script" not in r.text


def test_the_frame_page_escapes_what_it_shows():
    page = A._not_given_page('https://nsearchives.nseindia.com/x.pdf?a="><script>', "<b>bad</b>")
    assert "<script" not in page and "&lt;b&gt;bad&lt;/b&gt;" in page and "&quot;&gt;&lt;script&gt;" in page


def test_the_frame_page_reason_is_finlits_own_words_never_the_fetchers_message():
    """CodeQL 133: the fetcher's message (a network error's class, a host, a robots.txt path, a status line) stays in the server log only."""
    from finlit.earnings import transcripts as T
    cases = {
        T.Blocked("nsearchives.nseindia.com refused the request (403)"): "the exchange's site turned the request away",
        T.Blocked("robots.txt disallows /corporate/secret.pdf"): "the exchange's site turned the request away",
        T.FetchFailed("HTTP 404"): "the exchange's site says the file is not there",
        T.FetchFailed("HTTP 502"): "the exchange's site answered with an error",
        T.FetchFailed("not a PDF"): "the exchange's site sent a page instead of the PDF",
        T.FetchFailed("the file is larger than the cap"): "the file is larger than FinLit opens",
        T.FetchFailed("network: ConnectTimeout"): "the exchange's site did not answer",
        T.FetchFailed("host is not an exchange archive"): "the exchange's site did not answer",
    }
    for exc, want in cases.items():
        got = A._plain_reason(exc)
        assert got == want, (exc, got)
        page = A._not_given_page("https://nsearchives.nseindia.com/x.pdf", got)
        for leak in ("ConnectTimeout", "robots.txt", "refused the request", "HTTP 502", "nseindia.com refused", "/corporate/"):
            assert leak not in page


@pytest.mark.integration
async def test_a_newline_in_the_link_cannot_forge_a_log_line(app, monkeypatch, caplog):
    """CodeQL 134-137: the link and the fetcher's message are logged with their line breaks taken out, so a crafted link writes one line."""
    import logging

    from finlit.earnings import transcripts as T

    async def doc_row(request, link, kinds):
        return {"link": link}

    async def pdf(self, url, cap=None):
        raise T.FetchFailed("HTTP 404\nFORGED fetcher line")
    monkeypatch.setattr(A, "_doc_row", doc_row)
    monkeypatch.setattr(T.Fetcher, "pdf", pdf)
    caplog.set_level(logging.INFO, logger=A.log.name)
    r = await new_client(app).get("/api/concalls/file", params={"link": "https://nsearchives.nseindia.com/x.pdf\nFORGED link line"})
    assert r.status_code == 503
    lines = [rec.getMessage() for rec in caplog.records if "not given for" in rec.getMessage()]
    assert lines and all("\n" not in m and "\r" not in m for m in lines)
