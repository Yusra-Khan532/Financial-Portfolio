"""scripts/explain_reach.py: what FinLit AI's general explanation would build from, for the content lanes to run before handing in (OWN-AI)."""
import importlib.util
from pathlib import Path

from finlit.ask import general as G

spec = importlib.util.spec_from_file_location("explain_reach", Path(__file__).resolve().parents[1] / "scripts" / "explain_reach.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

STOP = {"doc_id": "K900", "name": "Zorvane orders: what they do", "slug": "/learn/knowledge/trading/zorvane", "level": "knowledge",
        "synonyms": ["zorvane", "zorvane order"]}     # a made-up term, so that no Glossary entry or page can ever hold it


def test_each_verdict_on_the_learn_index_and_glossary_in_this_checkout(monkeypatch):
    assert R.reach("What is EPS?")["verdict"] == "CARD"                                   # the definition card answers first
    got = R.reach("What is the difference between a stock and a bond?")
    assert got["verdict"] == "SIDES" and got["found"] == "Stock (share) | Bond"
    assert R.reach("What is the difference between a zorvane and a velvet ladder?")["verdict"] == "NOTHING"   # (profit and cash flow: both
                                                                                                          # Glossary entries since #2735)
    assert R.reach("Why is the stock market down today?")["verdict"] == "-"               # today's news is data, not an explanation
    assert R.reach("What is a zorvane order?")["verdict"] == "NOTHING"
    monkeypatch.setattr(G, "learn_pages", lambda: [STOP])                                 # a new page with its synonyms: now reached
    got = R.reach("What is a zorvane order?")
    assert got["verdict"] == "PAGE" and got["found"].startswith("K900 ")


def test_the_list_file_runs_whole_and_counts_every_row(capsys):
    rows = R.read_questions(R.QUESTIONS)
    assert len(rows) == 161 and len({r["id"] for r in rows}) == 161
    assert R.main([]) == 0
    tail = capsys.readouterr().out.strip().splitlines()[-1]
    assert tail.endswith("of 161") and sum(int(x.split()[-1]) for x in tail.split(" · ")[:-1]) == 161


def test_a_wider_shape_never_turns_nothing_held_into_a_loose_page():
    for q in ("How do I file a complaint against a broker or company through SCORES?",          # its page (K194) is not written yet
              "How do banks react when the RBI changes rates?",
              "How do I transfer shares from one demat account to another?"):   # in place of the first-share question (B98, #2763, answers it)
        assert R.reach(q)["verdict"] == "NOTHING", q
    assert R.reach("How do Gulf economies' sovereign wealth funds invest in India and abroad?")["verdict"] in ("NOTHING", "-")
