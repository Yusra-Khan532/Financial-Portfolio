"""The plan gate over every FAQ row of batches 1-12 (the coordinator, 28 Dec 2026): a free row never carries a figure whose only home on
FinLit is a section on a paid plan. A figure is fine when a free section holds it (a free section of a pack page's Quick view, of a Full
view no deep report replaces, of a deep report or of a concept page), or when the official source named beside it carries it. The check
reads each figure in its context, so an unrelated number elsewhere does not clear it. Figures in worked examples on assumed figures and in
FinLit's own practice sets are not held figures and are left out. Every figure still flagged must say what clears it, in NAMED."""
import glob
import html
import json
import lzma
import re
from pathlib import Path

import pytest

from finlit.learn import pack

ROOT = Path(__file__).resolve().parents[2]
ROWS_DIR = ROOT / "docs" / "finlit-ai" / "faq-rows"
NUM = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+\.\d+|\d+(?=%))(?!\w)")
STOP = set("which their there about after before above below while where these those would could share since under other years quarter "
           "crore lakh billion million percent".split())
WORKED = re.compile(r"(worked example|made-up|assumed figures|for example, (?:a|an|if)\b).*?(?=What to watch:|(?<=\. )FinLit |$)", re.S)

# Pages whose every FAQ row is read too, not only the batch rows: B50 and B53 (#2839, #2869) and, when present, the beginners' and later
# pages B98-B104 (#2763, #2764, #2801, #2838, #2848).
EXTRA_PAGES = {"B50", "B53", "B98", "B99", "B100", "B101", "B102", "B103", "B104"}

# Figures still flagged, each with what clears it: text the row or its page's source list carries (the official source named beside the
# figure), "page:<id>" (a concept page's free text holds it) or "pack:<id>" (a pack page's free Quick-view text holds it).
NAMED = {
    "BND-16": {"5": "Master Circular for Mutual Funds"},
    "ESG-06": {"65": "Master Circular for Mutual Funds"},
    "ESG-08": {"80": "Master Circular for Mutual Funds"},
    "ESG-09": {"65": "Master Circular for Mutual Funds"},
    "MAC-01": {"1.2": "World Economic Outlook, October 2026"},
    "DEA-03": {"25": "ICDR Regulations"},
    "FIS-15": {n: "the Commerce Ministry's figures released on 21 Jul 2026" for n in ("64,873", "45,158", "44,326")},
    "CMD-09": {n: "RBI data, via All India Radio" for n in ("95.93", "4.74")},
    "CTY-EM-02": {n: "IMF" for n in ("5.1", "1.5")},
    "CTY-IN-02": {"7.9": "pack:B07"},
    "MAC-28": {"52": "Box 1.1, 13 Oct 2026"},
    "PEQ-09": {"13.3": "Form 10-K, filed 27 Feb 2026"},
    "XIM-12": {"17.6": "DGCI&S"},
    "CMD-17": {"8.64": "MoSPI"},
    "MAC-08": {"29.5": "page:B57"},
    "PRT-02": {"60": "60/40"},
    "B53|What is US inflation now?": {"8.6": "BLS, 10 Dec 2026"},
    "BGB-08": {"15": "consolidated chapter 1 (Trading)"},
    "BGC-01": {"12.5": "pack:B07"},
    "BGC-12": {"120": "Issue of Capital and Disclosure Requirements Regulations, 2018",
               "15": "Issue of Capital and Disclosure Requirements Regulations, 2018"},
}


def _text(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h or "")).split())


def _sec_text(s):
    return _text((s.get("lead") or "") + " " + (s.get("body_html") or "") + " " + json.dumps(s.get("blocks") or "", ensure_ascii=False))


def _words(s):
    return {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z\-]{4,}", s)} - STOP


def _ctx(t, n, k=70):
    for m in re.finditer(r"(?<![\d.,])" + re.escape(n) + r"(?![\d]|[.,]\d)", t):
        yield t[max(0, m.start() - k): m.end() + k]


def _like(t, n, row_ctx):
    return any(len(_words(c) & row_ctx) >= 2 for c in _ctx(t, n))


def _held_part(a):
    if "FinLit's own" in a and "Answer:" in a:
        return ""
    return WORKED.sub(" ", a)


