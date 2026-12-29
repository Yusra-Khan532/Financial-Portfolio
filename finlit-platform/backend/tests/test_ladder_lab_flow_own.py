"""OWN-AI B8 (the coordinator's go, 23 Dec 2026): with no model, a question about F&O stocks' open interest or build-up reads the Trading Lab's
Order Flow AS THE MEMBER. A member with a Lab grant gets the stocks described (price change, OI change, the snapshot's time, the source; never
a call); a Gold or Free member without a grant gets the line that the Lab is open by invitation, and nothing from the Lab (a visitor cannot
ask: /api/ask needs a sign-in)."""
from __future__ import annotations

import json

import pytest

from finlit import jsonx
from finlit.ask import ladder
from finlit.lab import flow as F
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_lab_access import admin_with_mfa

LONG = "Which F&O stocks are seeing long build-up today?"


def row(sym, name, chg, oi, build):
    return {"symbol": sym, "name": name, "changePct": chg, "oiChangePct": oi, "buildup": build, "agreement": {"score": 3, "of": 5}}


SNAP = {"ready": True, "tradeDay": "2026-12-23", "takenAt": "2026-12-23T11:42:05+05:30", "summary": {}, "lines": {},
        "stocks": [row("TATASTEEL", "Tata Steel", 2.41, 6.2, "long_buildup"), row("SBIN", "State Bank of India", 1.10, 11.8, "long_buildup"),
                   row("INFY", "Infosys", -1.9, 9.4, "short_buildup"), row("ITC", "ITC", 0.4, None, None)]}


# ------------------------------------------------------------------------------------------------ pure
@pytest.mark.parametrize("q, kinds", [
    (LONG, ["long_buildup"]),
    ("Which stocks have the biggest OI change today?", []),
    ("Any short covering in F&O stocks right now?", ["short_covering"]),
    ("Which stocks saw long build-up or short covering today?", ["long_buildup", "short_covering"]),     # TRD-10
    ("Show me the order flow", []),
])
def test_an_open_interest_question_reads_the_order_flow(q, kinds):
    assert ladder.flow_ask(q) == {"kinds": kinds}


@pytest.mark.parametrize("q", ["What is long build-up?", "What does short covering mean?", "What is the open interest in NIFTY options?",
                               "How did FIIs flow this week?", "What is TCS's P/E?"])
def test_a_term_or_another_subject_does_not(q):
    assert ladder.flow_ask(q) is None


def test_the_lines_are_the_build_up_asked_largest_oi_change_first_with_time_and_source_never_a_call():
    got = ladder.flow_lines({"kinds": ["long_buildup"]}, SNAP)
    assert got[0].startswith("- F&O stocks in long build-up (price up, open interest up), from FinLit's Order Flow at 11:42 IST on 2026-12-23")
    assert "never a call to trade" in got[0] and "finlitventures.com/lab/flow" in got[0]
    assert got[1:] == ["- State Bank of India (SBIN): price +1.10%, futures open interest +11.8%.",
                       "- Tata Steel (TATASTEEL): price +2.41%, futures open interest +6.2%."]
    every = ladder.flow_lines({"kinds": []}, SNAP)
    assert [x.split(" (")[0] for x in every[1:]] == ["- State Bank of India", "- Infosys", "- Tata Steel"]   # ITC: no OI, left out
    assert every[2].endswith(", short build-up.")
    assert not any(w in " ".join(every).lower() for w in ("buy", "sell", "should"))
    two = ladder.flow_lines({"kinds": ["long_buildup", "short_buildup"]}, SNAP)       # two build-ups asked: each stock says which
    assert two[0].startswith("- F&O stocks in long build-up (price up, open interest up) or short build-up (price down, open interest up)")
    assert two[1:] == ["- State Bank of India (SBIN): price +1.10%, futures open interest +11.8%, long build-up.",
                       "- Infosys (INFY): price -1.90%, futures open interest +9.4%, short build-up.",
                       "- Tata Steel (TATASTEEL): price +2.41%, futures open interest +6.2%, long build-up."]


