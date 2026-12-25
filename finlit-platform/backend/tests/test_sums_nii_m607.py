"""M6-07 (h2h run 6; the coordinator's queue for B3, 23 Dec 2026): "How did the banking industry's combined net interest income and profit grow in
the latest quarter, year on year?" The sums card (ask/ownreports.sums_card) answered with the Banks report's profit and its "Income." bullet:
interest earned and total income, which are not net interest income, so NII was in effect left out. Net interest income is now its own measure:
the card gives the bullet that states it when the report has one (AI-CONTENT is adding the combined NII line), and until then says plainly that
the combined NII is not held, beside what is held, with the section and its date."""
from __future__ import annotations

import json
import re

from finlit.ask import cards, ownreports as O
from test_own_reports_868 import BANKS, FakeConn, _day, _key_section

M6_07 = "How did the banking industry's combined net interest income and profit grow in the latest quarter, year on year?"


def test_net_interest_income_is_its_own_measure_never_the_income_line():
    assert O.asks_sum(M6_07)[2] == ["profit", "nii"]
    assert O.asks_sum("What is the combined NII of banks?")[2] == ["nii"]
    assert O.asks_sum("What was the total income of banks combined?")[2] == ["income"]
    assert O.asks_sum("What is the combined revenue and net interest income of banks?")[2] == ["income", "nii"]


def _conn(body_html=None):
    d, k = _key_section(BANKS)
    return d, FakeConn({"title": k["title"], "as_of": d["as_of"], "answer_line": k.get("lead") or "", "body_html": body_html or k["body_html"],
                        "access": "free", "slug": d["path"], "name": "Banks"})


async def test_m6_07_gives_the_profit_and_says_plainly_the_combined_nii_is_not_held():
    d, conn = _conn()
    c = await O.sums_card(conn, M6_07, ["free"])
    lines = c["text"].splitlines()
    cite = f"[FinLit Learn: Banks › Key highlights · {_day(d['as_of'])}]"
    assert any(x.startswith("- Profit. ") and O.FIGURE.search(x) and x.endswith(cite) for x in lines)
    assert lines[-1] == ("- Combined net interest income: not held in the Banks report's Key highlights; the report states the banks' interest "
                         f"earned and total income, which are not net interest income. {cite}")
    assert not any(x.startswith("- Income. ") for x in lines)                    # interest earned is never shown as NII
    assert cards.passes_guard(c) is not None


async def test_the_combined_nii_line_is_picked_up_once_the_report_has_it():
    _, k = _key_section(BANKS)
    nii = ("<li><b>Net interest income.</b> The 24 largest banks earned net interest income of ₹2,61,410 Cr in Jul–Sep 2026, up 9.8% on "
           "Jul–Sep 2025.</li>")
    _, conn = _conn(k["body_html"].replace("</ul>", nii + "</ul>", 1))
    c = await O.sums_card(conn, M6_07, ["free"])
    assert any(x.startswith("- Net interest income. The 24 largest banks earned net interest income of ₹2,61,410 Cr") for x in c["text"].splitlines())
    assert "not held" not in c["text"]


async def test_only_nii_asked_and_not_held_gives_no_half_card():
    _, conn = _conn()
    assert await O.sums_card(conn, "What is the combined NII of banks?", ["free"]) is None
