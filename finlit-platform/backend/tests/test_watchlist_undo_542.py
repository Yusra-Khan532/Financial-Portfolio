"""Task #542, item 71 (5 Dec 2026): Remove on the watchlist row with Undo. Undo puts a stock back exactly as it was (its place, the date and price it was
added at, its note, target and price alert). The page keeps the lists in the browser and saves them whole (PUT /api/me/watchlist), and a removal never
deletes the stock's details, so no new endpoint is needed: this checks that a save carries every detail through unchanged, field for field."""
from finlit.auth.routes import WatchlistIn

RESTORED = {
    "lists": [{"id": "main", "name": "My watchlist", "symbols": ["ICICIBANK", "SBIN"]}],
    "meta": {"ICICIBANK": {"added": 1764050400000, "addedPrice": 1388.4, "note": "Results on 5 Dec", "target": 1450.0, "nearAlert": False},
             "SBIN": {"added": 1763877600000, "addedPrice": 1132.65}},
}


def test_a_restored_list_saves_every_detail_unchanged():
    body = WatchlistIn.model_validate(RESTORED)
    assert [lst.model_dump(exclude_none=True) for lst in body.lists] == RESTORED["lists"]          # the stock back in its place
    assert {k: v.model_dump(exclude_none=True) for k, v in body.meta.items()} == RESTORED["meta"]  # added date and price, note, target, alert


def test_a_removed_stocks_details_may_stay_saved_while_it_is_in_no_list():
    """Between Remove and Undo the stock is in no list; its details are still saved with the lists (they are what Undo restores)."""
    gone = {"lists": [{"id": "main", "name": "My watchlist", "symbols": ["SBIN"]}], "meta": RESTORED["meta"]}
    body = WatchlistIn.model_validate(gone)
    assert body.meta["ICICIBANK"].addedPrice == 1388.4 and body.meta["ICICIBANK"].note == "Results on 5 Dec"
