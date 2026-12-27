"""The wording PR (task #909, the coordinator's rules of 27 Dec 2026): internal names out of the deep reports.

- No deep report's text (sections and aspects) holds an internal name outside a quotation: the team's pack, the fact file or its builder, the
  KPI registry's build state, plan layers or task numbers (scripts/deep_report_audit.internal_words, also run by the audit).
- Every rewritten sentence in the change log (docs/learn-deep/wording-909/changes.jsonl) keeps its figures (numbers outside internal tags and
  dates) and every date it had; a date may only be added.
- The generator's member-facing strings carry none of the internal names either.
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import deep_report_audit as A  # noqa: E402

DEEP = sorted((ROOT / "finlit" / "learn" / "data" / "deep").glob("*.json"))
LOG = ROOT.parent / "docs" / "learn-deep" / "wording-909" / "changes.jsonl"
DATE = re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w* 20\d\d\b")
TAG = re.compile(r"task #\d+|layer L\w+|plan A\d+\w*|\bL1a\b|#\d+")
NUM = re.compile(r"(?<![\w#])[−-]?\d[\d,]*(?:\.\d+)?")


def _figures(t):
    return collections.Counter(n.replace(",", "") for n in NUM.findall(DATE.sub(" ", TAG.sub(" ", t))))


def test_no_deep_report_holds_an_internal_name():
    bad = {}
    for f in DEEP:
        errs = A.internal_words(json.loads(f.read_text(encoding="utf-8")))
        if errs:
            bad[f.stem] = errs[:3]
    assert bad == {}, bad


def test_the_audit_rule_catches_each_internal_name_and_spares_a_quotation():
    for phrase in ("the team's pack of 11 Dec 2026 records it", "FinLit's fact file holds no rows", "the fact builder adds it",
                   "the Industry KPI registry is not built yet", "(the registry's task, UPGRADE-PLAN layer L1a)", "the filings work of task #763",
                   "in the team's figures", "FinLit's file holds no series"):
        doc = {"sections": [{"key": "meth", "body_html": f"<p>{phrase}.</p>"}], "aspects": {}}
        assert A.internal_words(doc), phrase
    quoted = {"sections": [{"key": "risk", "body_html": "<p>The company called it \u201cthe pack of the season\u201d.</p>"}], "aspects": {}}
    assert A.internal_words(quoted) == []
    plain = {"sections": [{"key": "money", "body_html": "<p>Kiran Print-pack's margin and a pack's afterlife are words, not names.</p>"}],
             "aspects": {}}
    assert A.internal_words(plain) == []


def test_every_rewritten_sentence_keeps_its_figures_and_dates():
    rows = [json.loads(line) for line in LOG.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) > 3000
    for r in rows:
        assert _figures(r["old"]) == _figures(r["new"]), r
        assert not (collections.Counter(DATE.findall(r["old"])) - collections.Counter(DATE.findall(r["new"]))), r


def test_the_generator_writes_no_internal_name_for_members():
    src = (ROOT / "finlit" / "learn" / "autowrite" / "sections.py").read_text(encoding="utf-8")
    for s in ("with results in the fact file", "see the fact file's reason", "official figures in the team's pack",
              "the fact builder adds it when FinLit holds it", "'not in the fact file yet'"):
        assert s not in src, s
