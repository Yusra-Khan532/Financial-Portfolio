"""For #862 (24 Dec 2026, the coordinator; AI-CONTENT's scan): consistency.unchanged_mismatch flagged 252 paragraphs in 151 deep reports, and
most were right. The check now binds the word to its own figure and its own comparison. These are the real cases from the scan (they fail)
and the correct uses (they pass), word for word from the reports and the library docs. The writer is held on the same rule, on the runner
(deep_writer.unchanged) and on the server (Registry.check)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from finlit.ask.consistency import unchanged_mismatch

DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"

REAL = [   # the scan's 6 real mismatches (5 reports; Reliance Communications in two)
    ("Delta Corp's profit fell from ₹25.1 Cr a year earlier to losses of ₹212.4 Cr and ₹106.4 Cr in the last two quarters, while its operating "
     "profit held at ₹30.7 Cr and ₹28.7 Cr; the Jul–Sep loss followed the ₹137 Cr GST provision."),
    "It held at NTPC (28.8% from 28.6%) and JSW Energy (56.8% from 57.9%).",
    "Reliance Communications carries ₹47,038.0 Cr, almost unchanged from ₹45,093.0 Cr in FY22, on FY26 revenue of ₹314 Cr.",
    "Fischer's operating margin fell to 8.3% from 18.8%, and Fabtech's to 11.0% from 25.1%, while Poly Medicure's held at 23.7% against 25.8%.",
    "VA Tech Wabag from 10.7% to 12.4%, Eco Recycling from 49.9% to 56.5% and JITF Infralogistics, roughly flat at 18.6% against 21.5%, narrowed.",
]

CORRECT = [
    # other figures belong to other companies, periods or measures
    ("CONCOR is government-controlled: promoters held 54.80%, unchanged over the year, foreign institutions 8.08% (down 4.29 points) and "
     "domestic institutions 30.01% (up 4.20 points)."),
    ("FADA's dealers credited November's registrations, up 3.47% and led by heavy trucks at 4.66%, to steady freight movement, infrastructure "
     "execution and replacement demand, and rural registrations grew faster than urban (5.41% against 1.78%)."),
    "Their margins have been steady, Abbott India's at 27.3% in FY26 and Torrent's at 32.6%, so a tighter rule would show first in those margins.",
    "Rupa & Company's was flat at ₹320 Cr (+0.1%), while Lux Industries' fell 7.7% to ₹718 Cr.",
    ("The 8 companies' revenue was lowest in Jul–Sep 2025 at ₹25,052 Cr, rose to ₹27,590 Cr in Oct–Dec 2025, the quarter after the GST cut, held "
     "at ₹27,446 Cr in Jan–Mar 2026 and reached ₹28,391 Cr in Apr–Jun and ₹30,561 Cr in Jul–Sep 2026."),
    "Their revenue was ₹2,909 Cr in Jul–Sep 2026, 7.7% more than the ₹2,702 Cr of Jul–Sep 2025 and flat on the ₹2,910 Cr of Apr–Jun 2026.",
    "The Oct–Dec 2026 results will show whether occupancy and margins held at 21.0% after the 30% cap on cancer-medicine margins.",
    "Over the year to 30 Sep 2026 the promoters of IMFA and Maithan Alloys left their stakes unchanged, at 58.69% and 74.96%.",
    "Their holding was unchanged at United Spirits (56.67%) and United Breweries (70.83%), slipped 0.04 points at Radico Khaitan (to 40.17%).",
    "The company reported net debt of ₹5,279 Cr, 0.2 times its equity, and said its FY27 bookings aim of ₹24,000 Cr is unchanged.",
    # the comparison named in words
    "Promoters held 81.22% of Mazagon Dock (unchanged in a year), 63.33% of Cochin Shipyard (−4.58 points).",
    "Their combined operating margin was 11.3%, the same as a year earlier, after 14.3% in Jan–Mar and 15.4% in Apr–Jun 2026.",
    # a kind of thing
    "A safeguard duty of 11.5% applies to imports of flat steel until 20 Apr 2027 and then 11% until 20 Apr 2028.",
    "No. It applies to tax at slab rates, not the flat rates on equity gains.",
    # its own comparison within rounding (loose words, or hedged)
    "Its other income was almost flat at ₹16.9 Cr against ₹16.7 Cr, so its net profit grew more slowly than its revenue.",
    "Mahindra's group was steady at 29.97% against 30.16%; Maruti Suzuki's fell to 4.02% from 4.81%.",
    "After FY26 revenue of ₹240 Cr, flat on FY25's ₹243 Cr, the quarter's revenue doubled.",
    "Jay Chemical's held at 14.57% in FY25 against 14.91% in FY24, with in-house intermediates.",
    "The 9 companies' combined operating margin was 27.7% in Jul–Sep 2026, almost the same as the 27.5% of a year earlier.",
    # a range it stayed within
    "Havells' fell from 12.6% in FY22 to 9.5% in FY23 and has stayed at 9.8% to 9.9% since.",
    "The Fed held at 3.50–3.75% in January 2026, raised to 3.75–4.00% in September and to 4.00–4.25% in December.",
    # flat with its own small change stated
    "RHI Magnesita India's revenue was flat (−0.5%) at ₹1,030 Cr and its net profit rose 62.0% to ₹62 Cr.",
    # library docs
    "Income tax slabs are unchanged for 2026-27: no tax up to ₹12 lakh of taxable income under the new regime, and 30% above ₹24 lakh.",
]


@pytest.mark.parametrize("text", REAL)
def test_a_real_mismatch_from_the_scan_is_caught(text):
    assert unchanged_mismatch(text), text


@pytest.mark.parametrize("text", CORRECT)
def test_a_correct_use_from_the_scan_passes(text):
    assert unchanged_mismatch(text) == [], text


@pytest.mark.parametrize("text", ["Revenue was unchanged at ₹500 Cr from ₹540 Cr.",              # strict: 7.4%
                                  "Revenue was unchanged at ₹500 Cr from ₹504 Cr.",              # strict: 0.8%, a rounding
                                  "Revenue was flat at ₹500 Cr from ₹514 Cr."])                 # loose: 2.7%
def test_the_strict_and_loose_tolerances(text):
    want = {"₹540": True, "₹504": False, "₹514": False}[re.search(r"from (₹\d+)", text).group(1)]
    assert bool(unchanged_mismatch(text)) is want


def _paras(h):
    h = re.sub(r"<table[\s\S]*?</table>", " ", h or "")
    for p in re.split(r"</?(?:p|li|h3|h4|div|ol|ul|br)[^>]*>", h):
        t = re.sub(r"<[^>]+>", "", p).strip()
        if t:
            yield t


def test_no_deep_report_on_file_says_unchanged_of_two_different_figures():
    """Measured on 24 Dec 2026: 252 paragraphs were flagged; 6 were real, and their words now match their figures (eased, narrowed, up from).
    A new hit is either a new real mismatch (fix its sentence) or a correct use the rule misreads (add it to CORRECT and fix the rule)."""
    import html
    hits = []
    for p in sorted(DEEP.glob("A-*.json")):
        d = json.loads(p.read_text("utf-8"))
        for s in d["sections"]:
            for part in ("lead", "body_html"):
                for t in _paras(s.get(part)):
                    if unchanged_mismatch(html.unescape(t)):
                        hits.append(d["doc_id"])
    assert hits == [], hits


def test_the_runner_holds_a_slot_that_says_unchanged_of_two_different_figures():
    from finlit.world.offload import deep_writer
    slot = {"handles": [{"id": "c.PM.margin", "text": "23.7%"}, {"id": "c.PM.margin_yago", "text": "25.8%"}, {"id": "c.PM.margin_q1", "text": "23.8%"}]}
    assert deep_writer.unchanged("Poly Medicure's margin held at {{c.PM.margin}} against {{c.PM.margin_yago}}.", slot)
    assert deep_writer.unchanged("Poly Medicure's margin narrowed to {{c.PM.margin}} from {{c.PM.margin_yago}}.", slot) == []
    assert deep_writer.unchanged("Poly Medicure's margin held at {{c.PM.margin}} against {{c.PM.margin_q1}}.", slot) == []


def test_the_server_check_holds_it_too():
    from finlit.learn.autowrite import handles
    facts = json.loads((Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" /
                        "A-I-capital-goods--industrial-manufacturing.json").read_text("utf-8"))
    reg = handles.Registry(facts)
    pcts = [h for h in reg.handles.values() if h.text.endswith("%") and h.kind != "change" and h.value is not None]
    a = next(h for h in pcts if h.value > 5)
    b = next(h for h in pcts if abs(h.value - a.value) > 2)
    bad = reg.check(f"The margin held at {{{{{a.id}}}}} against {{{{{b.id}}}}}.")
    good = reg.check(f"The margin moved to {{{{{a.id}}}}} from {{{{{b.id}}}}}.")
    assert any("says unchanged" in w for w in bad), bad
    assert not any("says unchanged" in w for w in good), good
