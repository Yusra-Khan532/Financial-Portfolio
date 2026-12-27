"""WRITER PR 2 (the coordinator, 27 Dec 2026): each line of the outside writer's answer is held until it has passed the writer check, then shown
(ask/linegate.py); nothing false is on the member's screen, even for a moment. And the delay it adds, measured."""
import json
import time

from finlit.ask import linegate, service
from finlit.ask import writercheck as W
from test_writer_truth import BANK, BANK_LEAD, IT, IT_FIN, IT_LEAD


class Screen:
    """What the member's screen gets, in order."""

    def __init__(self):
        self.events = []

    async def __call__(self, event, data):
        self.events.append((event, dict(data)))

    def text(self):
        out = ""
        for e, d in self.events:
            if e == "text":
                out += d["text"]
            elif e == "replace":
                out = d["text"]
        return out


def gate(reads, screen):
    return linegate.LineGate(screen, lambda: reads, fixed=(service.INCOMPLETE, service.CUT_SHORT, service.WITHDRAWN))


async def write(g, text, size=7):
    for i in range(0, len(text), size):          # the writer's pieces never fall on line ends
        await g("text", {"text": text[i:i + size]})
    await g.flush()


async def test_a_false_line_never_reaches_the_screen_and_a_true_one_comes_whole():
    screen = Screen()
    g = gate(BANK, screen)
    wrong = "- Anil Kumar resigned over the results."
    right = "- Net profit rose to Rs 640 crore from Rs 615.4 crore, up 4.0%."
    await write(g, f"{BANK_LEAD}\n{wrong}\n{right}")
    shown = [d["text"] for e, d in screen.events if e == "text"]
    assert all("resigned" not in t for t in shown)
    assert shown == [BANK_LEAD, "\n" + right]                          # each line whole, once it has passed
    assert [e for e, _ in screen.events].count("status") == 1 and screen.events[0] == ("status", {"text": linegate.STATUS})


async def test_nothing_is_shown_once_the_lead_is_cut():
    screen = Screen()
    g = gate(BANK, screen)
    await write(g, "Sahyadri Bank's net interest margin rose to 3.10% from 3.42%.\n- Net profit rose to Rs 640 crore from Rs 615.4 crore.")
    assert screen.text() == "" and g.dead


async def test_a_table_row_waits_for_its_rule_row_and_is_read_with_its_header():
    screen = Screen()
    g = gate(BANK, screen)
    await write(g, f"{BANK_LEAD}\n\n| Measure | Q2 FY27 | Q2 FY26 |\n|---|---|---|\n| Net interest margin | 3.10% | 3.42% |\n| CASA ratio | 38.00% | 41.00% |")
    t = screen.text()
    assert "| Measure | Q2 FY27 | Q2 FY26 |" in t and "| Net interest margin | 3.10% | 3.42% |" in t and "41.00%" not in t


async def test_a_swapped_table_row_is_cut():
    screen = Screen()
    g = gate(BANK, screen)
    await write(g, f"{BANK_LEAD}\n\n| Measure | Q2 FY27 | Q2 FY26 |\n|---|---|---|\n| Net interest margin | 3.42% | 3.10% |")
    assert "3.42% | 3.10%" not in screen.text()


async def test_a_rewrite_is_checked_whole_before_it_is_shown_and_fixed_lines_pass():
    screen = Screen()
    g = gate(BANK, screen)
    await g("replace", {"text": f"{BANK_LEAD}\n- The bank faces a fraud investigation."})
    assert "fraud" not in screen.text() and screen.text().startswith(BANK_LEAD)
    await g("replace", {"text": service.WITHDRAWN})
    assert screen.text() == service.WITHDRAWN
    await g("replace", {"text": ""})
    assert screen.text() == "" and not g.dead


async def test_the_shown_text_is_what_the_whole_check_keeps():
    text = f"{IT_LEAD}\n- Attrition rose to 13.2% from 15.8%.\n- Revenue grew 2.0% from the previous quarter.\n- Meera Iyer said she would step down."
    screen = Screen()
    g = gate(IT, screen)
    await write(g, text)
    whole = W.check(text, IT)
    assert g.shown.strip() == whole["text"].split("\n\n" + W.LEFT_OUT.split("{")[0])[0].strip().rstrip()
    assert len(whole["cut"]) == 2 and g.cut == 2


async def test_the_delay_each_line_adds_is_its_check_well_under_ten_milliseconds():
    # a long answer on a big read: 40 lines, a quarterly table of 12 quarters and ten rows
    fin = json.loads(json.dumps(IT_FIN))
    pl = fin["quarterly"]["pl"]
    pl["periods"] = [f"{m} {y}" for y in range(2024, 2027) for m in ("Mar", "Jun", "Sep", "Dec")]
    pl["periodEnds"] = [f"{y}-{m}" for y in range(2024, 2027) for m in ("03-31", "06-30", "09-30", "12-31")]
    pl["rows"] = {k: [1000 + 37 * i + j for i in range(12)] for j, k in enumerate(("revenue", "operating_profit", "net_profit", "other_income",
                                                                                "expenses", "pbt", "tax", "eps", "debt", "cash"))}
    reads = IT + [("get_financials", {"symbol": "VARDHINFO"}, json.dumps(fin)), ("read_company_document", {"symbol": "VARDHINFO"}, IT[2][2] * 40)]
    lines = [IT_LEAD] + [f"- Revenue grew 2.0% from the previous quarter, and attrition fell to 13.2% from 15.8% a year earlier ({i})." for i in range(39)]
    screen = Screen()
    g = gate(reads, screen)
    t0 = time.monotonic()
    await write(g, "\n".join(lines))
    took = time.monotonic() - t0
    per_line = sorted(g.checks)
    assert len(per_line) == 40 and per_line[len(per_line) // 2] < 0.01, per_line[len(per_line) // 2]
    assert took < 2.0
