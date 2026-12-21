"""Task #890 (FinLit AI A14), found on the coordinator's live check of 21 Dec 2026: a deep report written for a sub-industry whose page redirects
to its industry (tree `canonical`: spec 13.1, a single-child sub opens its industry's page) is never seen. Diversified FMCG's audited report sat
under the sub's id while the industry page kept serving the old pack Full report.

The rule for the deep report pipeline (A3-auto, A3-odd, A3-even, data-even): never write a deep report for a sub whose page redirects, unless its
industry has its own deep report. Write it for the industry instead, with the facts built at industry level: a single-child sub's group can still
differ from its industry's (Diversified FMCG: the industry has 5 companies, the sub 4, one unclassified at basic-industry level), so a sub's report
is not the industry's.
"""
from finlit.learn import pack, tree

# One named, dated exception: data-even writes Diversified FMCG at industry level (A3 rank 64, batch 6); that PR removes this entry, and the
# test then holds with none.
KNOWN = {"A-B-fast-moving-consumer-goods--diversified-fmcg--diversified-fmcg": "21 Dec 2026: industry report (rank 64) in data-even's batch 6"}


def hidden_reports():
    by = tree.by_id()
    slug = {d["slug"]: d for d in by.values() if d.get("slug")}
    deep = set(pack.deep_ids())
    out = []
    for doc_id in sorted(deep):
        d = by.get(doc_id) or {}
        if not d.get("canonical"):
            continue
        industry = (slug.get(d["canonical"]) or {}).get("doc_id")
        if industry not in deep:
            out.append((doc_id, industry))
    return out


def test_no_deep_report_hides_behind_a_redirect():
    hidden = [(sub, ind) for sub, ind in hidden_reports() if sub not in KNOWN]
    assert not hidden, ("a deep report written for a sub whose page redirects to its industry, which has no deep report of its own; readers never "
                        "see it. Write it for the industry (facts at industry level) instead: " + "; ".join(f"{s} -> {i}" for s, i in hidden))


def test_every_known_exception_is_still_needed():
    # once the industry gets its own report (or the sub's file goes), the exception must be removed, so the list never outlives its reason
    still = {sub for sub, _ in hidden_reports()}
    stale = sorted(set(KNOWN) - still)
    assert not stale, f"remove these from KNOWN, they no longer hide a report: {stale}"
