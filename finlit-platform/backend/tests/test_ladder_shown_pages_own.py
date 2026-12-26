"""OWN-AI (the owner's member run M9, 25 Dec 2026, Q6): "Why have Indian IT stocks moved the way they have over the last three months?" was
answered from the IT - Software doc, and its "Read on FinLit" link went to Footwear, the open search's top piece, which the answer never
showed (pages.page_links links the search's first piece). A Learn page is offered only when the answer shows a line from it."""
from finlit.ask import ladder

IT = "/learn/sectors/information-technology/it-software"
SHOWN = ["From FinLit Learn:", f"- IT services revenue grew 4% ... (FinLit Learn: IT - Software › Key highlights · 22 Dec 2026, finlitventures.com{IT}?view=full#key)"]


def test_a_learn_page_the_answer_never_shows_is_not_linked():
    links = [{"to": "/learn/sectors/consumer-discretionary/footwear?view=full#env", "label": "FinLit Learn: Footwear › The operating environment"},
             {"to": f"{IT}#key", "label": "FinLit Learn: IT - Software"}, {"to": "/documents", "label": "Annual reports & presentations"},
             {"to": "/stocks/TCS", "label": "TCS company report"}]
    got = ladder.shown_pages(links, SHOWN)
    assert [x["to"] for x in got] == [f"{IT}#key", "/documents", "/stocks/TCS"]


def test_with_no_learn_line_shown_no_learn_page_is_linked_and_others_stay():
    links = [{"to": "/learn/sectors/consumer-discretionary/footwear", "label": "Footwear"}, {"to": "/stocks/TCS", "label": "TCS company report"}]
    assert ladder.shown_pages(links, ["- TCS: price ₹4,124 (finlitventures.com/stocks/TCS)"]) == [{"to": "/stocks/TCS", "label": "TCS company report"}]
    assert ladder.shown_pages([], SHOWN) == []


class GW:
    def __init__(self, pieces):
        self.pieces = pieces

    async def json(self, path, params=None, **k):
        if path == "/api/learn/pieces":
            return {"pieces": self.pieces}
        return {}


async def test_the_answered_reply_offers_no_page_it_never_showed(monkeypatch):
    from finlit.learn import api as learn_api
    monkeypatch.setattr(learn_api, "piece_chips", lambda q: [{"to": "/learn/sectors/consumer-discretionary/footwear?view=full#env",
                                                              "label": "FinLit Learn: Footwear › The operating environment"}])
    piece = {"doc": "IT - Software", "heading": "Key highlights", "section": "Key highlights", "as_of": "2026-12-22",
             "text": "Indian IT stocks moved with US tech spending: IT services revenue grew 4% in the quarter.",
             "cite": "FinLit Learn: IT - Software › Key highlights · 22 Dec 2026", "link": f"{IT}?view=full#key"}
    got = await ladder.no_model(GW([piece]), "Why have Indian IT stocks moved?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"][:300]
    assert not any("footwear" in x["to"] for x in got["pages"]), got["pages"]


def test_a_page_whose_address_only_begins_like_a_cited_one_is_not_shown():
    links = [{"to": "/learn/sectors/information-technology/it", "label": "IT"}, {"to": f"{IT}#key", "label": "IT - Software"},
             {"to": "/learn/sectors/information-technology/it-software/consulting", "label": "a deeper page"}]
    assert [x["to"] for x in ladder.shown_pages(links, SHOWN)] == [f"{IT}#key"]
    for end in ("", " ", ")", "/", "/)", "#watch", "?view=full", '"', "]"):
        assert ladder.shown_pages([{"to": IT, "label": "x"}], [f"see finlitventures.com{IT}{end}"]), repr(end)
