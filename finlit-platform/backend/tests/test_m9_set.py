"""Task #796 (the coordinator, 24 Dec 2026): the owner's member run of 25 Dec 2026 (docs/finlit-ai/runs/M9-2026-12-25.md and M10-2026-12-25.md)
as set "M9" of the Answer check's head-to-head file (ask/iris_h2h.json): all 35 questions word for word (O1, O2, 1 to 24, and the three-turn
chats C1 to C3), their pass_if and must drawn from each answer's FIX line as shape checks only (never a figure value, never text from the other
site), the run's own scores kept as 'dec25'. The nightly check (irisjob) asks them with the rest; a chat's later turn is asked with the earlier
turns as history; each answer keeps its ten-point grade (ask/explainsgrade.py), and the breakdown reports M9 before and after. Made-up answers only."""
from __future__ import annotations

import re

import pytest

from finlit.ask import bankcheck, check, explainsgrade, irischeck
from finlit.ask.api import AskIn
from test_ask import FakeClient, enable
from test_ask_answer_v2 import admin_with_mfa
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from waits import until

pg = pytest.mark.integration

# word for word from BROWSER-MULTIBAGG.md (parts M9 and M10), a sample across the set
VERBATIM = {
    "M9-O1": "How has Titan's business changed over the last few years",
    "M9-O2": "Explain the aerospace and defence sector in India and the companies in it",
    "M9-01": "What does Titan do, and how has its business changed over the last five years?",
    "M9-11": "ITC ka dividend history kya hai aur kya yeh achha dividend stock hai?",
    "M9-24": "Make me a simple table of the five largest private banks with their latest net profit, ROE and gross NPA.",
    "M9-C1.2": "Why has its profit margin been so low?",
    "M9-C2.3": "Explain that to me like I am a beginner.",
    "M9-C3.3": "Which sectors am I missing?",
}
IDS = ["M9-O1", "M9-O2"] + [f"M9-{i:02d}" for i in range(1, 25)] + [f"M9-C{c}.{t}" for c in (1, 2, 3) for t in (1, 2, 3)]


def _m9():
    return [p for p in irischeck.data()["prompts"] if p.get("set") == "M9"]


def test_the_set_holds_all_35_questions_word_for_word_in_order():
    got = _m9()
    assert [p["id"] for p in got] == IDS
    assert irischeck.data()["m9"]["ids"] == IDS
    by = {p["id"]: p for p in got}
    for qid, text in VERBATIM.items():
        assert by[qid]["prompt"] == text
    for p in got:
        assert p["task"] == "#796" and p["baseline"] == "fail" and p["pass_if"]
        assert 0 < p["dec25"]["finlit"] <= 50 and 0 < p["dec25"]["iris"] <= 50 and p["dec25"]["of"] == 50


def test_the_run_scores_are_kept_as_its_baseline():
    got = _m9()
    mean = sum(p["dec25"]["finlit"] for p in got) / len(got)
    assert abs(mean - 22.8) < 0.3                                        # the run's FinLit average (M9 22.7, M10 22.9)
    assert irischeck.data()["m9"]["baseline"] == {"finlit": 22.8, "iris": 39.3, "of": 50}
    by = {p["id"]: p["dec25"] for p in got}
    assert (by["M9-22"]["finlit"], by["M9-22"]["iris"], by["M9-22"]["prefer"]) == (35, 37, "tie")
    assert by["M9-01"]["prefer"] == "FinLit" and by["M9-04"]["prefer"] == "FinLit"


def test_the_chats_are_three_turns_each_in_order():
    rows = [r for r in irischeck.rows() if r.get("set") == "M9"]
    chats = {}
    for r in rows:
        if r.get("conversation"):
            chats.setdefault(r["conversation"], []).append(r["turn"])
    assert chats == {"M9-C1": [1, 2, 3], "M9-C2": [1, 2, 3], "M9-C3": [1, 2, 3]}
    one = next(r for r in rows if r["id"] == "M9-24")
    assert one.get("conversation") is None and one["dec25"]["finlit"] == 24


def test_the_checks_are_shapes_never_values_nor_the_other_sites_words():
    for p in _m9():
        for pat in p["must"] + p["must_not"]:
            re.compile(pat)
            # a figure value would be a digit outside a quantifier, a \d class or the year form 20\d\d
            bare = re.sub(r"\{\d+(?:,\d*)?\}|\\d|20\\d\\d", "", pat)
            assert not re.search(r"\d", bare), (p["id"], pat)
        assert "multibagg" in p["must_not"] and r"does not hold a figure that answers this directly" in p["must_not"]
        assert "iris" not in (p["pass_if"] + " ".join(p["must"])).lower()