@pytest.fixture(scope="module")
def site():
    free, paid, pack_free = [], [], {}
    deep_ids = set(pack.deep_ids())
    with lzma.open(pack.DATA / "docs.jsonl.xz", "rt", encoding="utf-8") as f:
        for line in f:
            k, _, j = line.partition("\t")
            doc_id, view = k.split("|")
            if view == "full" and doc_id in deep_ids:       # a deep report replaces that Full view (pack.py, task #754)
                continue
            for s in json.loads(j).get("sections", []):
                t = _sec_text(s)
                (free if s.get("access") == "free" else paid).append(t)
                if s.get("access") == "free" and view == "quick":
                    pack_free[doc_id] = pack_free.get(doc_id, "") + " " + t
    for doc_id in deep_ids:
        d = pack.doc(doc_id, "full")
        for s in d["sections"]:
            (free if s.get("access") == "free" else paid).append(_sec_text(s))
    concepts, faqs = {}, {}
    for cid, p in pack.concept_files().items():
        d = json.loads(p.read_text(encoding="utf-8"))
        concepts[cid] = d
        for s in d["sections"]:
            if s["key"] == "faq":
                for q, a in re.findall(r"<summary>(.*?)</summary><div>(.*?)</div></details>", s["body_html"], re.S):
                    faqs.setdefault(_text(q), []).append((cid, _text(a)))
            else:
                (free if s.get("access") == "free" else paid).append(_sec_text(s))
    rows, seen = [], set()
    for md in glob.glob(str(ROWS_DIR / "batch-*.md")):
        for rid, q in re.findall(r"^## (\S+): (.*)$", Path(md).read_text(encoding="utf-8"), re.M):
            for cid, a in faqs.get(q.strip(), []):
                rows.append((rid, cid, a))
                seen.add((cid, q.strip()))
    for q, places in faqs.items():                          # every other FAQ row of the pages the combined PR brings (EXTRA_PAGES)
        for cid, a in places:
            if cid in EXTRA_PAGES and (cid, q) not in seen:
                rows.append((f"{cid}|{q}", cid, a))
    return {"free": free, "paid": paid, "pack_free": pack_free, "concepts": concepts, "rows": rows}


def _flags(site):
    out = []
    for rid, cid, a0 in site["rows"]:
        a = _held_part(a0)
        for n in sorted(set(NUM.findall(a)), key=a.index):
            rc = set().union(*[_words(c) for c in _ctx(a, n)])
            if any(_like(t, n, rc) for t in site["free"]):
                continue
            if any(_like(t, n, rc) for t in site["paid"]):
                out.append((rid, cid, n, a0))
    return out


def test_every_batch_row_is_read(site):
    ids = {r[0] for r in site["rows"]}
    assert len(site["rows"]) >= 180 and {"CMD-14", "XIM-16", "ALT-15", "PRT-16"} <= ids
    pages = {cid for rid, cid, _ in site["rows"] if "|" in rid}
    assert {"B50", "B53"} <= pages and pages <= EXTRA_PAGES


def test_no_row_carries_a_figure_held_only_on_a_paid_plan(site):
    bad = []
    for rid, cid, n, row in _flags(site):
        ev = NAMED.get(rid, {}).get(n)
        if ev is None:
            bad.append((rid, cid, n))
            continue
        d = site["concepts"][cid]
        src = _text(next(s for s in d["sections"] if s["key"] == "src")["body_html"])
        if ev.startswith("page:"):
            other = site["concepts"][ev[5:]]
            ok = any(n in _sec_text(s) for s in other["sections"] if s.get("access") == "free")
        elif ev.startswith("pack:"):
            ok = n in site["pack_free"].get(ev[5:], "")
        else:
            ok = ev in row or ev in src
        if not ok:
            bad.append((rid, cid, n, ev))
    assert not bad, bad


# CMD-14 and XIM-16 (batch 10) printed the anti-dumping duty and case list that FinLit holds only in the paid sections of its Trade policy
# and tariffs page; each now says where the figure it keeps is free, and XIM-16 where the list is.
DUTY_ROWS = {"CMD-14": ["(Ministry of Finance, on FinLit's Ferrous Metals page)"],
             "XIM-16": ["is in its sections on the Gold and Platinum plans", "FinLit's Ferrous Metals page shows (Ministry of Finance)"]}


def test_the_paid_only_duty_figures_are_gone(site):
    seen = set()
    for rid, cid, a in site["rows"]:
        if rid in DUTY_ROWS:
            seen.add(rid)
            assert "$223.82" not in a and "27 Jan 2027" not in a and "CRNO" not in a and "hot-rolled" not in a, rid
            assert "on FinLit's Trade policy and tariffs page)" not in a, rid
            for n in DUTY_ROWS[rid]:
                assert n in a, (rid, n)
    assert seen == set(DUTY_ROWS)
