"""Task #875 (22 Dec 2026, the coordinator's decisions): one source for the plan figures members see. The backend's enforced limits
(auth/entitlements.py) are exported to the frontend (frontend/src/landing/planLimits.json, by scripts/export_plan_limits.py); the plans table
and the account page read that file (frontend test planLimits875). An administrator counts as the top plan (Platinum's 1000 FinLit AI questions; the owner's 22 Dec 2026 figures: Gold 500, Platinum 1000)
unless previewing a plan with "view as"."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from finlit.ask import quota
from finlit.auth import entitlements as E

FILE = Path(__file__).resolve().parents[2] / "frontend" / "src" / "landing" / "planLimits.json"


def test_the_enforced_figures_per_plan():
    p = E.plan_limits()
    assert p["free"] == {"watchlists": 0, "watchlistStocks": 0, "aiQuestions": 0}
    assert p["mfetf"] == {"watchlists": 0, "watchlistStocks": 0, "aiQuestions": 0}            # watchlists need the equity area; no written answers (#621)
    assert p["equity"] == {"watchlists": 3, "watchlistStocks": 30, "aiQuestions": 0} and p["combined"] == {"watchlists": 3, "watchlistStocks": 30, "aiQuestions": 60}
    assert p["gold"] == {"watchlists": 50, "watchlistStocks": 1000, "aiQuestions": 500}
    assert p["platinum"] == {"watchlists": 50, "watchlistStocks": 1000, "aiQuestions": 1000}


def test_the_frontend_file_is_the_enforced_figures():
    assert json.loads(FILE.read_text(encoding="utf-8")) == {"plans": E.plan_limits(), "source": E.PLAN_LIMITS_SOURCE}


def test_every_plan_the_enforced_quota_the_file_and_the_plans_page_say_the_same():
    """The owner, 22 Dec 2026 (through the coordinator): the plans page, the account page and the enforced quota read the same figures for every
    plan. The quota a member of each plan is given (quota.allowance) equals plan_limits() and the frontend file; the plans page's FinLit AI row
    says that figure (the account page reads the file: frontend test planLimits875)."""
    import re
    shown = json.loads(FILE.read_text(encoding="utf-8"))["plans"]
    src = (FILE.parent / "goliveData.js").read_text(encoding="utf-8")
    row = json.loads(re.search(r'"n": "FinLit AI",.*?"v": (\[.*?\])', src, re.S).group(1))
    page = dict(zip(("free", "mfetf", "equity", "gold", "platinum", "combined"), row))
    for key in E.PLAN_KEYS:
        q = quota.allowance(_ctx(key))
        assert q == E.plan_limits()[key]["aiQuestions"] == shown[key]["aiQuestions"], key
        assert page[key] == (f"{q:,} questions a month" if q else "N"), key
    assert {k: quota.allowance(_ctx(k)) for k in E.PLAN_KEYS} == {"free": 0, "mfetf": 0, "equity": 0, "combined": 60, "gold": 500, "platinum": 1000}


def _ctx(plan_key, role="investor", view_as=None):
    return SimpleNamespace(plan=E.TIER_OF[plan_key], plan_key=plan_key, role=role, extra={"view_as": view_as} if view_as else {})


def test_an_administrator_counts_as_the_top_plan_and_a_preview_as_the_plan_previewed():
    assert quota.allowance(_ctx("platinum")) == 1000 and quota.allowance(_ctx("gold")) == 500 and quota.allowance(_ctx("combined")) == 60
    assert quota.allowance(_ctx("gold", role="admin")) == 1000                              # was Gold's 100 (the owner's counter, 20 Dec)
    assert quota.allowance(_ctx("gold", role="admin", view_as="gold")) == 500                # previewing Gold: Gold's figure
    assert quota.allowance(_ctx("equity")) == 0 and quota.allowance(_ctx("mfetf")) == 0       # the one-area plans: no written answers, like Free
    assert quota.allowance(_ctx("equity"), "summary") == E.LIMITS["silver"]["ai_summaries_per_month"]   # their AI summaries are unchanged
    assert quota.allowance(_ctx("free")) == 0 and quota.allowance(_ctx("gold", role="admin"), "summary") == E.LIMITS["gold"]["ai_summaries_per_month"]
    assert quota.status(quota.allowance(_ctx("gold", role="admin")), 5, date(2026, 12, 1))["limit"] == 1000


# ------------------------------------------------------------------------------------------------ a one-area member keeps what a Free member gets
from test_ask import ask, pg  # noqa: E402
from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pg
async def test_a_one_area_member_gets_the_cards_and_the_data_answer_exactly_as_a_free_member(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    for plan in (None, "equity", "mfetf"):                                       # Free first, then the two one-area plans
        m = await signed_in(app, f"oa875-{plan or 'free'}@example.com", plan=plan)
        r, ev = await ask(m, "What is ROE?")
        done = next(d for e, d in ev if e == "done")
        assert r.status_code == 200 and done["engine"] == "card", plan          # the Glossary card, no model
        r, ev = await ask(m, "Why did TCS fall today?")
        done = next(d for e, d in ev if e == "done")
        assert r.status_code == 200 and done["engine"] == "finlit-data" and done.get("upgrade") is True, plan   # FinLit's data, the upgrade note
        q = (await m.get("/api/ask/quota")).json()
        assert q["limit"] == 0 and q["used"] == 0, plan                         # nothing counted, nothing to count
        await m.aclose()


# ------------------------------------------------------------------------------------- no model names, no old figures (the coordinator, 22 Dec)
import re  # noqa: E402

from finlit.ask import ladder, opencards, service  # noqa: E402

NAMES = re.compile(r"\b(Claude|Anthropic|OpenAI|ChatGPT|GPT-?\d|Perplexity|Gemini|Llama|Mistral|Groq|Grok|Copilot)\b", re.I)


def test_finlit_ais_member_facing_notes_name_no_model_or_provider():
    """Answers run on FinLit's own AI or an outside one: the notes members read about FinLit AI and their plan name neither."""
    notes = [opencards.WRITTEN, opencards.NO_CARD_WRITTEN, ladder.FREE_NOTE, ladder.ALLOWANCE_NOTE, ladder.DATA_INTRO, ladder.DATA_INTRO_NO_MODEL,
             ladder.HAVE_INTRO, service.INCOMPLETE, service.CUT_SHORT, service.WITHDRAWN, service.ran_out([("get_company_card", {"symbol": "TCS"})])]
    notes += [service.disclaimer_for(k) for k in ("company", "general", "mine", "sector", "economy", None)]
    for n in notes:
        assert isinstance(n, str) and n.strip() and not NAMES.search(n), n


def test_the_old_100_and_300_a_month_are_gone_from_the_code_members_read():
    """The owner's 22 Dec figures (Gold 500, Platinum 1000): no member-facing 100 or 300 written answers a month is left in the backend or the
    frontend (the history in comments says "were 100 and 300", which this does not match)."""
    root = Path(__file__).resolve().parents[2]
    old = re.compile(r"\b(100|300) questions a month|\((100|300) a month\)|\"(100|300) a month\"|300 on Platinum|Gold includes 100 a month")
    files = [p for p in (root / "backend" / "finlit").rglob("*.py")]
    files += [p for p in (root / "frontend" / "src").rglob("*") if p.suffix in (".ts", ".tsx", ".js", ".json") and ".test." not in p.name]
    hits = [f"{p.relative_to(root)}: {m.group(0)}" for p in files for m in [old.search(p.read_text(encoding="utf-8", errors="ignore"))] if m]
    assert hits == []
