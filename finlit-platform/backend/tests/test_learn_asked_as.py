"""learn/data/asked_as.json (the coordinator, 29 Dec 2026): for every concept FAQ row, 8 to 20 other wordings a beginner in India types, for
WRITER's finding step to match against. Shape: {"<page id>": {"<the row's question, exact>": ["other wording", ...]}}.

Checked here without any model: every key is a real row's question on that page and every row has its wordings; 8 to 20 each; no wording
twice anywhere after lower-casing (nor equal to any row's own question); no advice wording. That each wording is nearer to its own row than to
any other is checked with FinLit's embedding model by scripts/asked_as_check.py (it needs the model's files, so it is not a test)."""
import html
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
ASKED = json.loads((DATA / "asked_as.json").read_text(encoding="utf-8"))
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
            # at most 20 (12 until the coordinator raised it, 29 Dec 2026 21:00 IST: a field's share of right answers in a fresh 100 rose with
            # its density of wordings, 81 against 42; scripts/asked_as_check.py still keeps each wording nearest its own row)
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
