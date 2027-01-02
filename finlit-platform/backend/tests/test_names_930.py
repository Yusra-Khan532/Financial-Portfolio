"""Task #930: the 0 to 100 number is "Prism Fundamental" and its fourth part is "Safety index" in every text the server sends to a page, as on the pages
themselves (the website's own test, scoreBadge542, reads only the website's files). Old names typed by a member, and lists, baskets and reasons stored
under the old names, work as before."""
import ast
import hashlib
import json
import re
from pathlib import Path

import pytest

from finlit.presets import engine, history, record, registry
from finlit.screener import basket_log as bl
from finlit.screener import ql
from finlit.screener.catalog import BY_KEY

ROOT = Path(__file__).resolve().parents[1] / "finlit"
OLD = re.compile(r"(?i:fundamental prism score)|Prism [Ss]core(?!s)|Prism Risk|\bRisk (?:part|score|pillar)\b|\bPrism \d+ or more|\bLow Risk\b"
                 r"|(?:Quality|Valuation|Profitability)(?:,| and| ·) Risk\b|\bRisk and (?:Quality|Valuation|Growth)|\bRisk (?:below|above|\d)|\bPrism (?:below|above) \d|\bhigh on Risk\b|\bRisk \{")


def _texts(path: Path):
    """Every text of a Python file but its comments and docstrings."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return [(n.lineno, n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def test_no_page_text_sent_by_the_server_uses_an_old_name():
    stored = {"fundamental prism score", *history.OLD_REASONS, *(old for _, old in bl.SIG_NAMES)}          # typed by a member or stored before: read, never shown
    hits = []
    for f in [*(ROOT / "presets").glob("*.py"), *(ROOT / "screener").glob("*.py"), *(ROOT / "portfolio_page").glob("*.py"), ROOT / "seo_pages.py"]:
        hits += [f"{f.name}:{n}: {t[:90]}" for n, t in _texts(f) if t not in stored and OLD.search(t)]
    for f in (ROOT / "presets").glob("*.json"):
        hits += [f"{f.name}: {m.group(0)}" for m in OLD.finditer(f.read_text(encoding="utf-8"))]
    metrics = json.loads((ROOT / "normalize" / "glossary_data.json").read_text(encoding="utf-8"))["metrics"]
    hits += [f"glossary {k}: {v}" for k, v in metrics.items() if k.startswith("prism_") and OLD.search(json.dumps(v))]
    assert hits == []
    assert BY_KEY["prism_final"].label == metrics["prism_final"]["label"] == registry.PRISM.label == "Prism Fundamental"
    assert BY_KEY["prism_risk"].label == metrics["prism_risk"]["label"] == "Safety index"


@pytest.mark.parametrize("typed,key", [
    ("Prism Fundamental", "prism_final"), ("prism fundamental", "prism_final"), ("PrismFundamental", "prism_final"), ("Prism Fundamental score", "prism_final"),
    ("Fundamental Prism score", "prism_final"), ("Prism score", "prism_final"), ("prism_final", "prism_final"),
    ("prism_fundamental", "prism_fundamental"), ("Prism Growth & Profitability", "prism_fundamental"),
    ("Safety index", "prism_risk"), ("Prism Risk", "prism_risk"), ("prism_risk", "prism_risk")])
def test_the_query_builder_reads_the_new_and_the_old_names(typed, key):
    """Until now "Prism Fundamental > 60" was read as the Growth & Profitability part, whose key reads the same: a list of other companies, with no message."""
    a = ql.analyze(f"{typed} > 60 AND ROE > 10", "gold")
    assert a.ok and a.root.items[0].l.key == key
    again = ql.analyze(ql.canonical(a.root), "gold")
    assert again.ok and again.root.items[0].l.key == key                        # written out with its real name, it is the same rule


def test_a_saved_basket_keeps_its_mark_through_the_new_names():
    """The mark is made from names. Changed, every basket on these two would count as edited that night, and its "joined" and "left" would be lost."""
    root = ql.analyze("Prism Fundamental > 60 AND Safety index > 50 AND ROE > 10", "gold").root
    old = ql.canonical(root).replace("Prism Fundamental", "Fundamental Prism score").replace("Safety index", "Prism Risk")
    assert "Fundamental Prism score > 60" in old and "Prism Risk > 50" in old
    assert bl.qsig("", False, root) == hashlib.sha1(old.encode(), usedforsecurity=False).hexdigest()[:16]
    assert bl.qsig("", True, root) == hashlib.sha1((old + "|recent").encode(), usedforsecurity=False).hexdigest()[:16]
    assert bl.qsig("", False, root) == bl.qsig("", False, ql.analyze("Fundamental Prism score > 60 AND Prism Risk > 50 AND ROE > 10", "gold").root)


def test_why_a_company_left_uses_the_new_names_also_for_reasons_stored_before():
    assert history.reason_words("Prism Fundamental 60 or more") == "its Prism Fundamental score weakened"
    assert history.reason_words("Safety index 50 or more") == "its Safety index weakened"
    assert history.reason_words("Prism Growth & Profitability 50 or more") == "its Growth score weakened"
    assert history.reason_now("its Prism score weakened") == "its Prism Fundamental score weakened"
    assert history.reason_now("its Risk score weakened") == "its Safety index weakened"
    assert history.reason_now("its trend weakened") == "its trend weakened" and history.reason_now(None) is None
    assert record.reason_now is history.reason_now


def test_every_screen_rule_names_its_reason():
    """A rule's own label still finds its reason: no rule on the two renamed figures falls back to the general sentence."""
    for key in ("zmin", "zrmin"):
        label = engine.PRISM_PARAMS[key][1].format(n=50)
        assert history.reason_words(label) != history.GENERIC, label
