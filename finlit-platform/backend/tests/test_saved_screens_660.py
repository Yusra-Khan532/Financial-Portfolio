"""Task #660 (08-ab3): a saved Stock screener screen is kept on the account whole, so it comes back the same on another device.

Before: the server's ScreenState dropped `on` (the ready-made screens that are on), `macros` and `nsectors` (NSE macro sectors and sectors) and `mine`
without an error, and the next sign-in put that cut-down copy over the full one in the browser (frontend/src/lib/sync.tsx). The saved-screen alert job
read only the older single `model`, so its messages could follow other rules than the page.
"""

from __future__ import annotations

from finlit.screens import caps_bands_of, matches, rules_of, runnable
from test_auth import app, signed_in  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FULL = {"ranges": {"pe": {"max": 30}}, "sectors": [], "industries": [], "indices": [], "caps": [], "bands": [],
        "macros": ["Commodities"], "nsectors": ["Chemicals"], "on": ["lowdebt", "value"], "mine": ["pe"], "sort": "pe", "dir": "asc", "cols": ["pe"]}


async def test_a_saved_screen_comes_back_whole_from_the_account(app):  # noqa: F811
    c = await signed_in(app, "whole660@example.com", plan="silver")
    r = await c.put("/api/me/screens", json={"screens": [{"name": "Chemicals, low debt", "state": FULL, "notify": True}]})
    assert r.status_code == 200
    back = (await c.get("/api/me/state")).json()["screens"][0]["state"]
    # the test that would have caught it: each of these came back empty before
    assert back["macros"] == ["Commodities"] and back["nsectors"] == ["Chemicals"]
    assert back["on"] == ["lowdebt", "value"] and back["mine"] == ["pe"]
    assert back["ranges"] == {"pe": {"min": None, "max": 30.0}} and back["sort"] == "pe" and back["cols"] == ["pe"]
    # a screen saved before (no new fields) still saves, and a retired FinLit IQ screen in `on` is kept as saved (it never runs)
    assert (await c.put("/api/me/screens", json={"screens": [{"name": "Old", "state": {"ranges": {"pe": {"max": 20}}}},
                                                             {"name": "Retired", "state": {"on": ["modelcompound"]}}]})).status_code == 200
    # an unknown ready-made screen, or lists past the page's own limits, are refused
    for bad in ({"on": ["nope"]}, {"macros": ["x"] * 13}, {"nsectors": ["x"] * 23}, {"on": ["large"] * 41}, {"macros": ["x" * 61]}):
        assert (await c.put("/api/me/screens", json={"screens": [{"name": "Bad", "state": bad}]})).status_code == 422, bad
    await c.aclose()


def test_the_alert_job_stacks_ready_made_screens_as_the_page_does():
    # own pe at most 30 and "Value" (pe 0.1 to 15, pb 0.1 to 2): the stricter range wins, as frontend/src/lib/proscreen.ts `stack`
    st = {"ranges": {"pe": {"max": 30}}, "on": ["value", "lowdebt"]}
    assert rules_of(st) == {"pe": {"min": 0.1, "max": 15}, "pb": {"min": 0.1, "max": 2}, "debt_to_equity": {"max": 0.5}}
    # a filter the reader took over (`mine`) keeps the reader's own range
    assert rules_of({**st, "mine": ["pe"]})["pe"] == {"max": 30}
    # the older single `model` still brings the model's cut-offs (kept on the server)
    assert rules_of({"model": "pz_compound"}) == {"prism_quality": {"min": 70}, "prism_fundamental": {"min": 60}}
    # a ready-made screen's sizes and rating words narrow the screen's own
    assert caps_bands_of({"caps": ["Mid", "Small"], "on": ["clean"]}) == (["Mid"], [])
    assert caps_bands_of({"on": ["pz_strong"]}) == ([], ["strong"])
    row = {"pe": 12, "pb": 1.5, "debt_to_equity": 0.2, "industry": "Chemicals & Petrochemicals", "macro_sector": "Commodities"}
    assert matches(row, st) and not matches({**row, "pe": 20}, st) and matches({**row, "pe": 20}, {**st, "mine": ["pe"]})
    assert not matches({**row, "debt_to_equity": 0.9}, st)


def test_the_alert_job_reads_nse_macro_sectors_and_sectors():
    row = {"industry": "Cement & Cement Products", "macro_sector": "Commodities"}
    assert matches(row, {"macros": ["Commodities"]}) and not matches(row, {"macros": ["Services"]})
    assert matches(row, {"nsectors": ["Construction Materials"]}) and not matches(row, {"nsectors": ["Chemicals"]})
    assert not matches({"macro_sector": "Commodities"}, {"nsectors": ["Chemicals"]})       # no NSE industry: no NSE sector, never guessed


def test_the_alert_job_runs_a_screen_only_on_what_the_plan_includes():
    assert runnable({"on": ["large"]}, "basic") and not runnable({"on": ["value"]}, "basic") and runnable({"on": ["value"]}, "silver")
    assert not runnable({"on": ["pz_strong"]}, "silver") and runnable({"on": ["pz_strong"]}, "gold")
    assert not runnable({"on": ["pz_compound"]}, "silver") and runnable({"model": "pz_compound"}, "gold")
    assert not runnable({"on": ["modelcompound"]}, "gold") and not runnable({"model": "modelcompound"}, "gold")   # retired FinLit IQ: never runs
    assert not runnable({"bands": ["strong"]}, "silver") and runnable({"bands": ["strong"]}, "gold")


def test_every_part_the_page_saves_has_a_place_on_the_server():
    """The guard: a field added to the Stock screener's saved state (frontend/src/lib/proscreen.ts `PState`) must also be added to the server's
    `ScreenState`, or it is dropped without an error and the next sign-in overwrites the browser's copy."""
    import re
    from pathlib import Path
    from finlit.auth.routes import ScreenState
    src = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "proscreen.ts").read_text()
    body = re.search(r"export type PState = \{(.*?)\n\};", src, re.S).group(1)
    body = re.sub(r"//[^\n]*|/\*.*?\*/", "", body, flags=re.S)
    keys = set(re.findall(r"(\w+)\??:", body))
    assert {"ranges", "macros", "nsectors", "on", "mine"} <= keys       # the parse found the type
    assert keys <= set(ScreenState.model_fields), keys - set(ScreenState.model_fields)
