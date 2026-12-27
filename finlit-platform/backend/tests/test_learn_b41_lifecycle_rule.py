"""B41, Mutual fund categories explained (coordinator, 24 Dec 2026, a launch accuracy fix; KC-1 found it): the doc said children's and
retirement funds stopped taking new money in February 2026, are being merged, and life cycle funds replace them. That was the rule of SEBI's
circular of 26 Feb 2026 (clause 2.6.3.16), but SEBI's Master Circular for Mutual Funds of 20 Mar 2026, in force from 1 Apr 2026, replaced it
(Annexure 1B, life cycle funds, para 5(a) to (d), page 340 of 748): a fund house may keep either fund or both and then may not launch the matching
life cycle fund; only one that closes both stops their subscriptions and merges them. The doc now gives both rules, each with its date, in what
a member reads and in the pieces FinLit AI answers from."""
import re

from finlit.learn import chunker, content, loader, pack
from test_integration import store  # noqa: F401  (the database fixture)
from test_learn_640 import _seed, pg

MC = "https://www.sebi.gov.in/sebi_data/attachdocs/mar-2026/1774024028162.pdf"
OLD = ["They stopped taking new money in February 2026 and are being merged", "life cycle funds replace them", "replace them.</span>",
       "closed solution-oriented schemes and capped", "<small>Discontinued</small>"]


def _doc():
    d, problems = loader.checked(content.stored("B41"))[:2]
    return d, problems


def _text(d):
    return " ".join([d.get("meta") or ""] + [s.get(f) or "" for s in d["sections"] for f in ("lead", "body_html")])


def test_the_old_claim_is_gone_from_what_a_member_reads_and_from_the_pieces():
    d, _ = _doc()
    text = _text(d)
    pieces = " ".join(p["text"] for p in chunker.pieces(d, "d"))
    for old in OLD:
        assert old not in text, old
    for old in ("are being merged", "life cycle funds replace them", "stopped taking new money in February 2026"):
        assert old not in pieces, old


def test_both_rules_are_given_each_with_its_date_and_source():
    """The What changed lines go to doc_change (loader._write via content.all_changes), which the page and the hub feed read."""
    d, _ = _doc()
    rows = [r for r in content.all_changes() if r["doc_id"] == "B41"]
    mar = [r for r in rows if r["happened_on"].isoformat() == "2026-03-20"]
    assert len(mar) == 1 and rows[0] is mar[0]                                     # newest first
    t = mar[0]["text_html"]
    assert "in force from 1 Apr 2026" in t and MC in t and mar[0]["source"] == {"url": MC}
    assert "may keep either or both" in t and "20 years for a children's fund, 30 years for a retirement fund" in t
    assert "Only a fund house that closes both stops their subscriptions" in t
    feb = [r for r in rows if r["happened_on"].isoformat() == "2026-02-26" and "solution-oriented" in r["text_html"]]
    assert len(feb) == 1 and "closed solution-oriented schemes (children's and retirement) to new money" in feb[0]["text_html"]
    assert "replaced this rule" in feb[0]["text_html"]
    for r in rows:
        assert not any(o in r["text_html"] for o in ("stopped taking new money and are to merge", "replace them."))
    src = next(s for s in d["sections"] if s["key"] == "src")
    assert "20 Mar 2026" in d["meta"]


def test_the_master_circular_is_cited_as_the_rule_in_force_and_february_only_as_its_history():
    """The Master Circular rescinded the 26 Feb 2026 circular (para 4, page 2; Appendix serial 4, page 316), in force from 1 Apr 2026 (para 8,
    page 3); the category rules are its paras 3.7 to 3.10 (coordinator and KC-1, 24 Dec 2026)."""
    d, _ = _doc()
    sec = {s["key"]: s for s in d["sections"]}
    assert sec["glance"]["lead"].startswith("SEBI's Master Circular for Mutual Funds, in force since 1 Apr 2026, sorts schemes into five groups")
    assert "Master Circular for Mutual Funds of 20 Mar 2026, in force since 1 Apr 2026, which rescinded the circular of 26 Feb 2026" in sec["src"]["lead"]
    items = re.findall(r"<li>(.*?)</li>", sec["src"]["body_html"])
    assert MC in items[0] and "the rule in force (categories, paras 3.7 to 3.10" in items[0]
    assert "26 Feb 2026: history, rescinded by the master circular from 1 Apr 2026" in items[1]
    mar = [r for r in content.all_changes() if r["doc_id"] == "B41" and r["happened_on"].isoformat() == "2026-03-20"][0]
    assert "rescinded the February circular and now holds the category rules (paras 3.7 to 3.10)" in mar["text_html"]
    assert "Category rules are SEBI's circular of 26 Feb 2026" not in sec["src"]["lead"] and "SEBI's circular of 26 Feb 2026 sorts" not in sec["glance"]["lead"]


