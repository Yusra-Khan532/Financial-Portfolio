"""Plan B (the coordinator, 26 Dec 2026): matching by meaning. The data is checked for shape and for never naming the measure, the held-out third
of each measure's phrasings (fixed by a hash, never tuned on) is reported and held to the bar's wrong rate, qualifiers stay strict, and the
data stays small and fast. Pure."""
import collections
import re
import time

from finlit.ask import meaningmatch as M
from finlit.kpireg import registry as R

IND = {v.name: v for v in vars(R).values() if type(v).__name__ == "Industry"}
WRITTEN = ["Banks"]                       # the industries with a meaning file so far (banks first, then telecom, then the rest)


def test_every_measure_of_a_written_industry_has_its_meaning_and_8_to_15_ways_of_asking_without_its_name():
    for ind in WRITTEN:
        es = {m["id"]: m for m in M.entries(ind)}
        ids = {k.id for k in IND[ind].kpis}
        assert ids <= set(es), ids - set(es)
        for k in IND[ind].kpis:
            m = es[k.id]
            assert m["plain"] and 8 <= len(m["asks"]) <= 15, k.id
            bare = re.sub(r"\s*\([^)]*\)", "", k.name).lower()
            abbr = (re.search(r"\(([^)]*)\)", k.name) or [None, None])[1]
            for p in m["asks"]:
                assert bare not in p.lower() and (not abbr or abbr.lower() not in p.lower()), (k.id, p)
            assert set(m.get("confused_with") or []) <= set(es), (k.id, m.get("confused_with"))


def _held_out_report(ind):
    es = M.entries(ind)
    model = M.Bayes(es, use=lambda mid, p: not M.held_out(mid, p))
    c, pairs = collections.Counter(), collections.Counter()
    for m in es:
        for p in m["asks"]:
            if not M.held_out(m["id"], p):
                continue
            d = M.decide(model.score(M.words(p)))
            k = "none" if d is None else ("right" if d == m["id"] else "wrong")
            c[k] += 1
            if k == "wrong":
                pairs[(m["id"], d)] += 1
    return c, pairs


def test_the_held_out_third_is_reported_and_wrong_stays_at_most_3_percent():
    for ind in WRITTEN:
        c, pairs = _held_out_report(ind)
        n = sum(c.values())
        print(f"\n{ind} held-out: right {c['right']}/{n}, wrong {c['wrong']}, none {c['none']}; wrong pairs {dict(pairs)}")
        assert n >= 40 and c["wrong"] / n <= 0.03, (c, pairs)


def test_a_qualified_question_never_gets_the_plain_measure():
    for q in ("how much do retail loans earn after paying depositors", "standalone bad loans share", "bad loans of its US arm",
              "corporate loans gone bad"):
        assert M.match(q, "Banks")["id"] is None, q


def test_an_industry_without_a_file_says_so_and_a_bank_never_gets_an_operating_margin():
    assert M.match("how much do they earn on loans", "Cinemas")["why"] == "no meaning file"
    assert "operating_margin" not in {m["id"] for m in M.entries("Banks")}


def test_the_data_is_small_shared_and_fast():
    import json
    size = sum(len(json.dumps(M._file(f))) for f in ("banks.json", "results.json", "lexicon.json"))
    assert size < 2_000_000
    M.match("warm up", "Banks")
    t0 = time.perf_counter()
    for _ in range(200):
        M.match("is the bank earning enough on its loans these days", "Banks")
    per = (time.perf_counter() - t0) / 200
    print(f"\nper question: {per * 1000:.2f} ms; data {size} bytes")
    assert per < 0.02


def _bank_block(filed=None):
    k = IND["Banks"]
    return {"symbol": "TESTBANK", "industry": "Banks", "kpis": [{"id": x.id, "name": x.name, "definition": x.definition} for x in k.kpis],
            "company": {"name": "Testco Bank Ltd", "symbol": "TESTBANK", "kpis": filed or {}}}


def test_wired_a_bank_question_is_matched_by_meaning_and_its_name_wins_first():
    from finlit.ask import companyexplain as X
    blk = _bank_block()
    assert X.match_measures("How is Testco Bank's CASA ratio moving?", blk, "Testco Bank Ltd", "TESTBANK") == ["casa"]
    assert X.match_measures("How is Testco Bank's NIM?", blk, "Testco Bank Ltd", "TESTBANK") == ["nim"]
    assert X.match_measures("is Testco Bank getting cheap funding from savings accounts", blk, "Testco Bank Ltd", "TESTBANK") == ["casa"]
    assert X.match_measures("How is Testco Bank doing?", blk, "Testco Bank Ltd", "TESTBANK") == []          # nothing meant: none guessed
    assert X.match_measures("Testco Bank's retail NIM", blk, "Testco Bank Ltd", "TESTBANK") == []          # a qualifier: never the plain measure
