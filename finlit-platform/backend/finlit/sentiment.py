"""Task #365 (Chinmay, 24 Nov 2026): a sentiment score for every news item and exchange filing, from a financial-news language model.

Each item gets a score from -1 (clearly negative) to +1 (clearly positive): P(positive) - P(negative) from the model, as the team's plan
(FinBERT News Sentiment Model: Project Plan, phase 2) defines it, plus the three probabilities, the model version and the time it was scored, so the
items can be re-banded or re-scored later. The bands are the plan's draft:
    +0.5 to +1   clearly positive          -0.1 to +0.1   neutral
    +0.1 to +0.5 mildly positive           -0.5 to -0.1   mildly negative       -1 to -0.5   clearly negative
It describes the wording of what was published, nothing more: it is not a view on the share and not advice.

The model (scripts/export_sentiment_model.py) is an int8 ONNX file read with onnxruntime alone, one thread, one text of at most 128 tokens per call
(22 Dec 2026, BATCH below), about 160 MB loaded and scoring. The text is the headline plus the start of the summary (the plan's
"headline plus lead"). When the model file is missing (a local run, the demo) every call returns None and nothing is stored."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

MODEL_DIR = Path(os.environ.get("SENTIMENT_MODEL_DIR", "/app/models/sentiment"))
MAX_TOKENS = 128
# 22 Dec 2026 (for #899; tests/test_sentiment_one_at_a_time_899.py): one text per call. The int8 model quantizes activations with one scale for the
# whole batch, so in batches of 32 a headline's score depended on its batch-mates (8 of 256 headlines changed band, one moved 1.83); read alone,
# a text always gets the same score. With the memory arena and pattern off (session_options) the peak of 100 texts of 128 tokens fell from 492 MB
# to 174 MB, and a text is read faster than in a padded batch (1,000 texts in 35.8 s on one thread).
BATCH = 1


def session_options():
    """onnxruntime's options for the model: one thread, and no memory arena or memory pattern (they kept the largest batch's buffers for the
    whole process: market-mood's measured p95 was 465 MB)."""
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = int(os.environ.get("SENTIMENT_THREADS", "1"))
    opts.inter_op_num_threads = 1
    from .ortopts import apply as _ort_apply
    _ort_apply(opts)                    # the memory arena off (finlit/ortopts.py, 22 Dec 2026; ORT_CPU_ARENA=on switches it back)
    opts.enable_mem_pattern = False
    return opts


@dataclass(frozen=True)
class Score:
    score: float      # P(positive) - P(negative), -1 .. +1
    pos: float
    neu: float
    neg: float


def band(score: Optional[float]) -> Optional[str]:
    """The plan's five draft bands; the edges +0.1 and +0.5 belong to the band above, -0.1 and -0.5 to the band below the middle."""
    if score is None:
        return None
    if score >= 0.5:
        return "clearly_positive"
    if score >= 0.1:
        return "positive"
    if score > -0.1:
        return "neutral"
    if score > -0.5:
        return "negative"
    return "clearly_negative"


_SPACE = re.compile(r"\s+")
# "Updates: X Limited has informed the Exchange regarding 'Y'" -> "Y": the exchange's own frame says nothing about the news and drowns it
_FRAME = re.compile(r"^(?:[A-Z][\w &/-]{0,40}:\s*)?.{0,120}?\bhas informed the Exchange (?:about|regarding|that)\s*(?:a |an |the )?", re.I)


def text_of(title: Optional[str], summary: Optional[str] = None, filing: bool = False) -> str:
    """The headline without the exchange's "X has informed the Exchange regarding" frame, plus the start of the summary when it adds something
    (the tokenizer cuts the rest at 128 tokens). Task #469 (v1.1 Section 4, L2): for an exchange filing (`filing`), the subject line is only ever a
    header to real content, so with no summary there is no text at all ("") and the item is Not scored."""
    if filing and not _SPACE.sub(" ", summary or "").strip():
        return ""
    t = _SPACE.sub(" ", (title or "")).strip()
    t = _FRAME.sub("", t).strip(" '\"") or t
    s = _SPACE.sub(" ", (summary or "")).strip()
    if s and s.lower() not in t.lower():
        t = f"{t}. {s[:600]}" if t else s[:600]
    return t


class Model:
    def __init__(self, folder: Path):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        meta = json.loads((folder / "meta.json").read_text())
        self.version: str = meta["version"]
        labels = [x.lower() for x in meta["labels"]]
        self._i = (labels.index("positive"), labels.index("neutral"), labels.index("negative"))
        self._s = ort.InferenceSession(str(folder / "model.onnx"), session_options(), providers=["CPUExecutionProvider"])
        self._t = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._t.enable_truncation(MAX_TOKENS)
        self._t.enable_padding(pad_id=self._t.token_to_id("<pad>") or 1, pad_token="<pad>")
        self._np = np

    def score(self, texts: Sequence[str]) -> List[Optional[Score]]:
        np = self._np
        out: List[Optional[Score]] = []
        for i in range(0, len(texts), BATCH):
            chunk = list(texts[i:i + BATCH])
            keep = [j for j, t in enumerate(chunk) if t.strip()]
            res: List[Optional[Score]] = [None] * len(chunk)
            if keep:
                enc = self._t.encode_batch([chunk[j] for j in keep])
                ids = np.array([e.ids for e in enc], dtype=np.int64)
                mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
                logits = self._s.run(["logits"], {"input_ids": ids, "attention_mask": mask})[0]
                ex = np.exp(logits - logits.max(axis=1, keepdims=True))
                p = ex / ex.sum(axis=1, keepdims=True)
                ip, iu, ineg = self._i
                for k, j in enumerate(keep):
                    pos, neu, neg = float(p[k, ip]), float(p[k, iu]), float(p[k, ineg])
                    res[j] = Score(round(pos - neg, 4), round(pos, 4), round(neu, 4), round(neg, 4))
            out.extend(res)
        return out


