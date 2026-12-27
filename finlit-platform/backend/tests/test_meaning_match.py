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
            assert m["plain"] and 8 <= len(m["asks"]) <= 25, k.id      # 8 to 15 in English, plus the Hinglish third (the coordinator)
            bare = re.sub(r"\s*\([^)]*\)", "", k.name).lower()
            abbr = (re.search(r"\(([^)]*)\)", k.name) or [None, None])[1]
            for p in m["asks"]:
                assert bare not in p.lower() and (not abbr or abbr.lower() not in p.lower()), (k.id, p)
            assert set(m.get("confused_with") or []) <= set(es), (k.id, m.get("confused_with"))


def _held_out_report(ind):
    """By group (the coordinator's bar): registry measures and results lines right / wrong / none; the "not a measure" class right when none."""
    es = M.entries(ind)
    model = M.Bayes(es, use=lambda mid, p: not M.held_out(mid, p))
    c, pairs = collections.defaultdict(collections.Counter), collections.Counter()
    for m in es:
        for p in m["asks"]:
            if not M.held_out(m["id"], p):
                continue
            q = M.words(p)
            d = M.decide(model.score(q), known=M.known_share(model, q))
            if m["kind"] == "none":
                k = "right" if d is None else "wrong"
            else:
                k = "none" if d is None else ("right" if d == m["id"] else "wrong")
            c[m["kind"]][k] += 1
            if k == "wrong":
                pairs[(m["id"], d)] += 1
    return c, pairs


def test_the_held_out_third_is_reported_and_wrong_stays_at_most_3_percent_in_each_group():
    for ind in WRITTEN:
        c, pairs = _held_out_report(ind)
        groups = {k: dict(v) for k, v in c.items()}
        print(f"\n{ind} held-out by group: {groups}; wrong pairs {dict(pairs)}")
        for grp, n in c.items():
            assert sum(n.values()) >= 5 and n["wrong"] / sum(n.values()) <= 0.03, (grp, dict(n), pairs)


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


def test_results_lines_and_the_not_a_measure_class():
    # the coordinator's causes 1 to 4, by class: a results line a bank files, a question mostly of unknown words, and "not a measure"
    assert M.match("what is left of income after running costs", "Banks")["id"] == "operating_profit"
    assert M.match("money borrowed other than deposits", "Banks")["id"] == "borrowings"
    assert M.match("what interest rate does it pay on a one year fixed deposit", "Banks")["id"] is None
    assert M.match("how many branches and atms does it run", "Banks")["id"] is None
    assert M.match("zxq blorp frimble quarnish loans", "Banks")["id"] is None          # mostly words the model doesn't know
    assert M.kind_of("Banks", "operating_profit") == "results" and M.kind_of("Banks", "nim") == "registry"