def test_no_grant_a_failed_read_no_snapshot_and_none_in_the_build_up_are_each_said_so():
    assert ladder.flow_lines({"kinds": []}, None, "The Trading Lab is open by invitation. Ask the FinLit team for access.") == [ladder.FLOW_INVITE]
    assert ladder.flow_lines({"kinds": []}, None, "The Order Flow could not be loaded right now.") == [ladder.FLOW_UNREAD]
    assert ladder.flow_lines({"kinds": []}, {"ready": False, "reason": "The first snapshot is taken in the next market session."})[0].startswith(
        "- FinLit's Order Flow holds no snapshot for today yet; nothing is guessed. The first snapshot")
    assert ladder.flow_lines({"kinds": ["long_unwinding"]}, SNAP) == [
        "- FinLit's Order Flow at 11:42 IST on 2026-12-23 shows no F&O stock in long unwinding (price down, open interest down); nothing is "
        "guessed (finlitventures.com/lab/flow)."]


# ------------------------------------------------------------------------------------------------ the whole route, as members
@pg
async def test_a_granted_member_gets_the_stocks_and_gold_and_free_members_without_a_grant_the_invitation(app, ingested):  # noqa: F811
    await app.state.store.redis.set(F.LATEST_KEY, jsonx.dumps({k: v for k, v in SNAP.items() if k not in ("ready", "lines")}))
    admin = await admin_with_mfa(app, "lab-boss@example.com")
    granted = await signed_in(app, "lab-granted@example.com", plan="gold")
    assert (await admin.put("/api/admin/lab/grants", json={"email": "lab-granted@example.com"})).status_code == 200
    gold = await signed_in(app, "lab-gold@example.com", plan="gold")
    free = await signed_in(app, "lab-free@example.com", plan="free")
    texts, dones = {}, {}
    for who, c in (("granted", granted), ("gold", gold), ("free", free)):
        r, ev = await ask(c, LONG)
        assert r.status_code == 200, (who, r.text[:300])
        texts[who] = "".join(d["text"] for e, d in ev if e == "text")
        dones[who] = ev[-1][1]
    assert "- State Bank of India (SBIN): price +1.10%, futures open interest +11.8%." in texts["granted"], texts["granted"][:1500]
    for who in ("gold", "free"):
        assert ladder.FLOW_INVITE[2:] in texts[who], (who, texts[who][:1500])
        assert dones[who]["fallback"] == "have" and dones[who]["counted"] is False, (who, texts[who][:1500])   # the honest reply, never counted
        assert "From FinLit Learn:" not in texts[who]
        assert "SBIN" not in texts[who] and "TATASTEEL" not in texts[who]          # nothing from the Lab around the grant


class InviteOnly:
    """A member without a grant: the Lab refuses (as lab_ctx does), and Learn holds a piece on order flow and build-ups."""
    async def json(self, path, params=None, **k):
        if path == "/api/lab/flow":
            from finlit.mcp.gateway import ToolError
            raise ToolError("The Trading Lab is open by invitation. Ask the FinLit team for access. It is not included in this member's plan.")
        if path == "/api/learn/pieces":
            return {"pieces": [{"doc": "Trading Lab", "heading": "Order flow", "text": "Order flow shows long build-up and short covering in F&O "
                                "stocks: open interest change against price change, every few minutes.", "cite": "FinLit Learn: Trading Lab › Order flow",
                                "link": "/learn/tools/trading-lab#flow"}]}
        return {}


async def test_without_a_grant_the_invitation_is_the_honest_reply_alone_never_a_data_answer_with_learn_beside_it():
    got = await ladder.no_model(InviteOnly(), LONG, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and got["text"].startswith(ladder.FLOW_INVITE[2:]), got["text"]
    assert "From FinLit Learn:" not in got["text"]
