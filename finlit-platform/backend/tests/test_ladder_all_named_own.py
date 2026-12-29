"""OWN-AI (A12b's analysis of ai-h2h-check run 6, #873 M6-04): with no model, an answer read the cards of 2 companies at most, so "UltraTech,
Ambuja Cements and Shree Cement" left Shree out. Every company the question names is read, up to 5, together, within the time left."""
from __future__ import annotations

import json
import time

from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

from finlit.ask import api as ask_api, ladder


def _card(sym):
    return {"symbol": sym, "profile": {"name": sym.title() + " Ltd"}, "quote": {"price": 100.0, "asOf": "2026-12-22"},
            "keyMetrics": [{"key": "opm", "label": "Operating margin", "value": 14.0, "unit": "%", "period": "Q2 FY27"}]}


class GW:
    def __init__(self):
        self.cards = []

    async def json(self, path, params=None, **k):
        if path.startswith("/api/stocks/") or path.startswith("/api/company"):
            sym = path.rstrip("/").split("/")[-1].split("?")[0].upper()
            self.cards.append(sym)
            return _card(sym)
        return {"pieces": []}


def test_up_to_five_companies_are_read_and_the_learn_search_takes_as_many():
    assert ladder.CARD_READS == 5


async def test_three_companies_named_are_three_cards_read(monkeypatch):
    from finlit.ask import tools as T
    asked = []

    async def run(gw, name, args):
        asked.append((name, args.get("symbol")))
        return {"text": json.dumps({"tool": name, "asOf": "2026-12-22", "data": _card(args["symbol"])}), "error": False}
    monkeypatch.setattr(T, "run", run)
    q = "What is the realisation per tonne and cost per tonne for UltraTech Cement, Ambuja Cements and Shree Cement in the latest quarter?"
    reads = await ladder._quick_reads(GW(), q, ["ULTRACEMCO", "AMBUJACEM", "SHREECEM"], until=time.monotonic() + 5)
    assert [s for n, s in asked if n == "get_company_card"] == ["ULTRACEMCO", "AMBUJACEM", "SHREECEM"]
    lines, used = ladder.facts_of(reads, q)
    assert all(f"Source: FinLit's {s} company page" in "\n".join(lines) for s in ("ULTRACEMCO", "AMBUJACEM", "SHREECEM"))
    six = ["A", "B", "C", "D", "E", "F"]
    asked.clear()
    await ladder._quick_reads(GW(), "Compare A, B, C, D, E and F", six, until=time.monotonic() + 5)
    assert [s for n, s in asked if n == "get_company_card"] == six[:5]


@pg
async def test_with_no_key_the_answer_asks_for_every_company_named_up_to_the_card_reads(app, ingested, monkeypatch):  # noqa: F811
    limits = []
    real = ask_api.companies.named_in

    async def named_in(gw, question, limit=2, skip=None):
        limits.append(limit)
        return await real(gw, question, limit, skip)
    monkeypatch.setattr(ask_api.companies, "named_in", named_in)
    g = await signed_in(app, "allnamed@example.com", plan="gold")
    r, ev = await ask(g, "What are Reliance's revenue and profit?")
    assert r.status_code == 200 and ev[-1][1]["engine"] == "finlit-data"
    assert max(limits) >= 3 and ladder.CARD_READS in limits   # the no-key data path asks for every company named (three or more)
