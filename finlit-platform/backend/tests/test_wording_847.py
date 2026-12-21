"""Task #847: the crawler copies of the Terms and the Global Desk pages say what the pages say (frontend/src/wording847.test.ts pins the pages):
the Terms name market data providers, not one provider (the data source changes over on 20 Dec 2026), and every reply box promises the same,
a person reads every message and the team usually replies within one working day."""
import re
from pathlib import Path

from finlit import seo_pages

ROOT = Path(__file__).resolve().parents[2]


def _lines(key):
    return [x for _, lines in seo_pages.TEXT[key].sections for x in lines]


def test_the_terms_crawler_copy_names_no_single_provider_and_matches_the_page():
    acc = dict(seo_pages.TEXT["legal/terms"].sections)["Accuracy"][0]
    assert acc.startswith("Figures come from company filings and market data providers") and not re.search(r"FinEdge|Upstox|Dhan|Data Platform", acc)
    legal = (ROOT / "frontend" / "src" / "pages" / "Legal.tsx").read_text(encoding="utf-8")
    assert '["Accuracy", "Figures come from company filings and market data providers.' in legal


def test_the_global_desk_crawler_copies_promise_the_same_reply_time_as_contact():
    for key in ("world/sources", "world/gauges", "contact"):
        assert any("usually replies within one working day" in x for x in _lines(key)), key
    text = " ".join(" ".join(_lines(k)) for k in seo_pages.TEXT)
    assert "two working days" not in text
