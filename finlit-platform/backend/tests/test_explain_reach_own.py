"""scripts/explain_reach.py: what FinLit AI's general explanation would build from, for the content lanes to run before handing in (OWN-AI)."""
import importlib.util
from pathlib import Path

from finlit.ask import general as G

spec = importlib.util.spec_from_file_location("explain_reach", Path(__file__).resolve().parents[1] / "scripts" / "explain_reach.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

STOP = {"doc_id": "K900", "name": "Stop-loss orders: what they do", "slug": "/learn/knowledge/trading/stop-loss", "level": "knowledge",
        "synonyms": ["stop loss", "stop-loss order"]}


def test_each_verdict_on_the_learn_index_and_glossary_in_this_checkout(monkeypatch):
    assert R.reach("What is EPS?")["verdict"] == "CARD"                                   # the definition card answers first
    got = R.reach("What is the difference between a stock and a bond?")
    assert got["verdict"] == "SIDES" and got["found"] == "Stock (share) | Bond"
    assert R.reach("What is the difference between profit and cash flow?")["verdict"] == "NOTHING"
    assert R.reach("Why is the stock market down today?")["verdict"] == "-"               # today's news is data, not an explanation
    assert R.reach("What is a stop-loss?")["verdict"] == "NOTHING"
    monkeypatch.setattr(G, "learn_pages", lambda: [STOP])                                 # a new page with its synonyms: now reached
    got = R.reach("What is a stop-loss?")
    assert got["verdict"] == "PAGE" and got["found"].startswith("K900 ")


def test_the_list_file_runs_whole_and_counts_every_row(capsys):
    rows = R.read_questions(R.QUESTIONS)
    assert len(rows) == 161 and len({r["id"] for r in rows}) == 161
    assert R.main([]) == 0
    tail = capsys.readouterr().out.strip().splitlines()[-1]
    assert tail.endswith("of 161") and sum(int(x.split()[-1]) for x in tail.split(" · ")[:-1]) == 161
