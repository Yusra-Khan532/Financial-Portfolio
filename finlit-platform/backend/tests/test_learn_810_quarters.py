"""Task #810 (A3 batch 3): a growth rate only between quarters exactly a year (or a quarter) apart (Timken's stored quarters skipped Sep 2025,
so its "year on year" was against Jan-Mar 2025), and an unlisted company's own site is a source, not a warning."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit  # noqa: E402
import deep_report_facts  # noqa: E402


def test_quarters_a_year_and_a_quarter_apart():
    assert deep_report_facts.apart("Sep 2025", "Sep 2026", 12) and deep_report_facts.apart("Jun 2026", "Sep 2026", 3)
    assert not deep_report_facts.apart("Mar 2025", "Sep 2026", 12)          # Timken's five stored quarters
    assert not deep_report_facts.apart("Dec 2025", "Sep 2026", 3) and not deep_report_facts.apart("FY26", "Sep 2026", 12)


def _names_host(warning: str, host: str) -> bool:
    """The warning names this host as a whole word (not a substring of a longer name)."""
    return re.search(r"(?<![\w.-])" + re.escape(host) + r"(?![\w-])", warning) is not None


def test_an_unlisted_companys_own_site_is_its_source_not_a_warning():
    doc = {"doc_id": "A-I-capital-goods--industrial-products", "sections": [
        {"key": "cos", "title": "Company snapshots", "access": "paid", "layer": "quarterly", "lead": "",
         "body_html": '<p>Revenue ₹2,569 Cr in FY2025 (<a href="https://www.manjushreeindia.com/ar.pdf">annual report</a>).</p>'}]}
    facts = {"unlisted": {"companies": [{"key": "m", "site": "manjushreeindia.com"}]}}
    assert any(_names_host(w, "manjushreeindia.com") for w in deep_report_audit.site_checks(doc))
    assert not any(_names_host(w, "manjushreeindia.com") for w in deep_report_audit.site_checks(doc, facts))
