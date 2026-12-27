"""The explained shape on the serving side (B7, 24 Dec 2026; the owner's ten points, BROWSER-MULTIBAGG M9/M10): with ASK_EXPLAIN on, a FinLit-data
answer opens with the answer (no fixed intro line before it, D1) and its done event carries the follow-ups for the panel's chips (#2584) and the
parts, as the card answers do; off, both are exactly as today. The on-topic guard judges the held lines, never their layout."""
import pytest

from finlit.ask import api, ladder
import test_ladder_section_picks_own as S


def test_shaped_done_carries_followups_and_parts_only_when_shaped():
    fb = {"rung": "data", "text": "x", "followups": ["When is the RBI's next policy meeting?"], "parts": {"meaning": ["m"], "context": []}}
    assert api.shaped_done(fb) == {"followups": ["When is the RBI's next policy meeting?"], "parts": {"meaning": ["m"], "context": []}}
    assert api.shaped_check(fb) == {"followups": ["When is the RBI's next policy meeting?"]}
    assert api.shaped_done({"rung": "data", "text": "x"}) == {} and api.shaped_check({"rung": "data", "text": "x"}) == {}


async def _m6_27():
    wheelers = next(d for d in ladder.sub_docs(S.M6_27, ladder.industry_doc(S.M6_27)) if "wheeler" in d) if ladder.industry_doc(S.M6_27) else "/w"
    gw = S.GW({S.GST: S.GST_DOC, wheelers: S.WHEELERS})
    return await ladder.no_model(gw, S.M6_27, intro=ladder.DATA_INTRO_NO_MODEL)


async def test_off_the_answer_is_as_today(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    got = await _m6_27()
    # off: as today but for the no-model intro, which is no longer printed in any path (the coordinator, 27 Dec 2026)
    assert ladder.DATA_INTRO_NO_MODEL not in got["text"] and "followups" not in got and "parts" not in got


async def test_on_the_answer_comes_first_and_the_done_extras_are_there(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    got = await _m6_27()
    assert not got["text"].startswith(ladder.DATA_INTRO_NO_MODEL) and ladder.DATA_INTRO_NO_MODEL not in got["text"]
    assert not got["text"].startswith("- ") and got["text"].strip() and "1. What it means" in got["text"]  # the coordinator's ruling (27 Dec 2026, 19:18): no leading "- " in line one with explain on; the same line, without the dash
    assert "parts" in got and isinstance(got.get("followups"), list)
    assert set(api.shaped_done(got)) >= {"parts"}


async def test_the_on_topic_score_is_the_same_on_and_off(monkeypatch):
    # MKT-17 is answered from an open Learn search, so the guard runs on it (FAQ lead test of OWN-AI)
    import test_ladder_faq_lead_own as F
    seen = []
    real = ladder.topic_score
    monkeypatch.setattr(ladder, "topic_score", lambda q, t, w="": seen.append(t) or real(q, t, w))
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    off = await ladder.no_model(F.GW([F.FPI]), F.MKT_17, intro=ladder.DATA_INTRO_NO_MODEL)
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    on = await ladder.no_model(F.GW([F.FPI]), F.MKT_17, intro=ladder.DATA_INTRO_NO_MODEL)
    assert len(seen) == 2 and seen[0] == seen[1]                  # the guard reads the held lines, not their layout
    assert off["rung"] == on["rung"] == "data" and off.get("onTopic") == on.get("onTopic")
    assert "1. What it means" in on["text"] and "1. What it means" not in off["text"]
