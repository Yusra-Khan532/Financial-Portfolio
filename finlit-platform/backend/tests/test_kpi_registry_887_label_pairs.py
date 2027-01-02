"""Task #887 (the coordinator, 26 Dec 2026, after bank-deck-2's `roae?` read "ROA" as RoE): every rule reader's labels are checked against the
measures one letter turns into another (RoA/RoE, gross/net NPA, NIM/NII, CAR/CET1, EBIT/EBITDA, PAT/PBT). A label line of one measure is never
taken by a reader's label for its pair. Table-driven over every reader."""
from __future__ import annotations

import pytest

from finlit.kpireg import bank_deck as BD
from finlit.kpireg import bank_results as BR
from finlit.kpireg import deck_more as DM
from finlit.kpireg import deck_results as DR
from finlit.kpireg import insurance_results as IR
from finlit.kpireg import life_deck as LD
from finlit.kpireg import nbfc_deck as ND
from finlit.kpireg import nbfc_results as NR


def _labels():
    out = []
    for name, specs in (("bank-deck", BD.SPECS), ("nbfc-deck", ND.SPECS), ("life-deck", LD.SPECS), ("it-deck", DR.IT_SPECS),
                        ("pharma-deck", DR.PHARMA_SPECS), ("cement-deck", DR.CEMENT_SPECS), *DM.SPECS.items()):
        out += [(name, s.kpi, s.label) for s in specs]
    for name, mod in (("bank-results", BR), ("nbfc-results", NR), ("insurance-results", IR)):
        out += [(name, lab[0], lab[1]) for lab in mod.LABELS]
    return out


LABELS = _labels()
# (a line as companies print it, the measure it is, the measure one letter would turn it into)
PAIRS = [
    ("ROA (%) 1.17 1.11 1.19", "roa", "roe"), ("Return on assets 1.1%", "roa", "roe"),
    ("ROE (%) 15.0 15.5 16.2", "roe", "roa"), ("RoAE 15.2%", "roe", "roa"),
    ("RoAA 1.1%", "roa", "roe"), ("Return on average assets (annualised) 1.1%", "roa", "roe"),
    ("Return on equity 15%", "roe", "roa"), ("Return on average equity (annualised) 15.2%", "roe", "roa"),
    ("Gross NPA (%) 2.1 2.0 1.9", "gnpa", "nnpa"), ("GNPA 2.1%", "gnpa", "nnpa"),
    ("Net NPA (%) 0.5 0.5 0.4", "nnpa", "gnpa"), ("NNPA 0.5%", "nnpa", "gnpa"),
    ("NIM (%) 3.5 3.4 3.4", "nim", "nii"), ("NII (Rs crore) 5,000 5,100 5,200", "nii", "nim"),
    ("CAR (%) 16.2", "car", "cet1"), ("CRAR (%) 16.2", "car", "cet1"), ("CET1 (%) 13.1", "cet1", "car"), ("CET 1 ratio 13.1%", "cet1", "car"),
    ("EBIT margin 12%", "ebit", "ebitda"), ("EBITDA margin 18%", "ebitda", "ebit"),
    ("EBIT/t 900", "ebit_per_tonne", "ebitda_per_tonne"), ("EBITDA/t 1,200", "ebitda_per_tonne", "ebit_per_tonne"),
    ("PAT 500", "pat", "pbt"), ("PBT 650", "pbt", "pat"),
]


def test_every_readers_labels_are_checked():
    assert len(LABELS) >= 140 and all(hasattr(p, "search") for _, _, p in LABELS)


@pytest.mark.parametrize("line,meant,pair", PAIRS)
def test_a_line_of_one_measure_is_never_taken_by_a_label_of_its_pair(line, meant, pair):
    wrong = [(reader, kpi) for reader, kpi, p in LABELS if kpi == pair and p.search(line)]
    assert wrong == [], f"{line!r} ({meant}) matched as {pair} by {wrong}"


def test_the_bank_presentation_reader_reads_roe_and_never_from_roa():
    roe = next(s.label for s in BD.SPECS if s.kpi == "roe")
    assert roe.search("ROE (%) 15.0") and roe.search("RoAE 15.2%") and not roe.search("ROA (%) 1.17")
