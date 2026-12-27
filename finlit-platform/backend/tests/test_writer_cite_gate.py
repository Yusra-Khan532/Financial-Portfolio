"""The line gate by id (ask/linegate.py with ask/citecheck.py; the coordinator, 27 Dec 2026, #2724): nothing is shown before the first lines
that carry a figure or a claim are checked; ids never reach the member; a writer that does not tie its lines to FinLit's figures gets FinLit's
own answer before the member has read anything."""
import asyncio

from finlit.ask import api, chatdoc, linegate

from test_chat_doc import BLOCK

NAMES = {"SAHYBANK": ["Sahyadri Bank Ltd", "Sahyadri Bank"]}


def run(pieces, tools=()):
    shown = []

    async def emit(event, data):
        shown.append((event, data))

    gate = linegate.LineGate(emit, lambda: list(tools), names=NAMES, cite={"doc": chatdoc.build([BLOCK]), "names": NAMES})

    async def go():
        for p in pieces:
            await gate("text", {"text": p})
        await gate.flush()
    asyncio.run(go())
    return gate, shown


def texts(shown):
    return "".join(d["text"] for e, d in shown if e == "text")


def test_a_cited_answer_is_shown_as_the_member_reads_it_with_its_sources_kept():
    gate, shown = run(["**Sahyadri Bank's quarter**\n", "Net profit fell {sahybank.np.growth.size} to {sahybank.np.q2fy27} in Q2 FY27.\n",
                       "Net interest margin was {sahybank.nim.q2fy27}, down from {sahybank.nim.q2fy26} a year earlier.\n",
                       "Sahyadri Bank lends mostly to small businesses in western Maharashtra [e1].\n", "Revenue was {sahybank.rev.q2fy27}."])
    out = texts(shown)
    assert "Net profit fell 6.6% to \u20b9612 crore in Q2 FY27." in out and "Revenue was \u20b94,210 crore." in out
    assert "{" not in out and "[e" not in out and not gate.uncited
    assert shown[0] == ("status", {"text": linegate.STATUS}) and gate.badges == ["sahybank_results", "sahybank_kpi_nim", "sahybank_brief"]


def test_nothing_is_shown_before_the_first_claims_are_checked():
    gate, shown = run(["**Sahyadri Bank's quarter**\n", "Net profit fell {sahybank.np.growth.size} to {sahybank.np.q2fy27}.\n"])
    assert texts(shown) and gate.summary()["claims"] == 1          # judged at the end of the writing: one claim, kept
    events = []

    async def emit(event, data):
        events.append(event)

    g = linegate.LineGate(emit, lambda: [], names=NAMES, cite={"doc": chatdoc.build([BLOCK]), "names": NAMES})

    async def go():
        await g("text", {"text": "**Heading**\nNet profit was {sahybank.np.q2fy27}.\nRevenue was {sahybank.rev.q2fy27}.\n"})
    asyncio.run(go())
    assert events == ["status"]                                     # two claims checked, the third not yet written: nothing shown


def test_a_writer_that_does_not_tie_its_lines_gets_finlit_s_own_answer_and_the_member_saw_nothing():
    gate, shown = run(["Net profit was 700 crore in the quarter.\n", "Sahyadri Bank opened 40 branches in the quarter.\n",
                       "Revenue was {sahybank.rev.q2fy27}.\n", "More words that would follow."])
    assert gate.uncited and texts(shown) == "" and gate.summary()["uncited"] is True
    assert gate.summary()["typedUntied"] == 2


def test_after_the_first_claims_pass_a_bad_line_is_cut_and_the_answer_is_never_swapped():
    gate, shown = run(["Net profit was {sahybank.np.q2fy27}.\n", "Revenue was {sahybank.rev.q2fy27}.\n",
                       "Net interest margin was {sahybank.nim.q2fy27}.\n", "Consolidated net profit was {sahybank.np.q2fy27}.\n",
                       "Operating margin was {sahybank.opm.q2fy27}."])
    out = texts(shown)
    assert not gate.uncited and "Consolidated" not in out and "Operating margin was 26.2%." in out and gate.cut == 1


def test_a_figure_the_writer_read_with_a_tool_passes_to_the_figure_check():
    tool = ("get_financials", {"symbol": "SAHYBANK"}, {"text": "Deposits, Sep 2026: Rs 58,400 crore", "error": False})
    gate, shown = run(["Net profit was {sahybank.np.q2fy27}.\n", "Deposits were Rs 58,400 crore at the end of September.\n",
                       "Revenue was {sahybank.rev.q2fy27}."], tools=[tool])
    assert "Deposits were Rs 58,400 crore" in texts(shown) and not gate.uncited


def test_by_id_is_off_unless_the_server_says_so(monkeypatch):
    monkeypatch.delenv("ASK_CITE", raising=False)
    assert api.cite_on() is False
    monkeypatch.setenv("ASK_CITE", "on")
    assert api.cite_on() is True
