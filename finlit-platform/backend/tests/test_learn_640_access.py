"""Task #640: FinLit Learn, Phase 1. The access rules and the leak test (spec 9, acceptance check 13.2): the pack's reference/access.py tests ported,
run over every published doc, both views and every plan. What each plan receives is decided on the server; nothing paid is sent to be hidden."""

from finlit import jsonx
import json
import re
from pathlib import Path

from finlit.learn import access, checks, content, loader


ROOT = Path(__file__).resolve().parents[2]
PSB = content.PSB
AD = content.AD
ALLOW = checks.ALLOW


def checked(doc_id, view="quick"):
    return loader.checked(content.stored(doc_id, view))[0]


HELD_KEYS = ("money", "ind", "read", "buy")


def with_held(doc_id=PSB, view="quick", keys=HELD_KEYS):
    """The doc as stored, with a sample value (the error check of spec 11) put into some sections, so the checks hold them. The v44 pack passes every
    check (task #723), so the held paths are proved on a copy like this."""
    d = content.stored(doc_id, view)
    for sec in d["sections"]:
        if sec["key"] in keys:
            sec["body_html"] += '<p>Margin <span class="kd-s">3.1%</span></p>'
    return loader.checked(d)[0]


def with_platinum(doc_id=AD, view="full"):
    """The doc with a Platinum block in two of its paid sections (the v44 docs carry none; a live block's Platinum part is built per request)."""
    d = checked(doc_id, view)
    paid = [sec for sec in d["sections"] if sec["access"] == "paid"][:2]
    for i, sec in enumerate(paid):
        sec["blocks"] = [{"id": f"p{i}", "title": "Rotation trail", "access": "plat", "html": f"<p>Platinum detail number {i}: {'w ' * 40}</p>"}]
    return d


# ------------------------------------------------------------------------------------------------ access (spec 9; reference/tests ported)
PLANS = ("out", "free", "gold", "plat")


def test_no_doc_and_no_plan_leaks_paid_text_or_platinum_blocks():
    n = 0
    for doc_id, view in content.every_view():
        d = checked(doc_id, view)
        for plan in PLANS:
            p = access.payload(d, plan)
            assert access.leaked(d, p) == [], (doc_id, view, plan)
            if plan in ("out", "free"):
                for s in p["sections"]:
                    if s["access"] == "paid":
                        assert s["locked"] and "body_html" not in s and "blocks" not in s, (doc_id, s["key"])
            n += 1
    assert n == len(content.every_view()) * 4 and n > 200


def test_the_leak_test_catches_a_leak():
    d = checked(PSB)
    p = access.payload(d, "gold")
    bad = jsonx.loads(jsonx.dumps(p))
    money = next(s for s in d["sections"] if s["key"] == "money")
    bad["plan"] = "free"
    bad["sections"].append({"x": money["body_html"]})
    assert access.leaked(d, bad)
    d = with_platinum(PSB, "quick")
    risk = next(s for s in d["sections"] if s["blocks"])
    blk = dict(risk["blocks"][0], held=False)
    d2 = jsonx.loads(jsonx.dumps(d))
    next(s for s in d2["sections"] if s["key"] == risk["key"])["blocks"] = [blk]
    sneaky = access.payload(d2, "plat")
    sneaky["plan"] = "gold"
    if re.sub(r"<[^>]+>", "", blk.get("html") or "").strip():
        assert access.leaked(d2, sneaky)


def test_a_locked_section_keeps_its_title_and_answer_and_names_the_plan():
    p = access.payload(checked(content.PSB), "free")
    res = next(s for s in p["sections"] if s["key"] == "res")
    assert res["title"] and res["locked"] and res["opens_on"] == "Gold" and "body_html" not in res


def test_platinum_blocks_are_stubbed_for_gold():
    d = with_platinum()
    p = access.payload(d, "gold")
    blocks = [b for s in p["sections"] for b in s.get("blocks", [])]
    assert blocks and all(b.get("locked") and b.get("opens_on") == "Platinum" for b in blocks)
    assert all("html" not in b for b in blocks)
    assert not any(b.get("held") for b in blocks)                 # a held block is not sent to a member at all (rework point 2)


