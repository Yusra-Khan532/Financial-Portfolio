"""Task #646 stage 2 (docs/WORLD.md D138-D141): the market gate's learned check (finlit/world/gate_model.py), with small fixture weights
(4-dimension vectors, a few tokens), so every number here is worked out by hand and never moves. The shipped weights file is checked for its
shape, its embedding version and the gold set's driver stories."""
from __future__ import annotations

import base64
import gzip
import json
import math
from pathlib import Path

import pytest

from finlit.world import wording
from finlit.world import gate_model as GM, market_gate as MG

FIX = Path(__file__).parent / "fixtures" / "world"


def tiny(threshold: float = 0.5, **over) -> GM.GateModel:
    data = {"version": "test-1", "embedding": "fake-v1", "threshold": threshold, "bias": 0.5,
            "vector": [1.0, -1.0, 0.0, 0.0], "tokens": {"says": -2.0, "sensex": 1.0, "@scmp": -0.5},
            "shapes": {k: 0.0 for k in GM.SHAPES}}
    data.update(over)
    return GM.GateModel(data)


def kept_decision() -> dict:
    return {"kept": True, "code": "driver", "reason": "kept: driver US Fed decision → Financial Services", "notice": None, "rules": "x",
            "sectors": [{"code": "FS", "name": "Financial Services"}], "shares": [], "drivers": ["us-fed"], "event": None, "events": []}


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def test_tokens_shapes_and_outlet_token():
    assert GM.tokens("Fed hikes rates") == {"fed", "hikes", "rates", "fed_hikes", "hikes_rates"}
    assert GM.outlet_token("google-news-rss", "The Economic Times") == "@theeconomictimes"
    assert GM.outlet_token("et-markets", "ignored") == "@etmarkets"
    assert GM.outlet_token("", "") == ""
    sh = GM.shapes("Will your FD get auto-renewed?")
    assert len(sh) == len(GM.SHAPES)
    named = dict(zip(GM.SHAPES, sh))
    assert named["question"] == 1.0 and named["modal-question"] == 1.0 and named["household"] == 1.0 and named["quote-page"] == 0.0


def test_score_is_the_logistic_of_the_weights():
    m = tiny()
    # bias 0.5 + vector (0.6 - 0.8) + "says" -2.0 + "@scmp" -0.5, no shapes
    p = m.score("Banker says rates", [0.6, 0.8, 0.0, 0.0], "scmp")
    assert p == pytest.approx(sigmoid(0.5 + 0.6 - 0.8 - 2.0 - 0.5))
    assert m.score("Sensex rises", [0.6, 0.8, 0.0, 0.0], "google-news-rss", "") == pytest.approx(sigmoid(0.5 - 0.2 + 1.0))
    assert m.score("x", [0.1, 0.2], "scmp") is None            # a vector of another length
    assert m.score("x", [], "scmp") is None


def test_a_kept_commentary_story_is_left_out_with_its_reason():
    d = GM.review(kept_decision(), "Banker says the Fed's hike could push the economy over the edge", [0.6, 0.8, 0.0, 0.0], vec_model="fake-v1",
                  sources=["google-news-rss"], outlet="Some Outlet", gm=tiny())
    assert d["kept"] is False and d["code"] == "notice" and d["notice"] == "learned"
    assert d["reason"] == "dropped: reads as commentary, a forecast or a remark"
    assert d["ruleReason"] == "kept: driver US Fed decision → Financial Services"
    assert d["sectors"] == [] and d["drivers"] == []
    assert d["learned"]["left"] is True and d["learned"]["version"] == "test-1" and d["learned"]["p"] < 0.5
    slim = MG.slim(d)
    assert slim["learned"]["left"] is True and slim["reasonLabel"] == MG.REASON_LABEL["learned"]


def test_a_kept_news_story_stays_and_carries_its_score():
    d = GM.review(kept_decision(), "Sensex falls 600 points", [0.9, 0.1, 0.0, 0.0], vec_model="fake-v1", sources=["et-markets"], gm=tiny())
    assert d["kept"] is True and d["reason"].startswith("kept:")
    assert d["learned"] == {"p": round(sigmoid(0.5 + 0.8 + 1.0), 3), "version": "test-1", "threshold": 0.5, "left": False}


@pytest.mark.parametrize("title,why", [
    ("Groww Share Price - Live NSE chart", "reads as a price, quote or chart page"),
    ("RBI raises repo rate: what it means for your EMI", "reads as a household or personal-finance angle"),
    ("10th Annual Conference on IT & OT in Oil & Gas", "reads as a conference, an award or an event"),
    ("Can a weaker dollar lift gold?", "reads as a question or a what-if"),
    ("ING forecasts Brent decline to $77", "reads as commentary, a forecast or an explainer"),
    ("Ride-hailing company eyes IPO in early 2027", "reads as a plan or talks, not a step taken"),
    ("How India's trade has changed since the US tariffs", "reads as an explainer or a feature"),
    ("Trade pact with Canada: an explainer", "reads as an explainer or a feature"),
    ("The mighty dollar is back", "reads like headlines judged not market-moving"),
])
def test_the_reason_names_the_strongest_cue(title, why):
    assert GM.reads_as(title) == why
    assert wording.problems(why) == [] and wording.check(why, "desk") == []


