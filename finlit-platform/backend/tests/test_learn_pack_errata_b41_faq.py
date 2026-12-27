"""AI-CONTENT's pack corrections of 27 Dec 2026 (the coordinator's pack order, after #2810's rows): B41's category, life cycle and
duration lines (SEBI's Master Circular for Mutual Funds of 20 Mar 2026), the two FAQ splits (B25 SIPs, MKT-19; B39, ECO-04), and two errata
rows in the member's words, XIM-02 (services exports this year, IT software page, both views) and BNK-01 (loans and deposits, B15), each
from figures its page already holds. Each correction is in data/pack_errata.json and applied once in the pack."""
import html
import json
import lzma
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data"
ADVICE = re.compile(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", re.I)
POINTER = re.compile(r"\bthis page\b|\bhere\b|\((?:above|below)\)", re.I)
IT = "A-B-information-technology--it-software--computers-software-consulting"


def _pack():
    out = {}
    with lzma.open(DATA / "docs.jsonl.xz", "rt", encoding="utf-8") as f:
        for ln in f:
            k, body = ln.split("\t", 1)
            out[k] = json.loads(body)
    return out


def _faq(doc):
    body = next(s for s in doc["sections"] if s["key"] == "faq")["body_html"]
    return {html.unescape(q): " ".join(html.unescape(re.sub(r"<[^>]+>", " ", a)).split())
            for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", body, re.S)}


def _mine():
    rows = json.loads((DATA / "pack_errata.json").read_text(encoding="utf-8"))
    return [r for r in rows if r["doc"] in ("B41|quick", "B15|quick", f"{IT}|quick", f"{IT}|full")
            or "MKT-19" in r["why"] or "ECO-04" in r["why"]]


def test_every_correction_of_mine_is_applied_once():
    pack = _pack()
    mine = _mine()
    assert len(mine) >= 9
    for r in mine:
        body = json.dumps(pack[r["doc"]], ensure_ascii=False)
        new = json.dumps(r["new"], ensure_ascii=False)[1:-1]
        assert body.count(new) >= 1, (r["doc"], r["new"][:60])


def test_xim02_row_in_the_members_words_on_both_views():
    pack = _pack()
    for v in ("quick", "full"):
        rows = _faq(pack[f"{IT}|{v}"])
        a = rows["How did India's services exports grow this year?"]
        first = re.split(r"(?<=\.)\s+(?=[A-Z])", a)[0]
        assert len(first.split()) <= 45
        for f in ["grew 9.7% in April–October 2026", "$256.8 billion", "6.7% in October alone", "$37.5 billion", "(RBI, 30 Nov 2026)", "18.7%"]:
            assert f in a, (v, f)
        assert "How big are India's services exports?" in rows
        assert not ADVICE.search(a) and not POINTER.search(a)


def test_bnk01_loans_and_deposits_in_the_members_words():
    rows = _faq(_pack()["B15|quick"])
    assert "How fast is bank credit growing?" not in rows
    a = rows["How fast are bank loans and deposits growing in India?"]
    first = re.split(r"(?<=\.)\s+(?=[A-Z])", a)[0]
    assert first.startswith("Bank loans grew 20.3% and deposits 16.8% in the year to 30 Nov 2026") and len(first.split()) <= 45
    for f in ["82.9% from 80.5%", "services grew 24.3%", "industry 18.1%", "personal loans 15.1%", "11 Dec 2026", "30 Nov 2026"]:
        assert f in a, f
    assert "led by" not in a and "Bank loans: 8 answers" not in a
    assert not ADVICE.search(a) and not POINTER.search(a)
    assert "18 Dec" not in a and "31 Dec" not in a      # release dates already past are not promised