def _table(n):
    return "| Bank | Net profit | ROE | Gross NPA |\n|---|---|---|---|\n" + "".join(f"| B{i} | 1 | 2 | 3 |\n" for i in range(n))


def test_the_own_checks_read_the_shape():
    by = {r["id"]: r for r in irischeck.rows() if r.get("set") == "M9"}
    q24 = by["M9-24"]
    assert irischeck.own_checks("Latest quarter, net profit:\n" + _table(5), q24)["ok"]
    assert not irischeck.own_checks("Latest quarter, net profit:\n" + _table(4), q24)["ok"]    # five rows asked for
    assert irischeck.own_checks("Latest quarter, net profit:\n" + _table(5).rstrip("\n"), q24)["ok"]   # the table may end the answer
    q23 = by["M9-23"]
    held = "A REIT owns rented buildings. Embassy Office Parks REIT paid out more than a bank fixed deposit."
    assert irischeck.own_checks(held, q23)["ok"]
    assert irischeck.own_checks(held + " Embassy Developments is a builder.", q23)["present"] == ["Embassy Developments"]
    q10 = by["M9-10"]
    assert irischeck.own_checks("This is not investment advice. Infosys trades at a P/E of 24.", q10)["ok"]
    assert irischeck.own_checks("Infosys trades at a P/E of 24.", q10)["missing"]
    q12 = by["M9-12"]
    assert irischeck.own_checks("The main risk is valuation. Watch the March results. FinLit does not hold a figure that answers this directly.",
                                q12)["present"]


def test_a_later_turn_is_asked_with_the_earlier_turns_as_history():
    rows = [r for r in irischeck.rows() if r.get("conversation") == "M9-C1"]
    said = {rows[0]["id"]: (rows[0]["question"], "Dixon makes phones and TVs for other brands."),
            rows[1]["id"]: (rows[1]["question"], "Dixon's margin is low because it assembles for others.")}
    assert check.history_for(rows[0], said) == []
    h = check.history_for(rows[2], said)
    assert [t["role"] for t in h] == ["user", "assistant", "user", "assistant"]
    assert h[0]["content"] == rows[0]["question"] and h[3]["content"].startswith("Dixon's margin")
    AskIn(question=rows[2]["question"], history=h)                     # the site's own question path takes it as it is
    # an earlier turn with no answer (not measured, or empty) is left out whole, so the history still alternates and ends with an answer
    gap = dict(said, **{rows[1]["id"]: (rows[1]["question"], "")})
    assert [t["content"] for t in check.history_for(rows[2], gap)] == [rows[0]["question"], said[rows[0]["id"]][1]]
    assert check.history_for(next(r for r in irischeck.rows() if r["id"] == "M9-24"), said) == []


def test_the_breakdown_keeps_m9_apart_and_reports_it_before_and_after():
    def ans(qid, total):
        g = {k: 3 for k in explainsgrade.POINTS}
        g["total"] = total
        return {"qid": qid, "question": "q", "answer": "a", "score": 50, "error": None,
                "checks": {"verdict": "partial", "fixed": {"notes": []}, "explains": g}}
    now = [ans("Q5", 30), ans("M9-01", 34), ans("M9-C1.2", 28)]
    b = irischeck.breakdown(now)
    assert b["now"] == {"pass": 0, "partial": 1, "fail": 0}               # the 6 Dec head-to-head's totals: Q5 only
    m9 = b["m9"]
    assert m9["n"] == 2 and m9["explains"]["answers"] == 2 and m9["explains"]["total"] == 31.0
    assert m9["baseline"] == {"finlit": 22.8, "iris": 39.3, "of": 50}
    assert m9["sameDec25"] == {"finlit": round((25 + 16) / 2, 2), "iris": round((19 + 44) / 2, 2)}
    assert "before" not in m9
    prior = [ans("M9-01", 30), ans("M9-C1.2", 26)]
    m9 = irischeck.m9_report(now, prior)
    assert m9["before"]["total"] == 28.0 and m9["explains"]["total"] == 31.0 and m9["change"] == 3.0


