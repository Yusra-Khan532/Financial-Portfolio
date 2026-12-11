"""The market gate's learned second stage (task #646 stage 2, docs/WORLD.md D138-D141): a small linear check, read after the rule gate
(world/market_gate.py), that leaves out a kept story whose lead headline reads like the headlines judged not market-moving.

Why: the rule gate keeps a story when its words name a market driver, event or listed company. Commentary, forecasts and remarks that name a
driver ("X says the Fed's hike could ..."), quote and option pages, household angles ("Will your FD ..."), conferences and plans-stage items name
the same words, and each round of phrase rules fixed its own errors without moving the next unseen round. A linear model over the headline's
meaning reads the whole headline instead of a phrase.

The model (gate_model.json beside this file, versioned; trained by backend/scripts/train_gate_model.py on the hand-judged headlines of
docs/tasks/646-sample.md): logistic regression, read with plain Python, from

  - the lead headline's bge-small vector (world/embed.py; the world-cluster job stores it in news_item_vectors, so nothing is embedded here)
  - its words and word pairs, and the outlet (a Google News item's outlet, else the register source)
  - a few structural cues (SHAPES): a question mark, a modal question, an "X says" remark, forecast or outlook words, a quote or price page,
    a household angle, a conference or event, a plan-stage word, a figure, a move word, a "Name:" lead, the length

It gives p, the chance the headline is market-moving. A kept story with p below the file's threshold is left out with the reason
"reads as ..." (the strongest cue it shows, else "reads like headlines judged not market-moving"). It never keeps a story the rules left out:
on the cross-validation a rescue did not hold on unseen rounds, and a story the rules left out reaches no sector to show (D139).

Never left out by it (D140): a story an official release anchors, a story with a report from a central bank's, regulator's or government's own wire (NEVER_SOURCES), and the gold
set's driver stories (Part 12; they are in its training rows and tests/test_world_gate_model.py holds their recall at 1.0), and a story whose lead has no vector
or a vector of another embedding version. When the model file or the embedding model is missing the stage does nothing and the rule gate
alone decides; the world-cluster job's result says so (`learnedGate`). Describes; never advises.
"""
from __future__ import annotations

import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set

MODEL_PATH = Path(os.environ.get("GATE_MODEL_PATH", str(Path(__file__).with_name("gate_model.json"))))
GOOGLE = "google-news-rss"

_TOK = re.compile(r"[a-z]+|\d+|[?%$₹]")
_OUTLET = re.compile(r"[^a-z0-9]+")

# The structural cues, in the model's order (gate_model.json names them; the training script reads this list).
_Q = re.compile(r"\?")
_MODAL_Q = re.compile(r"\b(could|may|might|would|should|can|will|is|are|does|do|did)\b[^?]*\?", re.I)
_MODAL = re.compile(r"\b(could|may|might|would|should|can|will)\b", re.I)
_SAYS = re.compile(r"\b(says|said|say|sees|see|expects|expect|warns|warned|predicts|believes|thinks|told|tells|claims|urges|calls for|"
                   r"according to)\b", re.I)
_FORECAST = re.compile(r"\b(forecasts?|outlook|predictions?|projections?|projects|expected|expects|estimates?|preview|what to expect|to watch|"
                       r"things to know|scenario|could|likely|targets?|view|views|strategy|strategist|analysts?|analysis|opinion|explained|"
                       r"explainer|why|how|what)\b", re.I)
_QUOTE = re.compile(r"(share price|stock price|price today|options? chart|quotes?\b|futures? price|\bchart\b|live updates?|live:|\blive\b|"
                    r"price target|share price today|stock quote|historical prices|\bNSE:|\bBSE:)", re.I)
_HOUSE = re.compile(r"\b(your|you|you're|yours|household|borrowers|savers|homebuyers|consumers|families|EMI|FD|FDs|loan|pension)\b", re.I)
_EVENT = re.compile(r"\b(conference|summit|webinar|expo|forum|seminar|award|awards|event|meet|exhibition|workshop|congress|symposium|festival)\b",
                    re.I)
_PLANS = re.compile(r"\b(eyes|eyeing|plans?|planning|mulls?|mulling|considers?|considering|weighs?|weighing|explores?|exploring|in talks|talks|"
                    r"aims?|seeks?|seeking|proposes?|proposed|could|set to|to launch|to raise|may)\b", re.I)