def test_the_old_line_is_named_retired_and_is_no_longer_in_the_pack():
    assert ("B41", "f9a855343971837eb0f2") in content.RETIRED_LINES
    keys = {(r["doc_id"], r["line_key"]) for r in content.all_changes()}
    assert not keys & set(content.RETIRED_LINES)
    raw = pack.doc("B41")
    chg = next(s for s in raw["sections"] if s["key"] == "changed")["body_html"]
    assert all(content.line_key("B41", c["happened_on"], c["text_html"]) != "f9a855343971837eb0f2" for c in content.change_lines_of(raw, "B41"))
    assert "20 Mar 2026" in chg


@pg
async def test_a_sync_holds_the_old_line_already_in_the_database_and_shows_the_new_ones(store):  # noqa: F811
    """A live database written before this fix holds the old line (published, not held). The next sync holds it, never deletes it."""
    from datetime import date
    await _seed(store)
    async with store.pool.acquire() as conn:
        await conn.execute("""INSERT INTO doc_change (doc_id, happened_on, text_html, kind, importance, source, held, line_key, published_at)
                              VALUES ('B41', $1, $2, 'release', 2, '{"doc": "B41"}'::jsonb, false, 'f9a855343971837eb0f2', now())
                              ON CONFLICT (doc_id, line_key) DO UPDATE SET held = false""",
                           date(2026, 2, 26), "Solution-oriented schemes (children's and retirement) stopped taking new money and are to merge with "
                           "similar schemes; life cycle funds replace them.")
    got = await loader.sync(store.pool, force=True)
    assert got["retired"] == 1
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT line_key, held, text_html FROM doc_change WHERE doc_id = 'B41' ORDER BY happened_on DESC, change_id")
    old = [r for r in rows if r["line_key"] == "f9a855343971837eb0f2"]
    assert len(old) == 1 and old[0]["held"]                                          # kept for the record, never shown
    shown = [r["text_html"] for r in rows if not r["held"]]
    assert shown and "20 Mar 2026" not in shown[0] and "in force from 1 Apr 2026" in shown[0]
    assert not any("replace them." in t for t in shown)
    assert (await loader.sync(store.pool, force=True))["retired"] == 0                  # once held, it stays held


def test_the_faq_answer_is_the_rule_in_force_and_its_piece_carries_it():
    d, _ = _doc()
    faq = [p for p in chunker.pieces(d, "d") if p["section_key"] == "faq" and "children's and retirement funds" in (p.get("heading") or "")]
    assert len(faq) == 1
    t = faq[0]["text"]
    assert "26 Feb 2026 closed them to new money" in t and "Master Circular of 20 Mar 2026, in force from 1 Apr 2026" in t
    assert "may keep either or both" in t and "closes both stops their subscriptions" in t


def test_the_doc_still_passes_the_loaders_checks_and_describes_without_advising():
    d, problems = _doc()
    assert not [p for p in (problems or []) if "B41" in str(p) or "lead" in str(p)], problems
    for s in d["sections"]:
        assert len((s.get("lead") or "").split()) <= 45, s["key"]
    assert not re.search(r"\b(?:should|must) (?:buy|sell|hold|switch|exit)\b|\byou should\b", _text(d), re.I)


def test_no_next_release_date_that_has_passed():
    """KC-1, 26 Dec 2026: the meta printed "Next release: Compliance by Aug 2026", already past. No source gives a next scheduled release for the
    category rules, so the line goes (data/pack_errata.json)."""
    d, _ = _doc()
    assert "Next release" not in d["meta"] and "Compliance by Aug 2026" not in d["meta"]
    assert "SEBI Master Circular" in d["meta"] and "Source: SEBI, AMFI" in d["meta"]

