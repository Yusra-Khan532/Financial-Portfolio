"""No text a member can read keeps an unfilled template placeholder (the coordinator, 27 Dec 2026).

B104's body once read "The US took {US_SHARE_713:.0f}% of India's smartphone exports": one string of the generator had lost its f-prefix, and
no test looked at the words themselves. This guard reads every text field of every Learn page FinLit serves (the packed file, every view; the
concept pages; the deep reports, whose FAQs are sections of the same pages) and of the Glossary and the F&O academy, and fails on any `{name}`,
`{name:format}`, `{name[...]}` or `{name.attr}` left in them. Link fields (href, url, path) carry route patterns such as /stocks/{company} by
design, and are the code's, not the reader's, so they are not read.
"""
import json
import re
from pathlib import Path

from finlit.learn import pack

BACKEND = Path(__file__).resolve().parents[1]
PLACEHOLDER = re.compile(r"\{[A-Za-z_]\w*(?:\[[^\]{}]*\])*(?:\.[A-Za-z_]\w*)*(?:![rsa])?(?::[^{}]*)?\}")
LINK_KEYS = {"href", "url", "path", "link", "src_url"}


def _texts(obj, where=""):
    if isinstance(obj, str):
        yield where, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k not in LINK_KEYS:
                yield from _texts(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _texts(v, f"{where}[{i}]")


def _found(name, obj):
    return [f"{name}{where}: …{t[max(0, m.start() - 50):m.end() + 20]}…" for where, t in _texts(obj) for m in PLACEHOLDER.finditer(t)]


def test_the_pattern_catches_each_placeholder_shape_and_leaves_ordinary_braces_alone():
    for bad in ("{US_SHARE_713:.0f}%", "{CO['VAML']['share_of_value_pct']}%", "{name}", "{row.value!r}", "{x:,}"):
        assert PLACEHOLDER.search(bad), bad
    for fine in ("{ }", "{1, 2}", "a {} b", "{0}", "x { y } z", "₹1,000"):
        assert not PLACEHOLDER.search(fine), fine


def test_no_learn_page_in_any_view_keeps_an_unfilled_placeholder():
    keys = pack.keys()
    assert len(keys) > 500, "the packed file should list every Learn page"
    bad = [h for doc_id, view in keys for h in _found(f"{doc_id}|{view}", pack.doc(doc_id, view))]
    assert not bad, "\n".join(bad)


def test_no_concept_or_deep_report_file_keeps_an_unfilled_placeholder():
    files = sorted((BACKEND / "finlit/learn/data/concepts").glob("*.json")) + sorted((BACKEND / "finlit/learn/data/deep").glob("*.json"))
    assert len(files) > 300
    bad = [h for f in files for h in _found(f.name, json.loads(f.read_text(encoding="utf-8")))]
    assert not bad, "\n".join(bad)


def test_the_glossary_and_the_fno_academy_keep_no_unfilled_placeholder():
    for rel in ("finlit/normalize/glossary_data.json", "finlit/data/fno_academy.json"):
        data = json.loads((BACKEND / rel).read_text(encoding="utf-8"))
        bad = _found(rel, data)
        assert not bad, "\n".join(bad)