@lru_cache(maxsize=1)
def model() -> Optional[Model]:
    """The loaded model, or None when its files are not in the image (then nothing is scored and nothing breaks)."""
    if not (MODEL_DIR / "model.onnx").exists():
        return None
    return Model(MODEL_DIR)


# ------------------------------------------------------------------ routine filings (task #365 re-check, 28 Nov 2026)
# Filings that carry no news by nature: the model would only ever read their legal wording, so they are not scored and not averaged; the page shows
# "Routine filing". Kept to a short, explicit list built from the categories and subjects the exchanges really use (seen on the live feed of 15 large
# companies, 28 Nov 2026). Order wins, credit ratings, results, board outcomes, acquisitions, dividends and appointments are NOT routine.
_R = lambda p: re.compile(p, re.I)  # noqa: E731
ROUTINE = (
    ("esop", _R(r"^esop|^esos|^esps|\ballot\w*\b.{0,120}\b(?:esops?|esos|esps|employee stock|employees? stock|stock options?)\b"
                r"|\b(?:esops?|esos|esps)\b.{0,60}\ballot|\bgrant of (?:restricted stock units?|rsus?|(?:employee )?stock options)\b")),
    ("trading window", _R(r"trading window")),
    ("meet schedule", _R(r"\bschedule of (?:the )?(?:analysts?|investors?|institutional|con\.? ?call|\W)*meet|\bintimation of (?:analysts?|investors?|institutional)[\w /]*meet"
                         r"|\b(?:interaction|meetings?|meet)s? with (?:the )?(?:institutional |prospective )?(?:investors|analysts)\b.{0,60}\b(?:arranged|organi[sz]ed|hosted|scheduled)\b")),
    ("reg 74(5) certificate", _R(r"regulation\s*74\s*\(\s*5\s*\)|\breg\.?\s*74\s*\(\s*5\s*\)|certificate under sebi \(depositories and participants\)")),
    ("loss of share certificate", _R(r"loss of (?:share )?certificates?|duplicate share certificates?|issue of duplicate (?:share )?certificates?")),
    ("newspaper copy", _R(r"newspaper (?:publication|advertisement|ad)s?|copy of newspaper|publication of newspaper|newspaper cuttings?")),
    ("compliance certificate", _R(r"compliance certificate|certificate under reg(?:ulation)?\.?\s*(?:7\s*\(\s*3\s*\)|40\s*\(\s*9\s*\))")),
)
# Words that keep a filing out of the "meet schedule" kind whatever else it says (an outcome of a meet, a transcript or a recording is not its schedule).
_NOT_SCHEDULE = _R(r"\boutcome\b|\btranscript|\brecording\b|\bpresentation\b")


# Task #469 (v1.1 Section 4A): the list is a configuration table (sentiment_routine, migration 153) owned by the team and reviewed monthly. Each job run
# reads it (load_routine); ROUTINE above is only the fallback while the table has not been read or cannot be read, so a database fault never stops a job.
_RULES: Optional[List[tuple]] = None          # (name, pattern, unless) from the table, or None: the built-in list
ROUTINE_REVIEW_DAYS = 31                     # the team reviews the list monthly; older than this, the job's status says the review is due


async def load_routine(store) -> Dict[str, Any]:
    """Reads the active routine categories from sentiment_routine into the module (used by routine_reason). Never raises: on a fault, or an empty
    table, the built-in list stays in use and the result says so."""
    global _RULES
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT name, pattern, unless, reviewed_on FROM sentiment_routine WHERE active ORDER BY name")
        rules = [(r["name"], _R(r["pattern"]), _R(r["unless"]) if r["unless"] else None) for r in rows]
    except Exception as e:                       # a missing table or a bad pattern: the built-in list, reported
        _RULES = None
        return {"source": "built-in", "why": type(e).__name__}
    if not rules:
        _RULES = None
        return {"source": "built-in", "why": "the table has no active category"}
    _RULES = rules
    from datetime import date
    oldest = min(r["reviewed_on"] for r in rows)
    due = (date.today() - oldest).days > ROUTINE_REVIEW_DAYS
    return {"source": "table", "categories": len(rules), "reviewedOn": oldest.isoformat(), **({"reviewDue": True} if due else {})}


def _rules() -> List[tuple]:
    if _RULES is not None:
        return _RULES
    return [(name, rx, _NOT_SCHEDULE if name == "meet schedule" else None) for name, rx in ROUTINE]


def routine_reason(kind: Optional[str], category: Optional[str], title: Optional[str]) -> Optional[str]:
    """Which routine kind a filing is (the sentiment_routine table, else ROUTINE), or None when it may carry news. Read from its exchange category and
    its subject only."""
    cat = _SPACE.sub(" ", category or "").strip().lower()
    t = _FRAME.sub("", _SPACE.sub(" ", title or "").strip()).lower()
    for name, rx, unless in _rules():
        if rx.search(cat) or rx.search(t):
            if unless is not None and unless.search(t):
                continue
            return name
    return None


