# Global Desk Part 16 (task #645, docs/WORLD.md D105): one wording checker for the whole desk (finlit/world/wording.py).
#   * every Global Desk string FinLit writes passes it: every string of finlit/world/ and of the frontend's world pages, components, libraries
#     and Console panels (tests/world_strings.py walks them), with the "desk" profile: Part 0's advice words, opening calls and directional
#     forecasts, ranking words; and every AI label is written exactly as D5 fixes it;
#   * no rule was loosened when the parts' own lists moved onto it: each part's list, word for word, is still caught;
#   * the frontend's copies (lib/worldWording.ts, lib/pageDisclaimer.ts) are equal to the server's, character for character.
import re

import pytest

import world_strings as WS
from finlit import wording as part0
from finlit.ai import router as ai_router
from finlit.ai import validators
from finlit.world import advice, impact_v2, stories_view
from finlit.world import wording as W

# Strings of finlit/world/ that are not text a reader sees, each with its reason. Nothing else is let through.
EXEMPT_NAMES = {
    ("finlit/world/impact_v2.py", "SYSTEM"): "the instruction to the AI router's model (it names the words the model may not use); never shown",
    ("finlit/world/brief.py", "SYSTEM"): "Part 11's instruction to the AI router's model for the brief (it names what the model may not say); never shown",
    ("finlit/world/offload/deep_writer.py", "SYSTEM"): "task #862: the instruction to FinLit's own writer on the runner (it names the words the "
                                                       "model may not use); never shown",
    ("finlit/world/offload/writer.py", "SYSTEM"): "task #814 (F6): the instruction to FinLit's own writer model on the free runner (it names the words "
                                                  "the model may not use); never shown, and every answer is checked for those words on the runner and the server",
}
EXEMPT_TEXTS = {
    ("finlit/world/tag_data.py", "bond sell off"): "a phrase the tagger looks for in third-party headlines; never shown",
}
# Task #646 (D109): phrases the market gate looks for in third-party headlines so that it can LEAVE those stories off the desk (opinion,
# analyst calls, stock lists, explainers); matched, never shown. The gate's own labels (gate_data NOTICES "label") are checked like any text.
_GATE_LOOKS_FOR = "a phrase the market gate looks for in third-party headlines to leave the story off the desk (task #646, D109); never shown"
EXEMPT_TEXTS.update({("finlit/world/gate_data.py", s): _GATE_LOOKS_FOR for s in (
    "all you need to know", "would not buy", "should you buy", "what you should know", "what investors need to know", "analysts are bullish",
    "analysts are bearish", "stocks to buy", "stocks to watch", "buy sell swap", "set to fall", "set to rise")})


def _exempt(rel, s, name):
    return (rel.split("finlit-platform/")[-1].replace("backend/", ""), name) in EXEMPT_NAMES or \
        (rel.split("finlit-platform/")[-1].replace("backend/", ""), s) in EXEMPT_TEXTS


def test_every_backend_string_of_the_global_desk_passes_the_one_checker():
    seen, bad = 0, []
    for rel, line, s, name in WS.backend_texts():
        if rel.endswith("finlit/world/wording.py"):       # the lists themselves
            continue
        seen += 1
        if _exempt(rel, s, name):
            continue
        hits = W.check(s, "desk") + W.label_problems(s)
        if hits:
            bad.append(f"{rel}:{line}: {hits} in {s[:140]!r}")
    assert seen > 2500, seen          # the walk really reads the desk (3,400 strings on 10 Dec 2026)
    assert bad == [], "\n".join(bad)


