"""The BPO/KPO deep report's source for RPSG Ventures' 53.66% holding in Firstsource Solutions (task #909, #2564).

A company's own site is never the source of a number. RPSG Ventures' annual report, on its own site, stays cited for the statement that
Firstsource is its subsidiary, but the 53.66% comes from a filing FinLit holds: the promoter holding in Firstsource's shareholding filing of
30 Sep 2026, which the report's own ownership table quotes. #2505 meant to make this change and merged without it (the edit was never
committed), so this test pins the line: a lost edit fails here instead of passing unnoticed.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "backend" / "finlit" / "learn" / "data" / "deep" / \
    "A-B-services--commercial-services-supplies--business-process-outsourcing-knowledge-process-outsourcing.json"


def _text(h: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h or "")).split())


def _sections() -> dict:
    return {s["key"]: s for s in json.loads(DOC.read_text())["sections"]}


def _rpsg_source_line() -> str:
    meth = _sections()["meth"]["body_html"]
    items = [i for i in re.findall(r"<li>(.*?)</li>", meth, re.S) if "RPSG Ventures, Annual Report" in _text(i)]
    assert len(items) == 1, f"expected one RPSG annual-report source line in the method, found {len(items)}"
    return items[0]


def test_rpsg_holding_is_cited_to_firstsources_shareholding_filing():
    line = _text(_rpsg_source_line())
    assert "the 53.66% holding is the promoter holding in Firstsource's shareholding filing of 30 Sep 2026" in line, line
    assert "its 53.66% holding in Firstsource Solutions" not in line, "the holding is cited to RPSG's own site again"


def test_rpsg_annual_report_backs_only_the_subsidiary_statement():
    line = _rpsg_source_line()
    hosts = [urlparse(h).hostname or "" for h in re.findall(r'href="([^"]+)"', line)]
    assert any(h == "rpsgventuresltd.com" or h.endswith(".rpsgventuresltd.com") for h in hosts), \
        f"the annual report link is kept (a known warning), not removed: {hosts}"
    assert "Firstsource Solutions as its subsidiary" in _text(line)


def test_the_filing_figure_matches_the_reports_own_ownership_table():
    # the figure the source line credits to the filing is the one the report's ownership section gives for Firstsource at 30 Sep 2026
    body = " ".join(_text(s.get("body_html")) for s in _sections().values())
    assert re.search(r"At 30 Sep 2026 promoters held 53\.66% of Firstsource", body), "ownership table no longer gives 53.66% for Firstsource"