def is_routine(kind: Optional[str], category: Optional[str], title: Optional[str]) -> bool:
    return routine_reason(kind, category, title) is not None


def scoring_text(title: Optional[str], summary: Optional[str] = None, lead: Optional[str] = None, filing: bool = False) -> str:
    """What the model reads: the headline and the start of the item's own text: the administrator's summary, else the filing's lead (its words, from the
    exchange's description or its PDF: finlit/filing_text.py). When the lead is the full text the cut title was taken from, the lead alone. For a filing
    with neither, nothing (text_of's v1.1 refusal)."""
    s, ld = (summary or "").strip(), (lead or "").strip()
    if not s and ld:
        head = _SPACE.sub(" ", title or "").strip()
        head = re.sub(r"^[^:]{1,80}:\s+", "", head)
        if head and _SPACE.sub(" ", ld).lower().startswith(head.lower()[:120]):
            return text_of(ld)
    return text_of(title, s or ld, filing=filing)


# ------------------------------------------------------------------ v1.1 L0b: the content gate (task #469, 28 Nov 2026)
# An exchange filing is scored only when we hold its content: the exchange's own description, or text from the first pages of its PDF. A subject line or
# category label alone ("... has informed the Exchange about Credit Rating") is never content, and content shorter than MIN_CONTENT_CHARS is not
# enough to call a direction: both are Not scored (state 'empty'), with no score and no chip, and are read again only when new content arrives.
MIN_CONTENT_CHARS = 80        # decision 9 (docs/SENTIMENT-MODEL.md): about one full sentence; the longest bare subjects seen live are about 60
PARSER_VERSION = "intake-1"   # the content intake and gate (this section and finlit/filing_text.lead_of): stored beside the model version
_QUOTES = re.compile(r"^[\s'\"‘’“”.:;-]+|[\s'\"‘’“”.:;-]+$")


def _norm_label(s: Optional[str]) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def subject_text(title: Optional[str], category: Optional[str] = None) -> str:
    """The stored title without the exchange's frame and without a leading "Category: " (the cut-title form), as the words it really carries."""
    t = _FRAME.sub("", _SPACE.sub(" ", title or "").strip())
    cat = _SPACE.sub(" ", category or "").strip()
    if cat and t.lower().startswith(cat.lower() + ":"):
        t = t[len(cat) + 1:]
    return _QUOTES.sub("", t)


def label_only(text: Optional[str], category: Optional[str] = None, min_chars: int = MIN_CONTENT_CHARS) -> bool:
    """True when the words are only a subject line or a category label: shorter than the minimum, or the category itself. `min_chars` (task #899):
    the minimum to show a filing's words (finlit/filing_words.py) is lower than the minimum to score their tone; the gate keeps MIN_CONTENT_CHARS."""
    t = _QUOTES.sub("", _SPACE.sub(" ", text or "").strip())
    if len(t) < min_chars:
        return True
    n, c = _norm_label(t), _norm_label(category)
    return bool(c) and (n == c or n in c)


def content_of(auto: bool, category: Optional[str], title: Optional[str], summary: Optional[str], lead: Optional[str],
               lead_src: Optional[str]) -> tuple:
    """(content_source, content) by v1.1 Section 4A's order: an administrator's own item reads its headline and summary ('text'); a filing reads the
    exchange's description (a long one kept as the lead, else the stored title when it is the description itself and not a label), then its PDF
    lead; with neither, ('none', '')."""
    s = _SPACE.sub(" ", summary or "").strip()
    if not auto:
        return "text", s or _SPACE.sub(" ", title or "").strip()
    if s:
        return "description", s
    ld = _SPACE.sub(" ", lead or "").strip()
    if ld:
        return ("pdf" if lead_src == "pdf" else "description"), ld
    d = subject_text(title, category)
    if not label_only(d, category):
        return "description", d
    return "none", ""


def gate(auto: bool, category: Optional[str], title: Optional[str], summary: Optional[str], lead: Optional[str], lead_src: Optional[str]) -> Dict[str, Any]:
    """L0b for one item that is not routine: {"source", "chars", "text"}; "text" is "" when the item is Not scored (the model never sees it)."""
    src, content = content_of(auto, category, title, summary, lead, lead_src)
    chars = len(content)
    if auto and (src == "none" or label_only(content, category)):
        return {"source": src, "chars": chars, "text": ""}
    if not auto:
        text = text_of(title, summary)
    elif (lead or "").strip() or (summary or "").strip():
        text = scoring_text(title, summary, lead, filing=True)
    else:
        text = text_of(title, content, filing=True)      # the stored title is the description: the subject is its header, never its only words
    return {"source": src, "chars": chars, "text": text}


