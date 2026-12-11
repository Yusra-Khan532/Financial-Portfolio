"""Task #542 (dev pack 5.4.2), item 67: one name for each Rotation box. The API names a box from its code ("Behind and slowing"); a list stored before
task #537 renamed "Behind and slipping" kept the old words in sr_rotation, and the Sectors screen's industry board printed them."""
from finlit.presets import api
from finlit.presets.sectorread import CORNER_NAMES, group_fields


def test_the_board_names_a_box_from_its_code_not_the_stored_words():
    rows = [{"sr_slug": "power", "sr_industry": "Power", "sr_corner": "behind_slipping", "sr_rotation": "Behind and slipping · 3 wk", "sr_pulse": "Below trend", "sr_pulse_code": "washout"},
            {"sr_slug": "banks", "sr_industry": "Banks", "sr_corner": "ahead_gaining", "sr_rotation": "Ahead and gaining · 2 wk", "sr_pulse": None, "sr_pulse_code": None}]
    board = {b["slug"]: b for b in api._board(rows, {})}
    assert board["power"]["rotation"] == "Behind and slowing"
    assert board["banks"]["rotation"] == "Ahead and gaining"
    assert "slipping" not in " ".join(CORNER_NAMES.values())


def test_a_row_without_a_code_keeps_its_stored_words():
    board = api._board([{"sr_slug": "x", "sr_industry": "X", "sr_corner": None, "sr_rotation": "Near the average · 1 wk"}], {})
    assert board[0]["rotation"] == "Near the average"


def test_new_readings_already_use_the_name():
    f = group_fields({"name": "Power", "slug": "power", "state_code": "washout", "breadth": {}}, {"corner": "behind_slipping", "weeks_in_corner": 3})
    assert f["sr_rotation"] == "Behind and slowing · 3 wk"
