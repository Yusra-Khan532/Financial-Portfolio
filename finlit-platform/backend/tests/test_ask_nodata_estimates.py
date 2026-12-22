"""21 Dec 2026 (B3, launch): FinLit keeps no analysts' estimates; a question about them gets the fixed, honest reply without a model
(finlit/ask/nodata.py, wired in ask/api.py after the advice reply). Iris EST-03 and EST-17 failed at 35.2 with a model's reply."""
from __future__ import annotations

import pytest

from finlit.ask import advice, bankcheck, nodata, service


@pytest.mark.parametrize("q", ["How many analysts cover this stock, and how wide is the range of estimates?",
                               "How has the consensus estimate changed over the last 90 days?",
                               "How accurate have analyst target prices been for this stock in the past?",
                               "How many brokers cover Infosys?", "What is the street estimate for HDFC Bank profit?",
                               "Have there been earnings upgrades for TCS?", "What is the analyst consensus on Reliance?"])
def test_a_question_about_analysts_estimates_gets_the_fixed_reply(q):
    assert nodata.asks_estimates(q)


@pytest.mark.parametrize("q", ["What is the consensus for CPI this month?", "What do economists expect from the RBI's rate decision?",
                               "What did TCS management guide?", "What is TCS's revenue?", "Did the company beat its own guidance?", ""])
def test_the_economys_consensus_and_the_companys_own_guidance_are_not_this(q):
    assert not nodata.asks_estimates(q)


def test_a_price_target_stays_the_advice_reply():
    assert advice.advice_intent("What is TCS target price?") and not nodata.asks_estimates("What is TCS target price?")


def test_the_reply_is_honest_describes_and_never_reads_like_advice():
    r = nodata.reply_for("TCS")
    t = r["text"]
    assert t.startswith("FinLit does not keep analysts' estimates for TCS: no count of the analysts or brokers who cover a company")
    assert "promise tracker" in t and "never passes on a broker's call" in t
    assert not service.reads_like_advice(t) and not bankcheck.ADVICE.search(t)
    assert all(line.endswith("]") or line.endswith(":") for line in t.splitlines())
    assert r["pages"] == [{"to": "/stocks/TCS", "label": "TCS company report"}] and nodata.reply_for()["pages"] == []


# ------------------------------------------------------------------------------------------------ the endpoint
from test_ask import FakeClient, ask, enable  # noqa: E402
from test_auth import anon, app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pytest.mark.integration
async def test_an_estimates_question_gets_the_reply_without_the_model_and_is_not_counted(app):  # noqa: F811
    client = FakeClient([{"text": ["should never be asked"]}])
    enable(app, client)
    m = await signed_in(app, "nodata-est@example.com", plan="gold")
    r, ev = await ask(m, "How many analysts cover this stock, and how wide is the range of estimates?", symbol="TCS")
    assert r.status_code == 200, r.text
    assert "".join(d.get("text", "") for e, d in ev if e == "text") == nodata.reply_for("TCS")["text"]
    done = [d for e, d in ev if e == "done"][0]
    assert done["engine"] == "fixed" and done["fixed"] == "estimates" and done["counted"] is False
    assert client.calls == []                                                   # the model never saw it
    assert (await m.get("/api/ask/quota")).json().get("used", 0) == 0
    await m.aclose()
