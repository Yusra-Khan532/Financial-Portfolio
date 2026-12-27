"""Task #890 step e, the mixed sentence (the coordinator, 24 Dec 2026, from A3-odd's pre-launch check: 22 of 25 reports). A sentence that keeps a
written "(prices of 20 Dec 2026)" because it also holds written prices showed its live figures with tonight's values under that label: the tyres
overview read "Balkrishna Industries ₹43,941 Cr (28.7%), Apollo Tyres ₹28,005 Cr (17.4%) … (prices of 20 Dec 2026)" with ₹43,941 Cr of 24 Dec.

1. In a sentence that keeps a written "prices of <date>", every live figure shows its written value, marked as written ("lv lv-old", title "As
   written on <that date>"), so the whole sentence is one day and the label is true.
2. A sentence of live figures only still says the night's date with the night's figures; a table keeps its own; "₹100 Cr or more" is a threshold.
3. Every deep report: no sentence holds a filled live figure beside a written "prices of" date that is not the night's.
"""
import glob
import html
import json
import re
from pathlib import Path

from finlit.learn import figures as F
from finlit.learn import onedate as D
from finlit.learn import pack

TYRES = ('<p><b>Shape.</b> FinLit counts 19 listed companies here, worth ₹<span class="lv" data-lv="a:total_value_cr:0g">1,60,536</span> Cr together on '
         '<span class="lv" data-lv="d">20 Dec 2026</span>. Value is concentrated in a handful of makers. In order of value, <a class="kd-lk2" '
         'href="/stocks/MRF">MRF</a> is worth ₹<span class="lv" data-lv="c:MRF:market_cap:0g">55,391</span> Cr (34.5% of the total), <a class="kd-lk2" '
         'href="/stocks/BALKRISIND">Balkrishna Industries</a> ₹<span class="lv" data-lv="c:BALKRISIND:market_cap:0g">46,109</span> Cr (28.7%), '
         '<a class="kd-lk2" href="/stocks/APOLLOTYRE">Apollo Tyres</a> ₹28,005 Cr (17.4%), <a class="kd-lk2" href="/stocks/CEATLTD">CEAT</a> ₹14,317 Cr '
         '(8.9%) and <a class="kd-lk2" href="/stocks/JKTYRE">JK Tyre</a> ₹10,119 Cr (6.3%) (prices of 20 Dec 2026). The five together hold '
         '<span class="lv" data-lv="a:top5_share_pct:1">95.9</span>% of the value and the ten largest <span class="lv" data-lv="a:top10_share_pct:1">99.5'
         '</span>%.</p>')
FIGS = {"as_of": "2026-12-24", "group": {"total_value_cr": 158000.0, "top5_share_pct": 96.1, "top10_share_pct": 99.6, "median_return_1y": -20.1,
                                         "companies": 13},
        "companies": {"MRF": {"market_cap": 54000.0, "pe": 30.0}, "BALKRISIND": {"market_cap": 43941.0}, "INDIGO": {"market_cap": 208000.0, "pe": 41.5}}}


def lv(key, text):
    return f'<span class="lv" data-lv="{key}">{text}</span>'


def _plain(h):
    return html.unescape(re.sub(r"<[^>]+>", "", h))


def test_the_tyres_sentence_shows_its_written_figures_under_its_written_date():
    out = F.fill(TYRES, FIGS, "2026-12-20")
    p = _plain(out)
    assert "MRF is worth ₹55,391 Cr (34.5% of the total), Balkrishna Industries ₹46,109 Cr (28.7%)" in p     # the written values
    assert "₹43,941" not in p and "₹54,000" not in p and "(prices of 20 Dec 2026)" in p
    assert out.count('class="lv lv-old" title="As written on 20 Dec 2026"') == 2
    assert "worth ₹1,58,000 Cr together on 24 Dec 2026" in p            # a sentence without a written date: the night's figures and date
    assert "hold 96.1% of the value and the ten largest 99.6%" in p
    assert "data-w" not in out


def test_an_all_live_sentence_still_takes_the_nights_date_and_figures():
    h = f"<p>The median one-year return across the {lv('a:companies:0', '4')} is {lv('a:median_return_1y:1s', '−18.0')}% (prices of 20 Dec 2026).</p>"
    p = _plain(F.fill(h, FIGS, "2026-12-20"))
    assert p.endswith("across the 13 is −20.1% (prices of 24 Dec 2026).")
    h = f"<p>The median moved {lv('a:median_return_1y:1s', '−18.0')}% across the companies worth ₹100 Cr or more (prices of 20 Dec 2026).</p>"
    assert _plain(F.fill(h, FIGS, "2026-12-20")).endswith("−20.1% across the companies worth ₹100 Cr or more (prices of 24 Dec 2026).")