# ------------------------------------------------------------------ v1.1 L1: the event facts a subject line hides (task #469)
_NUM = r"(\d[\d,]*(?:\.\d+)?)"
_MONEY = re.compile(r"(?:rs\.?|inr|₹|usd|us\$|\$)\s*" + _NUM + r"\s*(crores?|cr\.?|lakhs?|lacs?|millions?|mn|billions?|bn)\b", re.I)
_TO_CRORE = {"cr": 1.0, "crore": 1.0, "lakh": 0.01, "lac": 0.01, "million": 0.1, "mn": 0.1, "billion": 100.0, "bn": 100.0}
_ORDER_CLASS = re.compile(r"\(\s*(significant|large|major|mega|ultra[- ]mega)\s*\*?\s*\)", re.I)
_CLIENT = re.compile(r"\b(?:orders?|contracts?|loa|letter of (?:award|intent))\s+(?:worth [^.]{0,40}?\s+)?(?:from|by|with)\s+(?:the\s+)?"
                     r"([A-Z][\w&.'()-]*(?:\s+(?:of\s+|and\s+|&\s+)?[A-Z][\w&.'()-]*){0,7})")
_AGENCY = re.compile(r"\b(crisil|icra|care ratings|care edge|careedge|\bcare\b|india ratings|ind-?ra|fitch|moody'?s|s&p|standard & poor'?s|brickwork|"
                     r"acuit[eé]|infomerics)\b", re.I)
_AGENCY_NAME = {"crisil": "CRISIL", "icra": "ICRA", "care": "CARE Ratings", "careratings": "CARE Ratings", "careedge": "CARE Ratings",
                "indiaratings": "India Ratings", "indra": "India Ratings", "fitch": "Fitch", "moodys": "Moody's", "s&p": "S&P",
                "standard&poors": "S&P", "brickwork": "Brickwork", "acuite": "Acuite", "acuit": "Acuite", "infomerics": "Infomerics"}
_RATING_ACTION = (("upgrade", re.compile(r"\bupgrad\w*", re.I)), ("downgrade", re.compile(r"\bdowngrad\w*", re.I)),
                  ("reaffirmation", re.compile(r"\bre-?affirm\w*|\bretain\w*|\bmaintain\w*", re.I)),
                  ("watch", re.compile(r"\b(?:rating )?watch\b", re.I)), ("assigned", re.compile(r"\bassign\w*", re.I)),
                  ("withdrawn", re.compile(r"\bwithdr[ae]w\w*", re.I)))
_OUTLOOK = re.compile(r"\boutlook\b[^.]{0,30}?\b(positive|stable|negative|developing)\b|\b(positive|stable|negative|developing)\s+outlook\b", re.I)
_ALLOT = re.compile(r"\ballot\w*\s+(?:of\s+)?" + _NUM + r"\s*(?:\([^)]{0,80}\)\s*)?(?:fully paid[- ]up\s+)?(equity shares|shares|securities|warrants|"
                    r"non-convertible debentures|debentures|ncds|units)", re.I)
_ALLOT_KIND = (("esop", re.compile(r"\besops?\b|\besos\b|\besps\b|employee stock|stock options?", re.I)),
               ("preferential", re.compile(r"preferential", re.I)), ("qip", re.compile(r"\bqip\b|qualified institution", re.I)),
               ("rights", re.compile(r"rights issue", re.I)), ("bonus", re.compile(r"\bbonus\b", re.I)),
               ("debt", re.compile(r"debentures?|\bncds?\b|commercial paper|bonds?\b", re.I)))
_PRICE = re.compile(r"(?:at|issue price of|price of)\s+(?:rs\.?|inr|₹)\s*" + _NUM + r"\s*(?:per|each|/-)", re.I)
_BOARD = (("results approved", re.compile(r"(?:approved|considered and approved|took on record)[^.]{0,80}\b(?:financial )?results\b", re.I)),
          ("dividend", re.compile(r"\b(?:interim|final|special)?\s*dividend\b", re.I)), ("buyback", re.compile(r"\bbuy-?back\b", re.I)),
          ("fund raising", re.compile(r"\bfund ?rais|\braise (?:of )?(?:funds|capital)\b|\bissue of (?:securities|shares|ncds|debentures)\b", re.I)),
          ("bonus", re.compile(r"\bbonus (?:issue|shares)\b", re.I)), ("split", re.compile(r"\b(?:stock )?split\b|sub-?division", re.I)),
          ("appointment", re.compile(r"\bappoint\w*", re.I)), ("resignation", re.compile(r"\bresign\w*|\bcessation\b", re.I)),
          ("acquisition", re.compile(r"\bacqui(?:re|red|sition)\b|\bmerger\b|\bamalgamation\b", re.I)))
_BOARD_CTX = re.compile(r"\bboard\b|\boutcome of\b", re.I)


def _crore(num: str, unit: str) -> Optional[float]:
    try:
        v = float(num.replace(",", ""))
    except ValueError:
        return None
    u = unit.lower().rstrip(".").rstrip("s")
    return round(v * _TO_CRORE.get(u, _TO_CRORE.get(u[:2], 1.0)), 2)


