"""learn/data/asked_as.json (the coordinator, 29 Dec 2026): for every concept FAQ row, 8 to 20 other wordings a beginner in India types, for
WRITER's finding step to match against. Shape: {"<page id>": {"<the row's question, exact>": ["other wording", ...]}}.

Checked here without any model: every key is a real row's question on that page and every row has its wordings; 8 to 20 each (the coordinator, 30 Dec 2026: 20, as C2 sets in batch 24); no wording
twice anywhere after lower-casing (nor equal to any row's own question); no advice wording. That each wording is nearer to its own row than to
any other is checked with FinLit's embedding model by scripts/asked_as_check.py (it needs the model's files, so it is not a test)."""
import html
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
FILE = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
ASKED = {k: v for k, v in FILE.items() if k != "glossary"}     # the page rows; a Glossary term's wordings are checked on their own below
# advice phrasings: a wording may say "buy" or "sell" as members do ("how to buy shares"), never ask what to buy or whether to;
# "best days" is B59's own subject (the market's best and worst days), not advice
ADVICE = re.compile(r"\b(should (i|we|you) (buy|sell|hold|invest|exit|book)|which (stock|share|fund|mf|ipo)s? (to|should)|best(?! (and worst )?(market |trading )?days?)|target price|"
                    r"multibagger|recommend\w*|tips? to (buy|sell))\b", re.I)


def _rows():
    out = {}
    for p in sorted((DATA / "concepts").glob("B*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        faq = next((s for s in d["sections"] if s["key"] == "faq"), None)
        if faq:
            out[p.stem] = [html.unescape(re.sub(r"<[^>]+>", "", q)).strip()
                           for q in re.findall(r"<summary>(.*?)</summary>", faq["body_html"], re.S)]
    return out


def _norm(s):
    return " ".join(re.sub(r"[^\w₹%&/+' -]", " ", s.lower()).split())


def test_every_key_is_a_real_row_and_every_row_has_its_wordings():
    rows = _rows()
    assert set(ASKED) == set(rows)
    for page, qs in rows.items():
        assert set(ASKED[page]) == set(qs), (page, set(qs) ^ set(ASKED[page]))


def test_each_row_has_eight_to_twelve_wordings_none_empty():
    for page, qs in ASKED.items():
        for q, ws in qs.items():
            assert 8 <= len(ws) <= 20, (page, q, len(ws))
            assert all(isinstance(w, str) and len(w.split()) >= 2 and w == w.strip() for w in ws), (page, q)


def test_no_wording_twice_anywhere_nor_equal_to_a_rows_own_question():
    seen = {_norm(q): ("row", p, q) for p, qs in _rows().items() for q in qs}
    for page, qs in ASKED.items():
        for q, ws in qs.items():
            for w in ws:
                k = _norm(w)
                assert k not in seen, (page, q, w, seen.get(k))
                seen[k] = (page, q)


def test_no_wording_carries_advice_words():
    for page, qs in ASKED.items():
        for q, ws in qs.items():
            for w in ws:
                assert not ADVICE.search(w), (page, q, w)


def test_the_glossary_key_names_terms_and_its_wordings_are_clean_and_never_twice():
    """The "glossary" key (the coordinator, 30 Dec 2026): {"<term as the Glossary spells it, or an alias>": ["wording", ...]}. Each name is a
    Glossary term or alias; 2 to 20 wordings, each two words or more; none twice anywhere (rows, page wordings, another term); no advice; no
    listed company named."""
    terms = FILE.get("glossary") or {}
    if not terms:
        return
    g = json.loads((DATA.parents[1] / "normalize" / "glossary_data.json").read_text(encoding="utf-8"))["terms"]
    names = {_norm(n) for t in g for n in [t.get("term") or "", *(t.get("aliases") or [])] if n}
    seen = {_norm(q): ("row", p, q) for p, qs in _rows().items() for q in qs}
    seen.update({_norm(w): (p, q) for p, qs in ASKED.items() for q, ws in qs.items() for w in ws})
    from finlit.ask.companies import _cache, find
    for name, ws in terms.items():
        assert _norm(name) in names, name
        assert 2 <= len(ws) <= 20, (name, len(ws))
        for w in ws:
            assert isinstance(w, str) and len(w.split()) >= 2 and w == w.strip(), (name, w)
            assert not ADVICE.search(w), (name, w)
            k = _norm(w)
            assert k not in seen, (name, w, seen.get(k))
            seen[k] = ("glossary", name)
            if _cache.get("names"):
                assert not find(w, _cache["names"], _cache.get("symbols") or set(), 1), (name, w)