def test_a_mixed_snapshot_or_valuation_sentence_keeps_one_day():
    h = (f"<h3>InterGlobe Aviation</h3><p>It is worth ₹{lv('c:INDIGO:market_cap:0g', '2,15,845')} Cr and trades at "
         f"{lv('c:INDIGO:pe:1', '40.0')}× earnings, against SpiceJet's ₹3,410 Cr (prices of 20 Dec 2026). Its P/E is {lv('c:INDIGO:pe:1', '40.0')}×.</p>")
    out = F.fill(h, FIGS, "2026-12-20")
    p = _plain(out)
    assert "worth ₹2,15,845 Cr and trades at 40.0× earnings, against SpiceJet's ₹3,410 Cr (prices of 20 Dec 2026)" in p
    assert p.endswith("Its P/E is 41.5×.")                              # the next sentence has no written date: the night's figure
    assert out.count("lv-old") == 2 and "data-w" not in out


def test_a_table_whose_caption_keeps_a_written_date_shows_its_live_cells_as_written():
    t = (f"<table><caption>The largest makers, prices of 20 Dec 2026</caption><tr><th>Company</th><th>Value ₹ Cr</th><th>P/E</th></tr>"
         f"<tr><td>MRF</td><td>{lv('c:MRF:market_cap:0g', '55,391')}</td><td>{lv('c:MRF:pe:1', '29.0')}</td></tr>"
         f"<tr><td>Apollo Tyres</td><td>28,005</td><td>18.2</td></tr></table>")
    out = F.fill(t, FIGS, "2026-12-20")
    assert "55,391" in out and "29.0" in out and "54,000" not in out and "30.0" not in out
    assert out.count('class="lv lv-old" title="As written on 20 Dec 2026"') == 2 and "prices of 20 Dec 2026" in out and "data-w" not in out
    plain = f"<table><caption>The largest makers</caption><tr><td>MRF</td><td>{lv('c:MRF:market_cap:0g', '55,391')}</td></tr></table>"
    assert "54,000" in F.fill(plain, FIGS, "2026-12-20")              # a table without a written price date: the night's figures


def test_a_kept_figure_keeps_its_behaviour():
    kept = f"<p>Akasa is worth ₹{lv('c:AKASA:market_cap:0g', '9,000')} Cr and SpiceJet ₹3,410 Cr (prices of 20 Dec 2026).</p>"
    out = F.fill(kept, FIGS, "2026-12-20")
    assert "9,000" in out and 'title="As written on 20 Dec 2026"' in out and "data-w" not in out


def test_align_alone_is_pure():
    h = '<p>The median is <span class="lv" title="x">−20.1</span>% (prices of 20 Dec 2026).</p>'
    assert D.align(h, "2026-12-23").count("(prices of 23 Dec 2026)") == 1 and D.align(h, None) == h


def test_every_deep_report_has_no_nights_figure_under_an_older_written_date():
    def nightly(key, figs):                 # every figure the night holds, a value no report writes; the date mark the night's day
        p = F.key_parts(key)
        return "24 Dec 2031" if p == ["d"] else ("rose" if p[0] == "w" else "77,777")
    real = F.text_for
    F.text_for = nightly
    reverted = sentences = 0
    try:
        for f in sorted(glob.glob(str(pack.DEEP / "*.json"))):
            rep = json.loads(Path(f).read_text())
            for s in rep["sections"]:
                for fld in ("lead", "body_html"):
                    h = s.get(fld) or ""
                    if 'class="lv"' not in h:
                        continue
                    out = F.fill(h, {"as_of": "2031-12-24"}, "2026-12-20")
                    assert "data-w" not in out, rep["doc_id"]
                    n = out.count('title="As written on ')
                    reverted += n
                    sentences += len({m.group(1) for m in re.finditer(r'title="As written on ([^"]+)"', out)}) and n and 1 or 0
                    for tb in re.findall(r"<table\b[\s\S]*?</table>", out):      # a table that keeps a written price date: no night's figure
                        dates = set(re.findall(r"prices of (\d{1,2} [A-Z][a-z]{2} 20\d\d)", _plain(tb))) - {"24 Dec 2031"}
                        assert not (dates and re.search(r'<span class="lv"(?! lv-old)', tb)), (rep["doc_id"], _plain(tb)[:160])
                    body = re.sub(r"<table\b[\s\S]*?</table>", " ", out)
                    for blk in re.split(D._BLOCK_TAG.pattern, body, flags=re.I):      # the module's own block edges
                        t = re.sub(r'<span class="lv lv-old"[^>]*>[^<]*</span>', "¤", blk)
                        t = re.sub(r'<span class="lv"[^>]*>[^<]*</span>', "§", t)
                        t = _plain(t)
                        for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z§¤(])", t):
                            for m in re.finditer(r"prices of (\d{1,2} [A-Z][a-z]{2} 20\d\d)", sent):
                                assert not (m.group(1) != "24 Dec 2031" and "§" in sent), (rep["doc_id"], sent[:200])
    finally:
        F.text_for = real
    assert reverted >= 1000                 # measured when written; see onedate.py