def event_facts(text: Optional[str], category: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """v1.1 L1: the facts of an order, a rating, an allotment or a board meeting read from the filing's content, as numbers and flags (None when
    there are none). Facts only, never a judgement: they are stored beside the score (feed_sentiment.facts) and survive when the prose is short."""
    t = _SPACE.sub(" ", text or "").strip()
    if not t:
        return None
    low = f"{category or ''} {t}".lower()
    out: Dict[str, Any] = {}
    if re.search(r"\border|\bcontract|\bletter of (?:award|intent)|\bloa\b", low):
        m = _MONEY.search(t)
        if m:
            out["order_value_cr"] = _crore(m.group(1), m.group(2))
        c = _ORDER_CLASS.search(t)
        if c:
            out["order_class"] = c.group(1).lower()
        cl = _CLIENT.search(t)
        if cl:
            out["order_client"] = cl.group(1).strip(" .,")[:80]
    if "rating" in low:
        a = _AGENCY.search(t)
        if a:
            out["rating_agency"] = _AGENCY_NAME.get(re.sub(r"[^a-z&]", "", a.group(1).lower()), a.group(1))
        acts = [name for name, rx in _RATING_ACTION if rx.search(t)]
        if acts:
            out["rating_action"] = acts[0] if len(acts) == 1 else acts
        o = _OUTLOOK.search(t)
        if o:
            out["rating_outlook"] = (o.group(1) or o.group(2)).lower()
    m = _ALLOT.search(t)
    if m:
        try:
            out["allotment_count"] = int(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
        out["allotment_of"] = m.group(2).lower()
        kinds = [name for name, rx in _ALLOT_KIND if rx.search(low)]
        if kinds:
            out["allotment_kind"] = kinds[0]
        p = _PRICE.search(t)
        if p:
            out["allotment_price"] = float(p.group(1).replace(",", ""))
    if _BOARD_CTX.search(low):
        decisions = [name for name, rx in _BOARD if rx.search(t)]
        if decisions:
            out["board_decisions"] = decisions
    return out or None


def document_block(r: Any) -> Dict[str, Any]:
    """v1.1 Section 11: one document's block: status ('scored', 'routine', 'not_scored'), content_source, and label, probs ([negative, neutral,
    positive]) and confidence, which are null unless the status is 'scored'; plus score and band as before (score to two decimals, never -0.00)."""
    keys = set(r.keys()) if hasattr(r, "keys") else set()      # a set: an asyncpg Record's keys() is a one-pass iterator
    g = (lambda k: r[k] if k in keys else None)
    state = g("s_state")
    status = {"read": "scored", "routine": "routine", "empty": "not_scored"}.get(state or ("read" if g("s_score") is not None else "empty"), "not_scored")
    blk: Dict[str, Any] = {"status": status, "content_source": g("s_source"), "score": None, "band": None, "label": None, "probs": None, "confidence": None}
    if status == "routine":
        blk["band"] = "routine"
    if status == "scored" and g("s_score") is not None:
        v = round(float(g("s_score")), 2) + 0.0
        blk.update(score=v, band=band(v))
        probs = [g("s_neg"), g("s_neu"), g("s_pos")]
        if all(p is not None for p in probs):
            probs = [round(float(p), 2) for p in probs]
            i = max(range(3), key=lambda k: probs[k])
            blk.update(label=("negative", "neutral", "positive")[i], probs=probs, confidence=probs[i])
    facts = g("s_facts")
    if facts:
        blk["facts"] = json.loads(facts) if isinstance(facts, str) else facts
    return blk


def aggregate(blocks: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """v1.1 Section 11 aggregation: the mean over Scored documents only, with n_scored and n_total; null when none was scored."""
    xs = [b["score"] for b in blocks if b.get("status") == "scored" and b.get("score") is not None]
    mean = round(sum(xs) / len(xs), 2) + 0.0 if xs else None
    counts: Dict[str, int] = {}
    for b in blocks:
        counts[b.get("status") or "not_scored"] = counts.get(b.get("status") or "not_scored", 0) + 1
    return {"score": mean, "band": band(mean) if mean is not None else None, "n_scored": len(xs), "n_total": len(blocks),
            "n_routine": counts.get("routine", 0), "n_not_scored": counts.get("not_scored", 0)}


TEXT_RULES = "v1.1"    # changes when what is read changes (scoring_text, the gate, the routine list): every item is read again, gradually, by the
                       # nightly job. Task #469: raised from "lead1" for the v1.1 gate, so the job re-scores the last 730 days under v1.1.
# The text an item is scored from, as a hash the database computes, so an item whose text changes (its lead arrives) is scored again.
# $1 the text rules, $2 the model version, $3 the oldest day; the same item list in both queries (written out in full: no SQL is built from parts).
PENDING_SQL = """
SELECT * FROM (
  SELECT f.id, f.kind, f.category, f.title, f.summary, f.lead, f.lead_src, f.auto, f.item_date, s.feed_id AS sid, s.model AS smodel, s.text_hash AS shash,
    md5($1::text || chr(31) || coalesce(f.kind, '') || chr(31) || coalesce(f.category, '') || chr(31) || coalesce(f.title, '') || chr(31)
        || coalesce(f.summary, '') || chr(31) || coalesce(f.lead, '')) AS h
  FROM feed_items f LEFT JOIN feed_sentiment s ON s.feed_id = f.id
  WHERE f.kind IN ('news', 'result', 'document') AND f.item_date >= $3) x
WHERE x.sid IS NULL OR x.smodel <> $2 OR x.shash IS DISTINCT FROM x.h ORDER BY x.item_date DESC, x.id DESC LIMIT $4"""
# Task #899: the same list oldest first, for this job while the offload (GitHub's free machines, newest first) is inside its promise but the
# backlog is larger than one of its runs: the two work from opposite ends, so they rarely read the same item (and the text hash guards it if they do).
PENDING_OLDEST_SQL = """
SELECT * FROM (
  SELECT f.id, f.kind, f.category, f.title, f.summary, f.lead, f.lead_src, f.auto, f.item_date, s.feed_id AS sid, s.model AS smodel, s.text_hash AS shash,
    md5($1::text || chr(31) || coalesce(f.kind, '') || chr(31) || coalesce(f.category, '') || chr(31) || coalesce(f.title, '') || chr(31)
        || coalesce(f.summary, '') || chr(31) || coalesce(f.lead, '')) AS h
  FROM feed_items f LEFT JOIN feed_sentiment s ON s.feed_id = f.id
  WHERE f.kind IN ('news', 'result', 'document') AND f.item_date >= $3) x
WHERE x.sid IS NULL OR x.smodel <> $2 OR x.shash IS DISTINCT FROM x.h ORDER BY x.item_date ASC, x.id ASC LIMIT $4"""
LEFT_SQL = """
SELECT count(*) FROM (
  SELECT s.feed_id AS sid, s.model AS smodel, s.text_hash AS shash,
    md5($1::text || chr(31) || coalesce(f.kind, '') || chr(31) || coalesce(f.category, '') || chr(31) || coalesce(f.title, '') || chr(31)
        || coalesce(f.summary, '') || chr(31) || coalesce(f.lead, '')) AS h
  FROM feed_items f LEFT JOIN feed_sentiment s ON s.feed_id = f.id
  WHERE f.kind IN ('news', 'result', 'document') AND f.item_date >= $3) x
WHERE x.sid IS NULL OR x.smodel <> $2 OR x.shash IS DISTINCT FROM x.h"""
UPSERT_SQL = """
INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, scored_at, state, text_hash, content_source, content_chars, parser_version, facts)
VALUES ($1, $2, $3, $4, $5, $6, now(), $7, $8, $9, $10, $11, $12::jsonb)
ON CONFLICT (feed_id) DO UPDATE SET score = EXCLUDED.score, pos = EXCLUDED.pos, neu = EXCLUDED.neu, neg = EXCLUDED.neg, model = EXCLUDED.model,
  scored_at = EXCLUDED.scored_at, state = EXCLUDED.state, text_hash = EXCLUDED.text_hash, content_source = EXCLUDED.content_source,
  content_chars = EXCLUDED.content_chars, parser_version = EXCLUDED.parser_version, facts = EXCLUDED.facts"""
LOOKBACK_DAYS = 730
NEUTRAL_WARN_SHARE = 0.90   # more of a kind than this reading neutral in one run: the job's status carries a warning (the fault of 28 Nov 2026)
NEUTRAL_WARN_MIN = 50       # only judged on at least this many scored items of the kind
FILINGS_SQL = "SELECT status, count(*) AS n FROM filing_reads GROUP BY status"


def sentiment_json(score: Any, state: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """An item's sentiment as the APIs give it: {"score", "band"}; a routine filing {"score": None, "band": "routine"};
    None while it is not scored, or when it had no words to read (never a made-up 0)."""
    if state == "routine":
        return {"score": None, "band": "routine"}
    if score is None or state == "empty":
        return None
    v = round(float(score), 2) + 0.0          # + 0.0: never "-0.0"
    return {"score": v, "band": band(v)}


# ------------------------------------------------------------------ task #736: why an item has no score (Chinmay Jain, 14 Dec 2026)
# "give reason of not scored something rational and logical that user understands that it is not because of us". The page said only "Not read" or
# "Routine". The database knows the real reason, and the feed now sends it beside `sentiment` (additive: `notScored`, only on an item with no score):
#   routine        a filing that carries no news by nature; `routine` names the kind (the sentiment_routine table's names, e.g. "meet schedule")
#   pending        no reading yet: the item arrived after the last run of news-sentiment, or its words arrived since (`lastRun`: when that run ended)
#   no_text        the exchange's PDF has no text layer (a scan or a cover page): nothing to read
#   pdf_unavailable the exchange's archive did not give the PDF (`retry`: the day it is asked for again, null after the last try)
#   too_large      the PDF is over the 20 MB cap (filing_text.PDF_CAP)
#   long_report    an annual report, prospectus or similar, whose first pages are a cover and contents (filing_text.BIG_REPORT)
#   awaiting_pdf   only a subject line so far; its PDF on the exchange's archive is read in turn by the filing-text job
#   no_document    only a subject line, and no document attached
#   subject_only   only a subject line, and a document FinLit does not fetch (not on an exchange archive)
#   too_short      its own text is shorter than MIN_CONTENT_CHARS (`chars`: how long it is)
#   too_old        older than the job's LOOKBACK_DAYS: never read
EXCHANGE_PDF = re.compile(r"^https://([a-z0-9-]+\.)*(nseindia\.(com|in)|bseindia\.com)/", re.I)    # the hosts filing_text.PENDING_SQL fetches from


def not_scored(state: Optional[str], *, has_row: bool, source: Optional[str] = None, chars: Optional[int] = None, read_status: Optional[str] = None,
               retry_after: Any = None, has_lead: bool = False, link: Optional[str] = None, item_date: Any = None, today: Any = None,
               kind: Optional[str] = None, category: Optional[str] = None, title: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The reason an item has no score, from what the database already holds (feed_sentiment, filing_reads, the item itself), or None when it has a
    score. Facts only: each reason is a property of the filing or the step it waits for, never a guess."""
    if has_row and state == "read":
        return None
    if has_row and state == "routine":
        return {"why": "routine", "routine": routine_reason(kind, category, title)}
    if not has_row:
        if item_date is not None and today is not None and (today - item_date).days > LOOKBACK_DAYS:
            return {"why": "too_old"}
        return {"why": "pending"}
    # state 'empty': the content gate found no words of its own, or too few
    if source and source != "none":
        return {"why": "too_short", "chars": chars}
    if has_lead:                                       # its words arrived after the last run: read at the next one
        return {"why": "pending"}
    if read_status == "no_text":
        return {"why": "no_text"}
    if read_status == "failed":
        return {"why": "pdf_unavailable", "retry": retry_after.date().isoformat() if hasattr(retry_after, "date") else None}
    if read_status == "too_large":
        return {"why": "too_large"}
    if read_status == "skipped":
        return {"why": "long_report"}
    if not (link or "").strip():
        return {"why": "no_document"}
    if EXCHANGE_PDF.match(link or "") and read_status is None:
        return {"why": "awaiting_pdf"}
    return {"why": "subject_only"}


def neutral_warning(by_kind: Dict[str, Dict[str, int]]) -> Optional[str]:
    """The warning for the job's status when more than 90% of a kind read in one run is neutral (at least 50 of that kind), else None."""
    hot = [f"{k} {round(100 * v['neutral'] / v['read'])}% neutral of {v['read']}" for k, v in sorted(by_kind.items())
           if v["read"] >= NEUTRAL_WARN_MIN and v["neutral"] / v["read"] > NEUTRAL_WARN_SHARE]
    if not hot:
        return None
    return ("most items read neutral (" + ", ".join(hot) + "): the model may be reading subject lines without the filing's own words; "
            "check the filing-text job and feed_items.lead")


REMEASURE = ("RELIANCE", "TCS", "HDFCBANK", "INFY", "SBIN", "ITC", "LT", "BHARTIARTL", "AXISBANK", "MARUTI", "SUNPHARMA", "TMPV", "WIPRO",
             "ADANIENT", "NTPC")    # v1.1 Section 9: the 15 companies of the 28 Nov 2026 measure (Tata Motors trades as TMPV since its demerger)
ZERO_WARN_SHARE = 0.90      # v1.1 Section 9: more than this share of a kind's Scored items at exactly 0.00 in one run: the job's status warns
COVERAGE_SQL = """
SELECT s.state, coalesce(s.content_source, 'unknown') AS src, count(*) AS n FROM feed_items f JOIN feed_sentiment s ON s.feed_id = f.id
WHERE f.auto AND f.item_date >= $1 GROUP BY 1, 2"""
GATE_SQL = "SELECT count(*) FROM feed_sentiment WHERE score IS NOT NULL AND (content_source = 'none' OR state <> 'read')"
REMEASURE_SQL = """
SELECT count(*) AS total, count(*) FILTER (WHERE s.state = 'read') AS scored,
       count(*) FILTER (WHERE s.score IS NOT NULL AND abs(s.score) < 0.005) AS zero
FROM feed_items f JOIN feed_sentiment s ON s.feed_id = f.id WHERE f.auto AND f.symbol = ANY($1::text[]) AND f.item_date >= $2"""


def zero_warning(by_kind: Dict[str, Dict[str, int]]) -> Optional[str]:
    """v1.1 Section 9 "Neutral share by kind": the warning when more than 90% of a kind's Scored items in one run sit at exactly 0.00 (at least 50)."""
    hot = [f"{k} {round(100 * v['zero'] / v['read'])}% at exactly 0.00 of {v['read']}" for k, v in sorted(by_kind.items())
           if v["read"] >= NEUTRAL_WARN_MIN and v.get("zero", 0) / v["read"] > ZERO_WARN_SHARE]
    return ("most scored items sit at exactly 0.00 (" + ", ".join(hot) + "): check the content gate and the filing-text job") if hot else None


async def measures(store, since) -> Dict[str, Any]:
    """v1.1 Section 9, reported every run: coverage of filings (Scored, Routine, Not scored, by content source), gate integrity (scored rows with no
    content: must be zero) and the 15-company re-measure (share of their filings at exactly 0.00). Never raises: a fault is reported, not fatal."""
    out: Dict[str, Any] = {}
    try:
        async with store.pool.acquire() as conn:
            cov: Dict[str, Dict[str, int]] = {}
            for r in await conn.fetch(COVERAGE_SQL, since):
                st = {"read": "scored", "routine": "routine", "empty": "not_scored"}.get(r["state"], r["state"])
                cov.setdefault(st, {})[r["src"]] = int(r["n"])
            out["coverage"] = {k: {"n": sum(v.values()), "bySource": dict(sorted(v.items()))} for k, v in sorted(cov.items())}
            out["gateIntegrity"] = int(await conn.fetchval(GATE_SQL) or 0)
            rm = await conn.fetchrow(REMEASURE_SQL, list(REMEASURE), since)
        total = int(rm["total"] or 0)
        out["remeasure15"] = {"filings": total, "scored": int(rm["scored"] or 0), "atZero": int(rm["zero"] or 0),
                              "atZeroShare": round(int(rm["zero"] or 0) / total, 3) if total else None, "before": "497 of 514 (97%) on 28 Nov 2026"}
    except Exception as e:
        out["measuresError"] = type(e).__name__
    return out


async def score_pending(store, limit: int = 40000, max_minutes: float = 30.0, oldest_first: bool = False) -> dict:
    """The nightly job: scores the items not scored yet, scored by an older model, or whose text changed since (a lead arrived), newest first, in rounds
    of 512, until none is left, `limit` is reached or `max_minutes` have passed; the next run continues. Database only, no download.
    v1.1 (task #469): every item gets a status first. Routine filings (the sentiment_routine table) are stored as 'routine' with no score; a filing with
    no content of its own, or content shorter than MIN_CONTENT_CHARS, is Not scored ('empty', no score: the model never reads a bare subject line) and is
    read again only when new content arrives (its text hash changes). Each row keeps its content source, its length, the parser version and the event
    facts. The result reports, by kind, how many were read, how many read neutral and how many sit at exactly 0.00, with a warning (status 'partial',
    never a failure) above 90%, plus coverage, gate integrity and the 15-company re-measure."""
    import time
    from datetime import date, timedelta

    m = model()
    if m is None:
        return {"ok": True, "skipped": "no model in this image", "scored": 0}
    version = f"{m.version}+{TEXT_RULES}"
    start, done = time.monotonic(), 0
    since = date.today() - timedelta(days=LOOKBACK_DAYS)
    routine_list = await load_routine(store)
    by_kind: Dict[str, Dict[str, int]] = {}
    routine = empty = with_text = 0
    gated: Dict[str, int] = {}
    while done < limit and time.monotonic() - start < max_minutes * 60:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(PENDING_OLDEST_SQL if oldest_first else PENDING_SQL, TEXT_RULES, version, since, min(512, limit - done))
        if not rows:
            break
        vals: List[tuple] = []
        todo = []
        for r in rows:
            auto = bool(r["auto"])
            g = gate(auto, r["category"], r["title"], r["summary"], r["lead"], r["lead_src"])
            facts = event_facts(f"{subject_text(r['title'], r['category'])}. {g['text'] or ''}", r["category"]) if g["source"] != "none" else None
            fj = json.dumps(facts) if facts else None
            if is_routine(r["kind"], r["category"], r["title"]):
                vals.append((r["id"], None, None, None, None, version, "routine", r["h"], g["source"], g["chars"], PARSER_VERSION, fj))
                routine += 1
            elif not g["text"]:                              # v1.1 gate: no content, or too little: Not scored, never shown or averaged as neutral
                vals.append((r["id"], None, None, None, None, version, "empty", r["h"], g["source"], g["chars"], PARSER_VERSION, fj))
                empty += 1
                why = "no content" if g["source"] == "none" else "too short"
                gated[why] = gated.get(why, 0) + 1
            else:
                todo.append((r, g, fj))
        scores = m.score([g["text"] for _, g, _ in todo]) if todo else []
        for (r, g, fj), s in zip(todo, scores):
            if s is None:                                   # no words to read: stored as empty, no score, read again only when its text changes
                vals.append((r["id"], None, None, None, None, version, "empty", r["h"], g["source"], g["chars"], PARSER_VERSION, fj))
                empty += 1
                continue
            vals.append((r["id"], s.score, s.pos, s.neu, s.neg, version, "read", r["h"], g["source"], g["chars"], PARSER_VERSION, fj))
            k = by_kind.setdefault(r["kind"], {"read": 0, "neutral": 0, "zero": 0})
            k["read"] += 1
            k["neutral"] += int(band(s.score) == "neutral")
            k["zero"] += int(abs(s.score) < 0.005)
            with_text += int(bool((r["lead"] or "").strip() or (r["summary"] or "").strip()))
        async with store.pool.acquire() as conn:
            await conn.executemany(UPSERT_SQL, vals)
        done += len(rows)
    async with store.pool.acquire() as conn:
        left = await conn.fetchval(LEFT_SQL, TEXT_RULES, version, since)
        filings = {r["status"]: int(r["n"]) for r in await conn.fetch(FILINGS_SQL)}
    res: Dict[str, Any] = {
        "ok": True, "status": "ok", "model": version, **({"order": "oldest first"} if oldest_first else {}), "parser": PARSER_VERSION, "scored": done, "left": int(left or 0),
        "minutes": round((time.monotonic() - start) / 60, 1), "routine": routine, "empty": empty, "notScored": gated, "withText": with_text,
        "byKind": {k: {**v, "neutralShare": round(v["neutral"] / v["read"], 3) if v["read"] else None,
                       "zeroShare": round(v["zero"] / v["read"], 3) if v["read"] else None} for k, v in sorted(by_kind.items())},
        "filings": {"pdfRead": filings.get("ok", 0), "pdfFailed": filings.get("failed", 0), "noText": filings.get("no_text", 0), "tooLarge": filings.get("too_large", 0)},
        "routineList": routine_list,
        **(await measures(store, since)),
    }
    warns = [w for w in (neutral_warning(by_kind), zero_warning(by_kind)) if w]
    if res.get("gateIntegrity"):
        warns.append(f"{res['gateIntegrity']} scored rows have no content of their own (gate integrity must be zero)")
    if routine_list.get("reviewDue"):
        warns.append(f"the routine category list was last reviewed on {routine_list['reviewedOn']}: the monthly review is due")
    if warns:
        res.update(status="partial", why="; ".join(warns), warnings=warns)
    return res
