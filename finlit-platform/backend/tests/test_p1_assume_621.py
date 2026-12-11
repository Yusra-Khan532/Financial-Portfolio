"""Task #621, pack 05 (What this number assumes): the panel's fixed words never show a FinLit Prism cut-off, weight or look-back, and migration 209
turns the p1_assume switch on only while no administrator has set it.

The rows are built in the browser from the figures each page already shows (Stress Lab and Reverse valuation compute there), so the "templates" are the
frontend files below. This test reads every quoted string in them (the fixed words of each row) and fails if one matches the pack's pattern; the
frontend test (src/p1/assume/assume621.test.tsx) checks the rows as drawn on each page with the same pattern."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONT = ROOT / "frontend/src"
FORBIDDEN = re.compile(r"weight|cut-?off|look-?back|\d+ (days|weeks|months) (window|period)", re.I)
STRINGS = re.compile(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`")


def _assume_block(js: str) -> str:
    """The Stress Lab rows: the assumeRows function of stressLab.js, up to the next function at the same depth."""
    start = js.index("  function assumeRows(")
    end = js.index("\n  }\n", start)
    return js[start:end]


def _code(src: str) -> str:
    """The source without its comments (a comment may say "weight" while explaining the rule; only what can reach the page counts)."""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?m)^\s*//.*$|\s//\s.*$", "", src)


def _texts():
    out = []
    for name in ("p1/assume/assume.ts", "p1/assume/rows.ts"):
        src = _code((FRONT / name).read_text(encoding="utf-8"))
        src = re.sub(r"(?m)^export const FORBIDDEN = .*$", "", src)   # the pattern itself
        out += [(name, s) for s in STRINGS.findall(src) if not re.match(r"^[\"'](\.\.?/|react)", s)]
    out += [("stress/stressLab.js assumeRows", s) for s in STRINGS.findall(_assume_block((FRONT / "stress/stressLab.js").read_text(encoding="utf-8")))]
    return out


def test_the_pattern_catches_what_it_must():
    for bad in ("the 0.35 weight", "Weights", "a cut-off of 40", "cutoff", "look-back", "lookback", "90 days window", "12 months period", "3 weeks window"):
        assert FORBIDDEN.search(bad), bad
    for fine in ("held for a year", "Four quarters, Oct 2025 to Sep 2026", "Data to 7 Dec 2026"):
        assert not FORBIDDEN.search(fine), fine


def test_no_row_template_names_a_weight_a_cut_off_or_a_look_back():
    texts = _texts()
    assert len(texts) > 30   # the files were read
    bad = [(f, s) for f, s in texts if FORBIDDEN.search(s)]
    assert not bad, bad


def test_the_rows_and_footer_are_the_packs_words():
    src = (FRONT / "p1/assume/assume.ts").read_text(encoding="utf-8")
    assert '["Starts from", "Changes", "Holds the same", "Leaves out", "Data to"]' in src
    assert '"Illustrative, not a forecast and not advice."' in src
    assert '"Every assumption, with its source → section 7"' in src
    assert '"What this number assumes"' in src


def test_migration_209_turns_the_switch_on_unless_an_administrator_set_it():
    sql = (ROOT / "backend/finlit/migrations/209_p1_assume_on.sql").read_text()
    body = "\n".join(l for l in sql.splitlines() if not l.startswith("--"))
    assert "UPDATE feature_flags SET enabled = true" in body and "name = 'p1_assume'" in body and "updated_by IS NULL" in body
    assert "p1_assume" in (ROOT / "backend/finlit/p1_flags.py").read_text()
