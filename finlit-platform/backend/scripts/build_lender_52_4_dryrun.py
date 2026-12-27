"""Rewrites scripts/lender_52_4_dryrun.py in place: its own code is kept, and the four reader files it carries inline (each as a raw string
between the code above "SOURCES = {}" and the code from "def load_reader") are replaced by the files as they are now. Run after changing a
reader file; tests/test_lender_52_4_dryrun_923.py fails while the script and the files differ."""
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
KP = HERE.parent / "finlit" / "kpireg"
NAMES = ("periods", "bank_results", "lender_ratios", "nbfc_results")
SCRIPT = HERE / "lender_52_4_dryrun.py"
HEAD_END, TAIL_START = "SOURCES = {}\n", "\n\ndef load_reader"


def build(text: str) -> str:
    head = text[:text.index(HEAD_END) + len(HEAD_END)]
    tail = text[text.index(TAIL_START):]
    parts = [head]
    for n in NAMES:
        src = (KP / f"{n}.py").read_text()
        assert "'''" not in src and not src.endswith("\\"), n
        parts.append(f"SOURCES[{n!r}] = r'''{src}'''\n")
    return "".join(parts) + tail


if __name__ == "__main__":
    SCRIPT.write_text(build(SCRIPT.read_text()))
