"""OWN-AI (the owner's member run M9, 25 Dec 2026, Q6): "Why have Indian IT stocks moved the way they have over the last three months?" was
answered from one company's row. How an industry's shares moved is told by its Learn doc's "At a glance" lead (Sector Pulse, Sector
Rotation) and its growth drivers: a question on how an industry's stocks or shares moved, fell, rose or performed now reads those two leads.
A company's own move ("Why did TCS fall today?") and a question naming no industry are unchanged. Made-up figures."""
import pytest

from finlit.ask import ladder

IT = "/learn/sectors/information-technology/it-software"
GLANCE = "IT - Software has 160 listed companies; Sector Pulse reads \u201cCooling\u201d as of 20 Dec 2026; Sector Rotation places it \u201cBehind\u201d, rank 30 of 40."
DRIVERS = "AI work, large deals and the rupee at \u20b990 a dollar drove Jul\u2013Sep 2026 revenue up 10% at the largest reporters."
METHOD = {"doc": "IT - Software", "heading": "Method and sources (part 1)", "section": "Method and sources", "as_of": "2026-12-24",
          "text": "Company figures are FinLit data read on 24 Dec 2026.", "cite": "FinLit Learn: IT - Software \u203a Method and sources \u00b7 24 Dec 2026",
          "link": IT + "#src"}


class GW:
    def __init__(self):
        self.calls = []

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        if path == "/api/learn/ai":
            return {"found": True, "doc": "IT - Software", "as_of": "2026-12-24", "sections": [
                {"key": "glance", "section": "At a glance", "answer_line": GLANCE, "link": IT + "#glance"},
                {"key": "quarter", "section": "The latest quarter in numbers", "answer_line": "Revenue of the 23 largest reporters rose 10%.", "link": IT + "#quarter"},
                {"key": "drivers", "section": "Growth drivers", "answer_line": DRIVERS, "link": IT + "#drivers"}]}
        if path == "/api/learn/pieces":
            return {"pieces": [METHOD]}
        return {}


@pytest.mark.parametrize("q", [
    "Why have Indian IT stocks moved the way they have over the last three months?",       # M9 Q6, word for word
    "How have IT shares done this year?", "Why did IT stocks fall in November?", "Has the IT sector underperformed?"])
def test_an_industry_s_stock_move_names_its_glance_and_drivers(q):
    assert ladder.section_topics(q)[:2] == ["glance", "drivers"]


@pytest.mark.parametrize("q", ["Why did TCS fall today?", "How do IT companies make money?", "What moved the rupee?", "Which IT stocks are cheapest?"])
def test_other_questions_keep_their_topics(q):
    assert "glance" not in ladder.section_topics(q)


async def test_m9_q6_is_answered_with_the_industry_s_lead_and_drivers():
    gw = GW()
    got = await ladder.no_model(gw, "Why have Indian IT stocks moved the way they have over the last three months?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"][:400]
    assert "Sector Pulse reads" in got["text"] and "AI work, large deals" in got["text"], got["text"][:600]
    assert got["text"].index("Sector Pulse reads") < got["text"].index("AI work, large deals")
    assert ("/api/learn/ai", {"id": IT, "q": ""}) in gw.calls            # the question itself is never sent to the doc read