def test_every_frontend_string_of_the_global_desk_passes_the_one_checker():
    files = WS.frontend_files()
    names = {p.name for p in files}
    assert {"WorldDesk.tsx", "WorldStory.tsx", "WorldMarkets.tsx", "WorldGauges.tsx", "WorldMethodology.tsx", "ImpactCardV2.tsx", "ReadingPane.tsx",
            "worldDesk.ts", "worldImpact.ts", "WorldHealthAdmin.tsx"} <= names
    assert not [p for p in files if ".test." in p.name]
    seen, bad = 0, []
    for rel, line, s in WS.frontend_texts():
        if rel.endswith("src/lib/worldWording.ts"):          # the frontend copy of the list itself
            continue
        seen += 1
        hits = W.check(s, "desk") + W.label_problems(s)
        if hits:
            bad.append(f"{rel}:{line}: {hits} in {s[:140]!r}")
    assert seen > 800, seen
    assert bad == [], "\n".join(bad)


def test_the_walkers_find_planted_advice(tmp_path):
    """The walkers read what a reader sees: a planted call in a constant, an f-string, JSX text or a template literal is found; comments,
    regular expressions and docstrings are not text."""
    py = tmp_path / "m.py"
    py.write_text('"""Docs may say buy."""\nimport re\nRX = re.compile(r"\\bbuy\\b")\nLINE = "Investors should buy IT exporters now."\n'
                  'def f(x):\n    return f"Nifty is set to open higher at {x} today."\n', encoding="utf-8")
    got = [s for _, s, _ in WS.py_strings(py) if WS.is_text(s)]
    assert any(W.check(s) for s in got) and len([s for s in got if W.check(s)]) == 2 and not any("Docs may say" in s for s in got)
    tsx = tmp_path / "P.tsx"
    tsx.write_text('// a comment: top picks for you\nconst R = /\\b(buy|sell)\\b/i;\nexport function P() {\n'
                   '  return <p className="wd-x">FinLit\'s winners and losers of the day {n} stocks.</p>;\n}\n'
                   'export const T = `Shares are likely to rally after ${x} results`;\n', encoding="utf-8")
    texts = [s for _, s in WS.ts_strings(tsx) if WS.is_text(s)]
    flagged = [s for s in texts if W.check(s)]
    assert any("winners" in s for s in flagged) and any("likely to rally" in s for s in flagged)
    assert not any("top picks" in s for s in texts)          # comments are not text


# ------------------------------------------------------------------------------------------------ no rule loosened: each part's list
@pytest.mark.parametrize("text", [
    "Investors should buy IT exporters before the Fed meeting.", "This is a buying opportunity for metal stocks.", "Keep a stop-loss at 21,800.",
    "Our target price for Infosys is higher.", "Shipping stocks are set to crash.", "Five stocks to buy as the rupee weakens.",
    "This could be a multibagger.", "Our top picks for the budget.", "Accumulate HDFC Bank.", "Avoid the stock until results.",
])
def test_part0_advice_words_are_caught_by_every_profile(text):
    for p in W.PROFILES:
        assert W.check(text, p), (p, text)
    assert part0.problems(text) == W.problems(text)       # finlit/wording.py is the same check, re-exported


@pytest.mark.parametrize("text", ["Nifty is set to open higher.", "A gap-up start is seen.", "Markets will rise after the Fed.",
                                  "The index is expected to fall.", "A positive opening is likely.", "Stocks may open in the green."])
def test_part11_opening_calls_are_caught_on_every_surface(text):
    for p in W.PROFILES:
        assert W.check(text, p), (p, text)


def test_part11_forecast_words_and_its_masks_are_kept_exactly_in_the_brief():
    assert W.check("Our forecast for the session.", "brief") and W.check("The outlook for today.", "brief")
    assert W.check("This is not a forecast.", "brief") == [] and W.check("FinLit does not say how the market opens.", "brief") == []
    # on the brief, the wider mask of the other surfaces does not apply: Part 11's rule exactly
    assert W.check("They do not say the event will move any price.", "brief") == ["will move"]
    assert W.check("They do not say the event will move any price.", "desk") == []


