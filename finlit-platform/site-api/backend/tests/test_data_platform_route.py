"""Part 13 (30 Nov 2026): the site backend reads FINEDGE_BASE_URL from the environment, never sends FinEdge's key to the FinLit Data platform, sends
the platform key only in the Authorization header, and asks the platform only when told to or once FinEdge has refused the key on three
different requests (FinEdge ends on 20 Dec 2026). Until then nothing changes."""
import os
import subprocess  # nosec B404 - runs this repository's own module with a test environment
import sys
from pathlib import Path

import pytest

from backend import server

FKEY, PKEY = "FINEDGE-SECRET-KEY-1234", "PLATFORM-SECRET-KEY-5678"


class Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


@pytest.fixture
def calls(monkeypatch):
    class Seen(list):
        answer: dict

    seen = Seen()

    def fake_get(url, params=None, headers=None, timeout=None, allow_redirects=True):
        seen.append({"url": url, "params": dict(params or {}), "headers": dict(headers or {}), "timeout": timeout, "redirects": allow_redirects})
        if url.startswith(server.DATA_PLATFORM_BASE_URL):
            return Resp(200, {"data": [{"source": "platform"}]})
        return Resp(*seen_answer["finedge"])

    seen_answer = {"finedge": (200, {"data": [{"source": "finedge"}]})}
    monkeypatch.setattr(server.requests, "get", fake_get)
    monkeypatch.setenv("FINEDGE_API_KEY", FKEY)
    monkeypatch.delenv("FINEDGE_ROUTE", raising=False)
    monkeypatch.setattr(server, "_finedge_refusals", {"paths": {}, "platform": False, "since": 0.0, "recheck": False})
    seen.answer = seen_answer
    return seen


def test_the_base_url_comes_from_the_environment():
    site_api = Path(__file__).resolve().parents[2]
    keep = ("MONGO_URL", "DB_NAME", "CMS_JWT_SECRET", "CMS_ADMIN_EMAIL", "CMS_ADMIN_PASSWORD_HASH", "RESEND_API_KEY", "CONTACT_RECIPIENT_EMAIL", "PATH", "HOME")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env.update(FINEDGE_BASE_URL="https://finedge.example.test/api/v1/", PYTHONPATH=f"{site_api}{os.pathsep}{site_api / 'backend'}")
    out = subprocess.run([sys.executable, "-c", "from backend import server; print(server.FINEDGE_BASE_URL)"], cwd=site_api, env=env,  # nosec B603
                         capture_output=True, text=True, timeout=120)
    assert out.stdout.strip().splitlines()[-1:] == ["https://finedge.example.test/api/v1"], out.stderr[-2000:]
    assert server.FINEDGE_BASE_URL == "https://data.finedgeapi.com/api/v1"      # unset: FinEdge as always


def test_nothing_changes_without_the_platform_key(calls, monkeypatch):
    monkeypatch.delenv("DATA_PLATFORM_API_KEY", raising=False)
    assert server._finedge_get_once("/company-profile/TCS") == {"data": [{"source": "finedge"}]}
    c = calls[0]
    assert c["url"] == "https://data.finedgeapi.com/api/v1/company-profile/TCS" and c["params"] == {"token": FKEY} and "Authorization" not in c["headers"]


def test_the_platform_gets_its_key_in_the_header_and_never_finedges(calls, monkeypatch):
    monkeypatch.setenv("DATA_PLATFORM_API_KEY", PKEY)
    monkeypatch.setenv("FINEDGE_ROUTE", "platform")
    assert server._finedge_get_once("/company-profile/TCS", {"token": "x", "a": 1}) == {"data": [{"source": "platform"}]}
    c = calls[0]
    assert c["url"] == "https://data.finlitventures.com/compat/finedge/v1/company-profile/TCS" and c["params"] == {"a": 1}
    assert c["headers"]["Authorization"] == f"Bearer {PKEY}" and c["redirects"] is False and c["timeout"] == 18
    assert FKEY not in repr(c) and PKEY not in c["url"]


def test_one_refused_endpoint_is_not_a_refused_key_but_three_are(calls, monkeypatch):
    monkeypatch.setenv("DATA_PLATFORM_API_KEY", PKEY)
    calls.answer["finedge"] = (403, {"message": "Invalid token"})  # type: ignore[attr-defined]
    for sym in ("A", "B", "C", "D"):                                                         # one endpoint the plan lacks, four companies
        with pytest.raises(server.HTTPException):
            server._finedge_get_once(f"/investor-call-transcripts/{sym}")
    assert not server._finedge_refusals["platform"]
    for i, path in enumerate(("/company-profile/TCS",)):
        with pytest.raises(server.HTTPException) as e:
            server._finedge_get_once(path)
        assert e.value.status_code == 403
    assert all(c["url"].startswith(server.FINEDGE_BASE_URL) for c in calls)
    with pytest.raises(server.HTTPException):
        server._finedge_get_once("/company-profile/INFY")                                    # the same endpoint again: still two
    assert server._finedge_get_once("/peers/TCS") == {"data": [{"source": "platform"}]}     # the third different endpoint: the key
    assert calls[-1]["url"].endswith("/compat/finedge/v1/peers/TCS") and "token" not in calls[-1]["params"]
    server._finedge_get_once("/dividend/TCS")
    assert calls[-1]["url"].startswith(server.DATA_PLATFORM_BASE_URL)                          # from then on, straight to the platform
    server._finedge_refusals["since"] -= server.PLATFORM_FALLBACK_HOLD_S + 1                  # an hour later FinEdge is tried again ...
    assert server._finedge_get_once("/dividend/TCS") == {"data": [{"source": "platform"}]}   # ... still refused: straight back, no error
    assert [c["url"].split("/v1")[0] for c in calls[-2:]] == [server.FINEDGE_BASE_URL.split("/v1")[0], server.DATA_PLATFORM_BASE_URL.split("/v1")[0]]
    server._finedge_refusals["since"] -= server.PLATFORM_FALLBACK_HOLD_S + 1
    calls.answer["finedge"] = (200, {"data": [{"source": "finedge"}]})                      # FinEdge answers again: back to FinEdge for good
    assert server._finedge_get_once("/dividend/TCS") == {"data": [{"source": "finedge"}]}
    assert server._finedge_refusals == {**server._finedge_refusals, "platform": False, "recheck": False, "paths": {}}