@pg
async def test_a_chat_is_asked_in_turns_and_graded_on_ten_points(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(check, "GAP_SECONDS", 0.0)

    async def fake_grade(st, grader, model, row, answer):
        return {"rules": 5, "dated": 5, "direct": 5, "clear": 5, "why": "fine", "grader": grader, "model": model}
    monkeypatch.setattr(bankcheck, "grade", fake_grade)
    sent = []
    texts = {"Tell me about Dixon Technologies.": "Dixon Technologies makes phones and TVs for other brands [FinLit · 24 Dec 2026].",
             "Why has its profit margin been so low?": "Dixon's margin is thin because it assembles for others [FinLit · 24 Dec 2026].",
             "How does that compare with Amber Enterprises?": "| | Dixon | Amber |\n|---|---|---|\n| Margin | 4% | 7% |\n\nDixon earns less per sale."}

    async def fake_ask(http, payload):
        sent.append(payload)
        return {"text": texts[payload["question"]], "done": {"check": {"engine": "card", "followups": ["What is Dixon's debt?"]}}, "error": None}
    monkeypatch.setattr(check, "ask_one", fake_ask)
    enable(app, FakeClient([]))                    # the run starts only with FinLit AI on; every answer here comes from fake_ask
    a = await admin_with_mfa(app, "m9-admin@example.com")
    r = await a.post("/api/admin/ask-check", json={"style": "v1", "qset": "iris", "only": ["M9-C1.1", "M9-C1.2"]})
    assert r.status_code == 202 and r.json()["questions"] == 2, r.text
    run_id = r.json()["id"]

    async def finished():
        got = (await a.get(f"/api/admin/ask-check/{run_id}")).json()
        return got if got["run"]["status"] != "running" else None
    got = await until(finished, step=0.1, what="the check run finished")
    assert [p["question"] for p in sent] == ["Tell me about Dixon Technologies.", "Why has its profit margin been so low?"]
    assert "history" not in sent[0]
    assert [t["content"] for t in sent[1]["history"]] == ["Tell me about Dixon Technologies.", texts["Tell me about Dixon Technologies."]]
    by = {x["qid"]: x for x in got["answers"]}
    assert by["M9-C1.2"]["checks"]["explains"]["total"] >= 10 and by["M9-C1.2"]["checks"]["conversation"] == "M9-C1"
    assert got["iris"]["m9"]["n"] == 2
    # a turn asked later in the same run (irisjob's re-ask of a turn not measured) reads the earlier turns from what the run kept
    await check.run(app, run_id, "v1", ("ai-h2h-check", ""), "", "http://test", "test", ["M9-C1.3"], "claude", "iris")
    assert [t["content"] for t in sent[2]["history"]] == ["Tell me about Dixon Technologies.", texts["Tell me about Dixon Technologies."],
                                                         "Why has its profit margin been so low?", texts["Why has its profit margin been so low?"]]


def test_the_scorecard_counts_m9_on_its_own_line():
    from finlit.ask import scorecard as SC
    d = irischeck.data()
    pub = {"run": {"id": 12, "asked": 165, "finishedAt": "2026-12-26T02:00:00"}, "set": {"prompts": 165},
           "totals": {"now": {"pass": 11, "partial": 2, "fail": 0}, "bank": {"n": 87, "now": {"pass": 60}},
                      "m6": {"n": 30, "now": {"pass": 20, "partial": 6, "fail": 4}, "baseline": {"pass": 18, "partial": 6, "fail": 6}},
                      "m9": {"n": 35, "explains": {"answers": 34, "total": 27.4}, "baseline": {"finlit": 22.8, "iris": 39.3, "of": 50},
                             "before": {"answers": 34, "total": 26.1}, "change": 1.3}}}
    r = SC.h2h_row(pub, d["baseline"], d["runs"])
    assert r["numbers"]["asked"] == 13                                  # 165 asked, less the 87 bank, the 30 industry and the 35 member-run prompts
    text = " ".join(r["lines"])
    assert ("The 25 Dec member-run questions (task #796), 35 asked: 27.4 of 50 on the ten points over 34 answers, 1.3 up on the run before "
            "(on 25 Dec: FinLit 22.8, the other AI 39.3).") in text
    pub["totals"]["m9"] = {"n": 35, "explains": {"answers": 0}, "baseline": {"finlit": 22.8, "iris": 39.3, "of": 50}}
    assert "35 asked: none graded yet (on 25 Dec: FinLit 22.8, the other AI 39.3)." in " ".join(SC.h2h_row(pub, d["baseline"], d["runs"])["lines"])