PART11_OPENING = (   # Part 11's brief.py as it merged (task #641), word for word: the floor the shared module keeps
    r"\b(?:set|poised|likely|expected|seen|tipped|headed|heading|indicated|indicating|signall?(?:ing|s)|points?|pointing|looks?|looking) "
    r"(?:for|to) (?:an? )?(?:open|start|opening)\w*\b"
    r"|\bopen(?:s|ing|ed)? (?:higher|lower|flat|strong|weak|positive|negative|up|down|in the (?:green|red))\b"
    r"|\bgap[- ]?(?:up|down)\b"
    r"|\b(?:positive|negative|higher|lower|strong|weak|firm|soft|muted|flat|subdued|cautious|bullish|bearish) (?:open|opening|start)\b"
    r"|\b(?:will|would|could|may|might|shall|is going to|are going to|likely to|expected to|set to) "
    r"(?:rise|fall|gain|drop|climb|slide|slip|rally|decline|surge|plunge|jump|tumble|open|rebound|recover|extend|move|trade|stay|remain)\b"
    r"|\b(?:forecasts?|forecasting|predicts?|predicted|predictions?|projections?)\b"
    r"|\boutlook for (?:today|tomorrow|the (?:day|session|week))\b")
PART11_NOT_FORECAST = r"\b(?:not|never|no|nor) (?:a |an )?(?:forecasts?|predictions?)\b|\bdoes not say how\b"
PART17_CAUSAL = ("because", "caused", "causes", "due to", "drives", "driven", "driver of", "impact", "effect", "leads to", "results in", "sensitiv",
                 "responds", "response", "reacts", "explains", "will move", "forecast of", "predict")
PART17_RANKING = ("most impacted", "most affected", "best placed", "best-placed", "worst placed", "winners", "losers", "top sectors", "biggest gain",
                  "expected gain", "expected return", "outperform", "underperform", "rank", "favour", "favor")


def test_part11_and_part17_lists_moved_word_for_word():
    from finlit.world import brief as B
    from finlit.world import sector_heat_api as HA
    assert B.OPENING.pattern == PART11_OPENING and B.NOT_FORECAST.pattern == PART11_NOT_FORECAST
    assert W.OPENING.pattern + "|" + W.FORECAST.pattern == PART11_OPENING and W.NOT_FORECAST.pattern == PART11_NOT_FORECAST
    assert W.STATS_CAUSAL == PART17_CAUSAL and W.SECTOR_RANKING == PART17_RANKING
    for line in ("Nifty set to open higher", "Banks will rise today.", "Our forecast for the session.", "buy banks now"):
        assert B.problems(line) and B.problems(line) == W.check(line, "brief"), line
    assert B.problems("FinLit does not say how the market opens.") == [] and B.problems("Not a forecast of the open.") == []
    assert B.AI_LABEL == W.LABEL_AI_NOT_REVIEWED and B.LABEL == W.LABEL_BRIEF and W.DISCLAIMER in B.DISCLAIMER
    assert HA.wording_check is W.check


def test_part4_desk_tip_list_moved_word_for_word():
    assert advice.DESK is W.DESK_TIP and advice._DESCRIBE is W.DESK_DESCRIBE
    assert advice.check("Broker's call: Milky Mist (Sell)")[1] == "desk-list"
    assert advice.check("'Buy' These Six Cement Stocks For Up To 42% Upside")[1] in ("tip-list", "desk-list")


def test_parts_14a_14b_and_17_causal_words_and_part_17_ranking_words():
    for w in W.STATS_CAUSAL:
        assert W.check(f"The sector figure {w} the rupee here.", "stats"), w
    for w in W.SECTOR_RANKING:
        assert W.check(f"These are the {w} sectors.", "sector_heat"), w
    assert W.stats_causal("A rise due to the Fed") == ["due to"] and W.sector_ranking("winners today") == ["winners"]


def test_part15_model_causal_words_moved_word_for_word():
    assert impact_v2.CAUSAL is W.MODEL_CAUSAL
    for w in ("will", "likely", "led to", "results in", "rally", "upside", "must", "guaranteed", "top pick"):
        assert W.check(f"Banks {w} benefit from this.", "model"), w