def test_for_you_signed_out_asks_to_sign_in_and_never_shows_sample_data():
    p = access.payload(checked(PSB), "out")
    you = next(s for s in p["sections"] if s["key"] == "you")
    assert you["lead"] == "Sign in to see your holdings, watchlist and funds in this sub-industry, with alerts when it changes."
    assert "HDFC" not in jsonx.dumps(you).decode()
    stored = next(s for s in content.stored(PSB)["sections"] if s["key"] == "you")
    assert stored["body_html"] == "" and stored["lead"] == "" and stored["live"] == "for_you"


def test_ask_buttons_only_with_finlit_ai_and_never_on_questions_or_sources():
    d = checked("B05")
    assert not access.payload(d, "free", ai=False)["ai_on"]
    p = access.payload(d, "gold", ai=True)
    assert p["ai_on"] and not next(s for s in p["sections"] if s["key"] == "faq")["ask"]
    assert not next(s for s in p["sections"] if s["key"] == "src")["ask"]


def test_plans_come_from_the_landing_page_and_finlit_ai_follows_its_row():
    js = (ROOT / "frontend" / "src" / "landing" / "goliveData.js").read_text()
    block = js[js.index("export const PLANS = {"):]
    names = re.findall(r'\[\s*"([^"]+)",\s*"₹', block[: block.index('"G"')])
    assert names == ["Free", "Mutual Fund + ETF", "Equity Portfolio", "Gold", "Platinum", "Combined"][: len(names)] and len(names) >= 5, names
    row = re.search(r'"n": "FinLit AI",[\s\S]*?"v": \[([^\]]+)\]', block)
    assert row
    cells = json.loads("[" + row.group(1) + "]")          # task #875: a cell may carry a thousands comma ("1,000 questions a month")
    assert len(cells) == 6, cells
    order = ["free", "mfetf", "equity", "gold", "platinum", "combined"]
    with_ai = {order[i] for i, c in enumerate(cells) if c != "N"}
    assert with_ai == set(access.AI_PLANS)

    class C:
        def __init__(self, k):
            self.user_id, self.role, self.plan_key = "u", "user", k
    assert [access.doc_plan(C(k)) for k in order] == ["free", "free", "free", "gold", "plat", "free"]
    assert access.doc_plan(None) == "out"


def test_held_sections_are_not_sent_to_any_member_plan():
    """Rework point 2: a held section is hidden from members (no title, no place in the section bar, nothing for FinLit AI); see
    test_learn_640_rework.py for the administrator's view."""
    assert not any(s.get("held") for s in checked(PSB)["sections"])          # the v44 text passes every check
    d = with_held()
    held = [s["key"] for s in d["sections"] if s.get("held")]
    assert held == list(HELD_KEYS)
    for plan in PLANS:
        p = access.payload(d, plan)
        assert not set(held) & {s["key"] for s in p["sections"]}
        assert not any(s.get("held") for s in p["sections"])
        assert [s["no"] for s in p["sections"]] == list(range(1, len(d["sections"]) - len(held) + 1))


def test_the_full_report_sends_its_read_as_readers_on_every_plan_as_tags_only():
    """T1-D "Read as": each section's readers (doc_section.lenses) reach every plan, so the row can fold sections; they are tags, never text."""
    d = checked(PSB, "full")
    assert any(s.get("lenses") for s in d["sections"])
    for plan in PLANS:
        p = access.payload(d, plan)
        assert [s["lenses"] for s in p["sections"]] == [list(s.get("lenses") or []) for s in d["sections"] if not s.get("held")]
        assert {x for s in p["sections"] for x in s["lenses"]} <= {"all", "long", "active", "analyst", "fund", "new"}
        assert access.leaked(d, p) == []