def test_never_left_out_official_wires_dropped_items_and_missing_vectors():
    low = [0.0, 1.0, 0.0, 0.0]            # p = sigmoid(0.5 - 1 - 2) < 0.5 with "says"
    t = "Governor says inflation is easing"
    for src in ("rbi-press", "fed-press", "sebi-rss", "ecb-press"):
        assert GM.review(kept_decision(), t, low, vec_model="fake-v1", sources=["google-news-rss", src], gm=tiny())["kept"] is True
    assert GM.review(kept_decision(), t, low, vec_model="fake-v1", sources=["sec-8k"], official=True, gm=tiny())["kept"] is True  # an official anchor
    assert GM.review(kept_decision(), t, low, vec_model="fake-v1", sources=["google-news-rss"], gm=tiny())["kept"] is False
    dropped = {"kept": False, "code": "none", "reason": "dropped: no market link"}
    assert GM.review(dropped, t, low, vec_model="fake-v1", sources=["google-news-rss"], gm=tiny()) == dropped     # never rescues
    assert GM.review(kept_decision(), t, None, sources=["google-news-rss"], gm=tiny())["kept"] is True             # no vector
    assert "learned" not in GM.review(kept_decision(), t, low, vec_model="other-v2", sources=["google-news-rss"], gm=tiny())  # another version
    assert GM.review(kept_decision(), t, low, vec_model="fake-v1", sources=["google-news-rss"], gm=None) == kept_decision()  # no model file


def test_load_reads_a_file_and_a_missing_or_damaged_one_is_none(tmp_path):
    good = tmp_path / "m.json"
    good.write_text(json.dumps({"version": "v", "embedding": "e", "threshold": 0.3, "bias": 0, "vector": [0, 0], "tokens": {},
                                "shapes": {k: 0 for k in GM.SHAPES}}))
    assert GM.load(good).threshold == 0.3
    assert GM.load(tmp_path / "missing.json") is None
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"version": "v", "embedding": "e", "threshold": 0.3, "bias": 0, "vector": [], "tokens": {},
                               "shapes": {"question": 0}}))
    assert GM.load(bad) is None           # other structural cues than the code reads
    bad.write_text("{")
    assert GM.load(bad) is None


def test_status_line_for_the_job(monkeypatch):
    monkeypatch.setattr(GM, "model", lambda: tiny(threshold=0.35))
    assert GM.status("fake-v1") == "on: test-1, leaves out a kept story below p 0.35"
    assert GM.status("not in this image").startswith("off: no headline vectors in this image")
    assert GM.status(None).startswith("off: no headline vectors")
    assert GM.status("other-v2").startswith("off: the vectors are other-v2")
    monkeypatch.setattr(GM, "model", lambda: None)
    assert GM.status("fake-v1").startswith("off: gate_model.json is not in this image")
    for line in (GM.status("x"), GM.LABEL):
        assert wording.problems(line) == []


# ------------------------------------------------------------------------------------------------ the shipped weights
def test_the_shipped_weights_load_and_read_the_servers_vectors():
    import re
    export = (Path(__file__).parents[1] / "scripts" / "export_embed_model.py").read_text()
    version = re.search(r'^VERSION = "([^"]+)"', export, re.M).group(1)      # the version the image's export writes
    m = GM.load()
    assert m is not None and m.version.startswith("gate-lr-") and 0.0 < m.threshold < 1.0
    assert m.embedding == version and len(m.w_vec) == 384
    assert GM.MODEL_PATH.stat().st_size < 400_000


def test_gold_driver_stories_are_never_left_out_by_the_shipped_check():
    """Part 12's driver-labelled India stories, with their bge-small vectors as the server makes them (int8 in the fixture), through the rule
    gate and the learned check: every one stays (recall 1.0)."""
    from finlit.world import gold
    fx = json.loads(gzip.decompress((FIX / "gold_driver_vectors.json.gz").read_bytes()))
    m = GM.load()
    assert fx["embedding"] == m.embedding
    raw = base64.b64decode(fx["q"])
    dims = fx["dims"]
    vecs = {sid: [((raw[i * dims + j] + 128) % 256 - 128) / fx["scale"] for j in range(dims)] for i, sid in enumerate(fx["ids"])}
    must = [s for s in gold.load() if s.drivers and s.india]
    assert {s.id for s in must} == set(vecs)
    left = []
    for s in must:
        d = GM.review(kept_decision(), s.title, vecs[s.id], vec_model=m.embedding, sources=[s.source_id or "google-news-rss"], gm=m)
        if not d["kept"]:
            left.append((s.id, s.title, d["learned"]["p"]))
    assert left == []
