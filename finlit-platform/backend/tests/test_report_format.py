"""Part 13R: the PDF's number and date formats are the website's (frontend/src/lib/format.ts). The same cases are checked in TypeScript by
frontend/src/lib/formatGolden.test.ts, so the two can never drift apart."""
import json
from pathlib import Path

from finlit import report_format as F

GOLDEN = json.loads((Path(__file__).parent / "fixtures" / "format_golden.json").read_text(encoding="utf-8"))


def test_every_golden_case_matches_the_website():
    for n, d, want in GOLDEN["nf"]:
        assert F.nf(n, d) == want, (n, d)
    for n, d, want in GOLDEN["num"]:
        assert F.num(n, d) == want, (n, d)
    for n, d, unit, want in GOLDEN["signed"]:
        assert F.signed(n, d, unit) == want, (n, d)
    for n, want in GOLDEN["cr"]:
        assert F.cr(n) == want, n
    for n, d, want in GOLDEN["pct"]:
        assert F.pct(n, d) == want, n
    for v, unit, want in GOLDEN["fmtUnit"]:
        assert F.fmt_unit(v, unit) == want, (v, unit)
    for iso, want in GOLDEN["dateIN"]:
        assert F.date_in(iso) == want, iso
