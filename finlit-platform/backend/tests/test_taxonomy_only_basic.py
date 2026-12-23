"""22 Dec 2026 (A3-odd-2's gap notes: Jeena Sikho Lifecare in no sub-industry group): a read of every listed company's classification on 21 Dec 2026
(/api/taxonomy/companies, 5,866 companies) found 141 placed down to their industry only, 72 of them worth Rs 100 Cr or more: 74 because the
provider gives no basic industry, the rest because its basic industry contradicts NSE's quote page (Jeena Sikho: "Pharmaceuticals" against NSE's
Leisure Services). Where NSE's tree lists exactly one basic industry under the company's industry (17 of the 59 industries; 25 of the 141
companies), that basic industry follows from it and is shown with its note. Where there are two or more, nothing is guessed."""
from finlit import taxonomy as t


def test_the_only_basic_industry_of_an_industry_follows_from_it():
    c = t.classify("ZZDEF", None, "Aerospace & Defense", None, None)
    assert c["industry"] == "Aerospace & Defense" and c["basic_industry"] == "Aerospace & Defense"
    assert c["note"] == "Basic industry Aerospace & Defense follows from the industry: NSE lists only that one under Aerospace & Defense."


def test_jeena_sikho_keeps_its_blank_and_its_reason():
    c = t.classify("JSLL", "Pharmaceuticals", None, None, None)          # NSE's quote page: Leisure Services, which has five basic industries
    assert c["industry"] == "Leisure Services" and c["basic_industry"] is None
    assert "sits in Pharmaceuticals & Biotechnology, but NSE's quote page puts the company in Leisure Services" in c["note"]
    assert t.only_basic("Leisure Services") is None


def test_seventeen_industries_have_one_basic_industry_and_a_full_placement_is_unchanged():
    from collections import defaultdict
    kids = defaultdict(set)
    for b in t.tree()["by"]["basic_industry"].values():
        kids[b["industry"]].add(b["basic_industry"])
    assert sum(1 for v in kids.values() if len(v) == 1) == 17 and len(kids) == 59
    assert all(t.only_basic(i) == next(iter(v)) for i, v in kids.items() if len(v) == 1)
    assert t.classify("RELIANCE", "Refineries & Marketing", None, None, None)["source"] == "basic_industry"
    assert t.VERSION == 3                                                 # every company is placed again at the next start (3 since 23 Dec 2026)


def test_no_industry_means_nothing_is_filled():
    c = t.classify("ZZ", None, None, None, None)
    assert c["basic_industry"] is None and c["industry"] is None