_FIG = re.compile(r"\d[\d,.]*\s?(?:%|per\s?cent|pts|points|bps|basis points|paise)|(?:₹|\$|€|£|rs\.?\s?)\s?\d|"
                  r"\d\s?(?:crore|lakh|billion|million|bn|mn|trillion)", re.I)
_MOVE = re.compile(r"\b(rises?|rose|falls?|fell|jumps?|jumped|surges?|surged|slumps?|slumped|plunges?|plunged|drops?|dropped|gains?|gained|"
                   r"slides?|slid|tumbles?|tumbled|soars?|soared|climbs?|climbed|declines?|declined|rallies|rallied|rally|sinks?|sank|hikes?|"
                   r"hiked|cuts?|raises?|raised|lowers?|lowered|crash|crashes|crashed|extends?|snaps?|hits?|record|high|low)\b", re.I)
_COLON = re.compile(r"^[^:]{2,40}:")
# an explainer or a feature on a real topic (round 2, D142; a reason only: as a model input it did not help the grouped cross-validation): "Explained", "What it means", "Key takeaways", "How India's trade has changed",
# "Why India fits ...", a carry-trade or yield-edge feature
_FEATURE = re.compile(r"(\b(explained|explainer|explains|decoded|what it means|what we know|what's next|what happens next|key takeaways|takeaways|"
                      r"things to know|here's (why|how|what)|deep dive|in charts|the story of|a new chapter|path forward|lessons?|carry[- ]trade|"
                      r"yield edge)\b|^(how|why|what|inside|explained)\b|\b(how|why) .{3,60}\b(changed|fits|matters|works|became|is building)\b)",
                      re.I)

SHAPES = ("question", "modal-question", "modal", "says", "forecast", "quote-page", "household", "event", "plans", "figure", "move", "name-colon",
          "length")

# The reason a left-out story carries: the first cue of these the headline shows (each read alone, in this order), else the general one.
READS_AS = (
    ("quote-page", _QUOTE, "reads as a price, quote or chart page"),
    ("household", _HOUSE, "reads as a household or personal-finance angle"),
    ("event", _EVENT, "reads as a conference, an award or an event"),
    ("question", _Q, "reads as a question or a what-if"),
    ("feature", _FEATURE, "reads as an explainer or a feature"),
    ("says", _SAYS, "reads as commentary, a forecast or a remark"),
    ("forecast", _FORECAST, "reads as commentary, a forecast or an explainer"),
    ("plans", _PLANS, "reads as a plan or talks, not a step taken"),
)
READS_LIKE = "reads like headlines judged not market-moving"
LABEL = "the learned check: reads as not market-moving"

# Never left out by the learned stage (D140): an official release of a central bank or a regulator anchors the story.
NEVER_SOURCES = frozenset(("fed-press", "rbi-press", "ecb-press", "boe-news", "boj-whatsnew", "sebi-rss", "pib-rss", "nse-announcements",
                           "bse-notices", "nse-circulars", "ustr-press", "ofac-recent", "eu-presscorner", "govuk-news", "fedreg-documents",
                           "fedreg-public-inspection", "wto-news", "eia-today-in-energy"))


def tokens(title: str) -> Set[str]:
    """The headline's words and adjacent word pairs, lower case ("fed", "rate", "fed_rate")."""
    w = _TOK.findall((title or "").lower())
    return set(w) | {a + "_" + b for a, b in zip(w, w[1:])}


def outlet_token(source: str, outlet: str = "") -> str:
    """The outlet as one token: a Google News item's outlet name, else the register source id ("@reuters", "@et-markets" as "@etmarkets");
    "" when neither is known."""
    o = _OUTLET.sub("", ((outlet or "").strip() if source == GOOGLE else (source or "")).lower())
    return "@" + o if o else ""


def shapes(title: str) -> List[float]:
    """The structural cues of one headline, in SHAPES order."""
    t = title or ""
    rx = (_Q, _MODAL_Q, _MODAL, _SAYS, _FORECAST, _QUOTE, _HOUSE, _EVENT, _PLANS, _FIG, _MOVE, _COLON)
    return [1.0 if r.search(t) else 0.0 for r in rx] + [min(len(t.split()), 30) / 30.0]