async def test_a_results_line_meant_at_a_bank_leads_with_the_quarter_not_another_lead():
    from finlit.ask import companyexplain as X
    block = _bank_block({"nim": [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": 3.1, "valueText": "3.10%", "status": "filed",
                                  "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}}]})

    class GW:
        async def json(self, path, params=None, subject=""):
            return block if "kpi-registry" in path else {}
    got = await X.special_items(GW(), "what is left of Testco Bank's income after running costs?", "Testco Bank Ltd", "TESTBANK", {}, "measure",
                                {}, True)
    assert got == []                                    # nothing special: the quarter's results lead


def test_short_typed_forms_own_money_and_income_left_both_ways():
    # the coordinator (26 Dec 2026): two or three content words are enough when they all point to one measure; "qtr", "q2", "%" and "last"
    # are never unknown words; the member's own money is decided by a rule; "income left after running costs" in rupees or per 100
    drop = ["sahyadri", "bank"]
    assert M.match("Sahyadri Bank bad loans %", "Banks", drop=drop)["id"] == "gnpa"
    assert M.match("Sahyadri Bank profit last qtr", "Banks", drop=drop)["id"] == "net_profit"
    assert M.match("munafa kitna hua", "Banks")["id"] == "net_profit"
    assert M.match("karz kitna hai", "Banks")["id"] == "borrowings"
    for q in ("my loan emi with them", "is my fd safe with Sahyadri Bank", "mera account balance", "can I get my money back from my deposit"):
        got = M.match(q, "Banks", drop=drop)
        assert got["id"] is None and got["why"] == "the member's own money", q
    assert M.match("what is left of income after running costs", "Banks")["id"] == "operating_profit"
    assert M.match("out of every 100 rupees of income how much is left after costs", "Banks")["id"] is None     # a share: never an amount


def test_a_measure_meant_in_other_words_is_a_positive_sign_for_the_explainer():
    # the coordinator (26 Dec 2026): the hand-off owns a question only on a positive sign; #2718's meaning match is one of them
    from finlit.ask import companyexplain as X
    assert "Banks" in M.written()
    assert X.own_sign("is Sahyadri Bank earning enough on its loans after paying depositors")
    assert X.own_sign("Sahyadri Bank bad loans %")
    assert not X.own_sign("Who is Sahyadri Bank's new CFO?") and not X.own_sign("Sahyadri Bank ka malik kaun hai")


def test_a_share_asked_never_gets_an_amount_and_make_or_lose_money_is_net_profit():
    # the coordinator's set B (27 Dec 2026), its three wrong ones in invented names, with near misses
    drop = ["sahyadri", "bank"]
    for q in ("After paying staff and running costs, what part of every 100 rupees of income does Sahyadri Bank keep?",
              "Is Sahyadri Bank's income growing faster than its costs, or is the cushion shrinking?",
              "har 100 rupaye ki income mein se Sahyadri Bank kitna bachata hai",
              "what percentage of income does Sahyadri Bank earn as profit"):
        got = M.match(q, "Banks", drop=drop)
        assert M.kind_of("Banks", got["id"]) != "results", (q, got)
    assert M.match("Did Sahyadri Bank make money or lose money last year?", "Banks", drop=drop)["id"] == "net_profit"
    assert M.match("How much profit did Sahyadri Bank make?", "Banks", drop=drop)["id"] == "net_profit"      # an amount asked: the amount
    assert M.match("what share of deposits is low-cost current and savings money at Sahyadri Bank", "Banks", drop=drop)["id"] == "casa"


def test_an_amount_asked_never_gets_a_ratio_and_a_yearly_loss_is_not_the_stock():
    # the coordinator (27 Dec 2026, 30 fresh questions): the mirror of the share rule; invented names, with near misses
    drop = ["sahyadri", "bank"]
    for q in ("total earnings q2", "Sahyadri Bank ki total kamai q2", "total assets of Sahyadri Bank", "total deposits of Sahyadri Bank",
              "how much money does Sahyadri Bank hold in deposits", "Sahyadri Bank ke paas kitna paisa hai", "how big are the advances of Sahyadri Bank"):
        assert M.kind_of("Banks", M.match(q, "Banks", drop=drop)["id"]) != "registry", q
    for q in ("earnings on total assets at Sahyadri Bank", "Sahyadri Bank's capital against total risky assets",
              "low cost funds as a part of total deposits at Sahyadri Bank"):                     # "total" inside a ratio: the ratio
        assert M.kind_of("Banks", M.match(q, "Banks", drop=drop)["id"]) == "registry", q
    q = "how many rupees of every hundred lent does Sahyadri Bank lose to defaults in a year"
    assert M.match(q, "Banks", drop=drop)["id"] not in ("gnpa", "nnpa")                            # a flow in a year, never the stock
    assert M.match("Sahyadri Bank bad loans %", "Banks", drop=drop)["id"] == "gnpa"
    assert M.match("Sahyadri Bank gross bad loans compared with a year earlier", "Banks", drop=drop)["id"] in ("gnpa", None)


def test_a_short_form_that_is_a_results_line_s_own_name_leads():
    for q, d, mid in (("dcb profit q2", ["dcb"], "net_profit"), ("rbl net profit q2 fy27", ["rbl"], "net_profit"),
                      ("sahyadri revenue q2", ["sahyadri"], "revenue"), ("dcb eps", ["dcb"], "eps")):
        assert M.match(q, "Banks", drop=d)["id"] == mid, q
    for q, mid in (("profit per share", "eps"), ("how much profit does it make on its assets", "roa")):   # more than the name: the model
        assert M.match(q, "Banks")["id"] == mid, q
