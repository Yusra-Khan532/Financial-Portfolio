"""Task #565 (6 Dec 2026): FinLit AI's written answers a month follow the plan, as the Plans page states them (landing goliveData PLANS, the
"FinLit AI" row): Combined 60, Gold 100, Platinum 300 (Gold 500 and Platinum 1000 since the owner's 22 Dec 2026 figures, task #875). The allowance used to read only the access tier, where Platinum opens Gold (100) and
Combined opens Silver (50)."""

import json
import re
from pathlib import Path

from finlit.ask import quota
from finlit.auth.entitlements import AI_QUESTIONS_BY_PLAN, TIER_OF
from finlit.auth.service import Ctx

PLANS_JS = Path(__file__).resolve().parents[2] / "frontend" / "src" / "landing" / "goliveData.js"


def ctx(key: str, **kw) -> Ctx:
    return Ctx(plan=TIER_OF[key], plan_key=key, **kw)


def test_each_plan_gets_the_questions_the_plans_page_states():
    got = {k: quota.allowance(ctx(k)) for k in ("free", "mfetf", "equity", "combined", "gold", "platinum")}
    assert got == {"free": 0, "mfetf": 0, "equity": 0, "combined": 60, "gold": 500, "platinum": 1000}   # task #875: one-area plans 0 (#621's decision); the owner's 22 Dec figures


def test_summaries_and_administrators_are_unchanged():
    assert [quota.allowance(ctx(k), "summary") for k in ("free", "combined", "gold", "platinum")] == [0, 10, 10, 10]
    assert quota.allowance(ctx("platinum", role="admin")) == 1000                      # task #875 (22 Dec 2026): an administrator counts as Platinum (was Gold's 100)
    assert quota.allowance(ctx("platinum", role="admin", extra={"view_as": "platinum"})) == 1000   # previewing Platinum shows Platinum's


def test_a_tier_without_written_answers_never_gets_some_from_the_plan_table():
    assert quota.allowance(Ctx(plan="basic", plan_key="platinum")) == 0                # an expired plan reads as the Basic tier


def test_the_figures_match_the_plans_page():
    """The Plans page's FinLit AI row, column by column (Free, Mutual Fund + ETF, Equity Portfolio, Gold, Platinum, Combined)."""
    src = PLANS_JS.read_text(encoding="utf-8")
    row = re.search(r'"n": "FinLit AI",.*?"v": (\[.*?\])', src, re.S)
    assert row, "the Plans page's FinLit AI row was not found"
    v = json.loads(row.group(1))
    per = dict(zip(("free", "mfetf", "equity", "gold", "platinum", "combined"), v))
    for key, n in AI_QUESTIONS_BY_PLAN.items():
        assert per[key] == (f"{n:,} questions a month" if n else "N"), key       # task #875: 0 (the one-area plans) reads "N", not offered