def test_ranking_words_on_every_desk_string():
    for t in ("IT is the most impacted sector.", "Exporters are best placed.", "The winners from a weak rupee.", "Top sectors for the week."):
        assert W.check(t, "desk"), t
    assert W.check("Stories are ranked by importance.", "desk") == []        # the desk's story order is not a ranking of who gains


def test_alert_profile_for_part_19():
    assert W.check("Act now: crude spikes.", "alert") and W.check("Don't miss this move.", "alert") and W.check("Nifty forecast for today", "alert")
    assert W.check("Brent rose 3.1% to $78 a barrel on the day.", "alert") == []


def test_central_bank_and_company_language_still_passes():
    for t in ("RBI kept its inflation target of 4%.", "The Fed held rates.", "A global sell-off took the Nikkei down 3.1%.",
              "Infosys announced a share buyback.", "It is not a recommendation. Information only, not investment advice."):
        assert W.check(t, "desk") == [], t


# ------------------------------------------------------------------------------------------------ labels, the disclaimer, the frontend copies
def test_the_fixed_labels_come_from_one_place():
    assert W.LABELS == ("AI-assisted · not reviewed", "AI-assisted · reviewed", "Computed by FinLit", "Automated brief")
    assert ai_router.AI_LABEL == W.LABEL_AI_NOT_REVIEWED == impact_v2.LABEL_NOT_REVIEWED == stories_view.AI_LABEL
    assert impact_v2.LABEL_REVIEWED == W.LABEL_AI_REVIEWED
    assert W.fixed_label("AI-assisted · Not reviewed") == W.LABEL_AI_NOT_REVIEWED and W.fixed_label("AI assisted - reviewed") == W.LABEL_AI_REVIEWED
    assert W.fixed_label("Facts only") == "Facts only" and W.label_problems("AI-assisted · Not reviewed") == ["AI-assisted · Not reviewed"]


def test_the_router_checks_ai_text_with_the_desk_profile():
    s = validators.Spec()
    assert s.wording and s.wording_profile == "desk"
    assert validators.check('{"summary": "Nifty is set to open higher."}', s).problems
    assert validators.check('{"summary": "Brent fell after OPEC met."}', s).problems == []


def _ts_const(path, name):
    src = path.read_text(encoding="utf-8")
    m = re.search(rf"export const {name} = (?:String\.raw`([^`]*)`|\"([^\"]*)\")", src)
    assert m, name
    return m.group(1) if m.group(1) is not None else m.group(2)


def test_the_frontend_copies_equal_the_server_ones():
    lib = WS.FRONTEND / "lib"
    assert _ts_const(lib / "worldWording.ts", "STRICT_SOURCE") == W.STRICT_SOURCE
    for n in ("LABEL_AI_NOT_REVIEWED", "LABEL_AI_REVIEWED", "LABEL_COMPUTED", "LABEL_BRIEF"):
        assert _ts_const(lib / "worldWording.ts", n) == getattr(W, n)
    assert _ts_const(lib / "pageDisclaimer.ts", "FIXED_DISCLAIMER") == W.DISCLAIMER == "Information only, not investment advice."
    # the frontend tests that held their own list now import the shared one
    for t in ("components/world/liveWidget571.test.tsx", "components/world/impactCard643.test.tsx"):
        src = (WS.FRONTEND / t).read_text(encoding="utf-8")
        assert "STRICT_ADVICE" in src and "const ADVICE = /" not in src, t
    for w in ("buy", "hold", "best", "should", "recommends", "top pick", "add more"):
        assert W.check(f"Readers {w} this.", "strict"), w


def test_every_desk_disclaimer_ends_with_the_fixed_one():
    """Each part's own disclaimer constant in finlit/world/ carries the site's fixed disclaimer verbatim (D5)."""
    found = 0
    for rel, line, s, name in WS.backend_texts():
        if "DISCLAIMER" in name:
            found += 1
            assert W.DISCLAIMER in s, f"{rel}:{line} {name}"
    assert found >= 8, found
