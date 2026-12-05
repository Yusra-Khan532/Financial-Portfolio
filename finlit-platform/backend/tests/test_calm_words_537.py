"""Task #537 (dev-47 G7 and I3, "calmer words"): the words a reader sees for a sector's state are Below trend, Bouncing back after a deep fall and
Behind and slowing, never Sold off, crash, sell-off, washout, capitulation or slipping. The stored codes (washout, thrust_cap, behind_slipping, ...)
do not change, and a file the weekly job wrote before the rename is served with today's words."""
import json
import re
from pathlib import Path

from finlit import sector_alerts, sector_api as api, sector_extra, sector_history as H
from finlit.ask import sectors as ask_sectors
from finlit.presets import sectorread

FX = Path(__file__).parent / "fixtures"
load = lambda n: json.loads((FX / "sectors_public" / n).read_text())  # noqa: E731
OLD = re.compile(r"[Ss]old[ -]off|\bcrash|sell-off|selling is spreading|being sold|slipping|sliding fast|Lead lost quickly|capitulation|\bwashout|"
                 r"[Hh]eavily sold", re.I)
# the fields a page or a message shows as words (codes such as state_code, corner and box are left out on purpose)
TEXT_KEYS = {"meaning", "summary", "how", "corner_name", "previous_corner_name", "box_name", "corner_meaning", "title", "text", "note", "from", "to",
             "line", "words", "state_meanings", "corner_meanings", "state_how", "how_to_use", "counts", "insights", "moments"}


def shown(v, key=None):
    """Every piece of text a reader can see in a payload: the values of TEXT_KEYS, and the keys of the maps keyed by a name (counts, meanings)."""
    out = []
    if isinstance(v, dict):
        for k, x in v.items():
            if key in ("counts", "state_meanings", "corner_meanings") and isinstance(k, str) and k != "Washout":   # "Washout" is the stored state name (a code)
                out.append(k)
            out += shown(x, k if k in TEXT_KEYS else key if key in ("insights", "moments", "words", "how_to_use") else None)
    elif isinstance(v, list):
        for x in v:
            out += shown(x, key)
    elif isinstance(v, str) and key in TEXT_KEYS:
        out.append(v)
    return out


def test_the_word_maps_use_the_calmer_words_and_keep_the_codes():
    assert H.WORD == {"sold_off": "Below trend", "crash": "Bouncing back after a deep fall", "bouncing": "Bouncing back", "rising": "Rising together",
                      "losing": "Losing steam", "no_signal": "No clear signal"}
    assert H.OF_CODE["washout"] == "sold_off" and H.OF_CODE["thrust_cap"] == "crash"      # the codes and keys stay
    for words in (sector_alerts.WORD, sectorread.PULSE_WORDS):
        assert words["washout"] == "Below trend" and words["thrust_cap"] == "Bouncing back after a deep fall" and words["fading"] == "Losing steam"
    for boxes in (sectorread.CORNER_NAMES, ask_sectors.BOXES, api._pub.CORNER_MEANING_NAME):
        assert boxes["behind_slipping"] == "Behind and slowing" and boxes["behind_gaining"] == "Behind but gaining"
    pub = api._pub
    texts = [*H.WORD.values(), *sector_alerts.WORD.values(), *sectorread.PULSE_WORDS.values(), *sectorread.CORNER_NAMES.values(), *ask_sectors.BOXES.values(),
             *pub.STATE_MEANING.values(), *pub.STATE_HOW.values(), *pub.CORNER_MEANING.values(), *pub.CORNER_HOW.values(), *pub.CORNER_MEANING_NAME.values(),
             *(x["text"] for x in pub.HOW_TO_USE_PULSE + pub.HOW_TO_USE_ROTATION)]
    old = [t for t in texts if OLD.search(t)]
    assert old == []


def test_the_server_text_reads_the_pack_words():
    m = api._pub.STATE_MEANING
    assert (m["washout"], m["thrust_c"], m["thrust_cap"]) == ("Most of its stocks below trend; no broad bounce yet", "Broad bounce after a fall",
                                                               "Broad bounce after a deep fall")
    assert "after a deep fall in which almost all of them" in api._pub.STATE_HOW["thrust_cap"]
    page = {"name": "Finance", "state_code": "thrust_c", "breadth": {"above_9": 80.0}, "last_thrust": {"type": "C", "sessions_ago": 13}}
    assert api._pub.plain_summary(page).startswith("Finance had a broad rebound 13 sessions ago, after a fall:")
    cap = api._pub.plain_summary({**page, "state_code": "thrust_cap"})
    assert "after a deep fall in which almost every stock kept falling" in cap


def test_a_stored_file_from_before_the_rename_is_served_with_todays_words():
    """The fixtures are batch files written before the rename ("Behind and slipping" in corner_name, the moves of the week and the counts)."""
    raw = load("_map.json")
    assert "Behind and slipping" in json.dumps(raw)                                     # the stored file still has the old name
    rot = api.public_rotation(raw)
    text = shown(rot)
    assert text and [t for t in text if OLD.search(t)] == []
    assert "Behind and slowing" in rot["counts"] and sum(rot["counts"].values()) == sum(raw["counts"].values())
    by_code = {r["corner"]: r["corner_name"] for r in rot["rows"]}
    assert by_code.get("behind_slipping", "Behind and slowing") == "Behind and slowing"
    for mv in rot["moved_this_week"]:
        row = next(r for r in rot["rows"] if r["slug"] == mv["slug"])
        assert (mv["from"], mv["to"]) == (row["previous_corner_name"], row["corner_name"])
    for c in rot["what_next"]["cards"]:
        assert c["box_name"] == api._pub.BOX_NAME[c["box"]] and all(x["box_name"] == api._pub.BOX_NAME[x["box"]] for x in c["next"])
    for name in ("_board.json",):
        body = api.public_board(load(name))
        assert [t for t in shown(body) if OLD.search(t)] == []
    for name in ("finance.json",):
        body = api.public_industry(load(name), top_stocks=10)
        assert [t for t in shown(body) if OLD.search(t)] == []
    card = api.public_rotation_group(load("power.json"))
    assert [t for t in shown(card) if OLD.search(t)] == []
    sec = json.loads((FX / "sectors" / "TATASTEEL.json").read_text())["sector"]
    assert [t for t in shown(api.public_stock_sector(sec)) if OLD.search(t)] == []


def test_the_charts_cards_and_moments_built_on_the_server_use_the_calmer_words():
    ds = [f"2026-{m:02d}-{d:02d}" for m in range(6, 12) for d in (1, 3, 6, 9, 12, 15, 18, 21, 24, 27)][:60]
    codes = ["washout"] * 20 + ["thrust_cap"] * 10 + ["confirmed"] * 10 + ["fading"] * 10 + ["washout"] * 10
    page = {"name": "Alpha", "slug": "alpha", "kind": "industry", "history": {"dates": ds, "above_20": [20.0 + (i % 30) for i in range(60)], "state_code": codes}}
    y = sector_extra.industry_year(page, days=60)
    assert y is not None
    text = [i["title"] + " " + i["text"] for i in y["insights"]] + [m["text"] for m in y["moments"]] + list(y["words"].values())
    assert [t for t in text if OLD.search(t)] == [] and any("below trend" in t.lower() for t in text)
