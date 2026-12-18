"""Task #813 (FinLit AI plan D6): the time machine. Every Learn document as it read on any day and what changed since, from the section versions
A5 keeps (task #764); a paid section shows only its title and the plan that opens it, for any date."""
from datetime import datetime, timedelta, timezone

import pytest

from finlit.learn import timemachine as TM, tree
from test_auth import anon, app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
BANKS = "A-I-financial-services--banks"


def test_plain_text_and_the_sentences_added_and_taken_out():
    assert TM.plain("<p>Deposits rose 12% to ₹2,40,000 Cr.</p><p>NIM was 3.4%.</p>") == "Deposits rose 12% to ₹2,40,000 Cr.\nNIM was 3.4%."
    d = TM.diff("Deposits rose 12%. NIM was 3.4%. Asset quality held.", "Deposits rose 14%. NIM was 3.4%. Asset quality held. CASA fell to 38%.")
    assert d["changed"] and d["removed"] == ["Deposits rose 12%."] and d["added"] == ["Deposits rose 14%.", "CASA fell to 38%."]
    assert d["wordsBefore"] == 9 and d["wordsNow"] == 13
    assert TM.diff("Same text.", "Same text.")["changed"] is False


@pg
async def test_the_document_as_it_read_then_and_what_changed_with_paid_text_kept_to_its_plan(app, anon):  # noqa: F811
    st = app.state.store
    await _seed(st)
    now = datetime.now(timezone.utc)
    async with st.pool.acquire() as conn:
        for key, access in (("tm-free", "free"), ("tm-paid", "paid")):
            await conn.execute("DELETE FROM doc_section WHERE doc_id = $1 AND view = 'full' AND section_key = $2", BANKS, key)
            for v, (days, body) in enumerate(((400, "<p>Deposits rose 12%. NIM was 3.4%.</p>"), (10, "<p>Deposits rose 14%. NIM was 3.4%. CASA fell to 38%.</p>")), 1):
                await conn.execute("""INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, answer_line, body_html,
                                                               as_of, is_current) VALUES ($1, 'full', $2, $3, 98, $4, 'primer', $5, 'lead', $6, $7, $8)""",
                                   BANKS, key, v, f"Time machine {access}", access, body, now - timedelta(days=days), v == 2)
    slug = tree.by_id()[BANKS]["slug"]
    year_ago = (now - timedelta(days=365)).date().isoformat()
    try:
        r = await anon.get("/api/learn/versions", params={"path": slug, "view": "full"})
        assert r.status_code == 200
        secs = {s["key"]: s for s in r.json()["sections"]}
        assert [v["version"] for v in secs["tm-free"]["versions"]] == [2, 1] and secs["tm-free"]["versions"][0]["current"] is True
        then = (await anon.get("/api/learn/as-of", params={"path": slug, "view": "full", "date": year_ago})).json()
        tm = {s["key"]: s for s in then["sections"]}
        assert tm["tm-free"]["version"] == 1 and tm["tm-free"]["text"] == "Deposits rose 12%. NIM was 3.4%."
        assert "text" not in tm["tm-paid"] and tm["tm-paid"]["locked"].startswith("This section is in the")   # paid text never to a visitor
        ch = (await anon.get("/api/learn/changes", params={"path": slug, "view": "full", "since": year_ago})).json()
        c = {s["key"]: s for s in ch["sections"]}
        assert c["tm-free"]["changed"] and c["tm-free"]["added"] == ["Deposits rose 14%.", "CASA fell to 38%."] and c["tm-free"]["removed"] == ["Deposits rose 12%."]
        assert c["tm-free"]["versionThen"] == 1 and c["tm-free"]["versionNow"] == 2 and "added" not in c["tm-paid"]
        assert (await anon.get("/api/learn/as-of", params={"path": slug, "view": "full", "date": "last year"})).status_code == 422
        assert (await anon.get("/api/learn/versions", params={"path": "/learn/nowhere"})).status_code == 404
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM doc_section WHERE doc_id = $1 AND section_key LIKE 'tm-%'", BANKS)