def reads_as(title: str) -> str:
    for _code, rx, text in READS_AS:
        if rx.search(title or ""):
            return text
    return READS_LIKE


class GateModel:
    """The weights of gate_model.json: bias, one weight per vector dimension, per token and per structural cue, and the threshold."""

    def __init__(self, data: Mapping[str, Any]):
        self.version: str = str(data["version"])
        self.embedding: str = str(data["embedding"])
        self.threshold: float = float(data["threshold"])
        self.bias: float = float(data["bias"])
        self.w_vec: List[float] = [float(x) for x in data["vector"]]
        self.w_tok: Dict[str, float] = {str(k): float(v) for k, v in data["tokens"].items()}
        names = list(data["shapes"].keys())
        if tuple(names) != SHAPES:
            raise ValueError("gate_model.json names other structural cues than this code reads")
        self.w_shape: List[float] = [float(data["shapes"][k]) for k in SHAPES]

    def score(self, title: str, vec: Sequence[float], source: str = "", outlet: str = "") -> Optional[float]:
        """p (0 to 1) that the headline is market-moving; None without a vector of the model's length."""
        if not vec or len(vec) != len(self.w_vec):
            return None
        z = self.bias + sum(w * float(x) for w, x in zip(self.w_vec, vec))
        toks = tokens(title)
        ot = outlet_token(source, outlet)
        if ot:
            toks.add(ot)
        z += sum(self.w_tok.get(t, 0.0) for t in toks)
        z += sum(w * x for w, x in zip(self.w_shape, shapes(title)))
        z = max(-30.0, min(30.0, z))
        return 1.0 / (1.0 + math.exp(-z))


def load(path: Path = MODEL_PATH) -> Optional[GateModel]:
    try:
        return GateModel(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


@lru_cache(maxsize=1)
def model() -> Optional[GateModel]:
    """The learned check, or None when its file is missing or damaged (then the rule gate alone decides)."""
    return load()


def status(embedding_version: Optional[str]) -> str:
    """One line for the world-cluster job's result: whether the learned check reads the vectors this image makes."""
    m = model()
    if m is None:
        return "off: gate_model.json is not in this image, so the rule gate alone decides"
    if not embedding_version or embedding_version in ("none", "not in this image") or embedding_version.startswith("failed"):
        return "off: no headline vectors in this image, so the rule gate alone decides"
    if embedding_version != m.embedding:
        return f"off: the vectors are {embedding_version}, the check reads {m.embedding}, so the rule gate alone decides"
    return f"on: {m.version}, leaves out a kept story below p {m.threshold:.2f}"


def review(d: Dict[str, Any], title: str, vec: Optional[Sequence[float]], *, vec_model: Optional[str] = None, sources: Iterable[str] = (),
           official: bool = False, outlet: str = "", gm: Any = "default") -> Dict[str, Any]:
    """The rule gate's decision d after the learned check, on the story's lead headline (title) and its vector (vec, of embedding version
    vec_model). Adds `learned` ({p, version, threshold, left: bool}) when the check read the story; a kept story it leaves out becomes
    {kept: False, code: "notice", notice: "learned", reason: "dropped: reads as ..."} with the rule gate's own reason kept as `ruleReason`."""
    m = model() if gm == "default" else gm
    if m is None or not d.get("kept") or not vec:
        return d
    if vec_model and vec_model != m.embedding:
        return d
    srcs = [s for s in sources if s]
    if official or set(srcs) & NEVER_SOURCES:   # an official release anchors the story, or a report from an official wire: never left out here
        return d
    lead_source = srcs[0] if srcs else ""
    p = m.score(title, vec, lead_source, outlet)
    if p is None:
        return d
    left = p < m.threshold
    out = {**d, "learned": {"p": round(p, 3), "version": m.version, "threshold": m.threshold, "left": left}}
    if left:
        why = reads_as(title)
        out.update({"kept": False, "code": "notice", "notice": "learned", "reason": f"dropped: {why}", "ruleReason": d.get("reason"),
                    "sectors": [], "shares": [], "event": None, "events": [], "drivers": [], "officialEvent": False, "move": 0.0})
    return out


__all__ = ["review", "model", "load", "status", "tokens", "shapes", "outlet_token", "reads_as", "GateModel", "SHAPES", "LABEL", "NEVER_SOURCES"]
