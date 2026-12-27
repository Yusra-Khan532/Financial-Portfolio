"""Two counts for the company-facts answers (the coordinator, 27 Dec 2026). Read-only: SELECT only, in a read-only session with a 60 s statement
timeout; it writes nothing, prints counts and no company's figures. Two queries over the last 60 days, so it needs no quiet window.

1. Results dates from the companies' own notices: the results calendar ends with FinEdge on 22 Jan 2027, so the next results date is read from the
   company's own notice of a board meeting too. Over the last 60 days of exchange filings: how many notices name a later board-meeting date for
   results; and of the results calendar's dates in that window and the next 60 days, how many the notices give on the same day, another day,
   or not at all.
2. The insider reader's "not a form" files: the exchange's "Insider Trading / SAST" category holds more than trade forms. Each file the reader
   recorded as not_form, grouped by what its title names (pledges and encumbrances, yearly declarations, trading-window letters, Form C or
   Regulation 7(2) by its title, takeover-code disclosures, other), so a missed layout shows as Form C titles under not_form.

The notice test is a copy of finlit/ask/answerfacts.meeting_notice (tests/test_answer_facts_counts.py holds the two to the same cases), as this
file runs on the server's code, which does not have that module yet.

Run (one line, on the server):
cd /opt/finlit/src && git fetch -q origin claude/923-answer-facts && git show COMMIT:finlit-platform/backend/scripts/answer_facts_counts.py | bash finlit-platform/deploy/aws/deploy.sh compose exec -T jobs python -"""
import asyncio
import datetime
import os
import re
import sys

BACK, AHEAD = 60, 60
FILING_SOURCE = "Exchange filing"
SOURCE_RESULTS = "FinEdge results calendar"

_MEETING = re.compile(r"\bboard meeting\b|\bmeeting of the board\b", re.I)
_FOR_RESULTS = re.compile(r"\b(?:financial |audited |unaudited )?results?\b", re.I)
_NOT_NOTICE = re.compile(r"\boutcome\b|\bheld on\b(?!.*\bto be held\b)|\bconcluded\b|\bpostal ballot\b", re.I)
_PERIOD_END = re.compile('\\b(?:quarter|half[- ]?year|year|period|(?:three|six|nine|twelve) months|months|Q[1-4]|H[12])\\s+(?:ended|ending)\\s+(?:on\\s+)?(?:the\\s+)?(?:\\d{1,2}(?:st|nd|rd|th)?[\\s,-]*(?:of\\s+)?(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\\.?(?:,?\\s*(?:19|20)\\d{2}(?!\\d))?|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\\.?[\\s,]*\\d{1,2}(?!\\d)(?:st|nd|rd|th)?(?:,?\\s*(?:19|20)\\d{2}(?!\\d))?|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\\.?[\\s,]*(?:19|20)\\d{2}(?!\\d)|\\d{1,2}[./-]\\d{1,2}(?:[./-](?:19|20)?\\d{2})?(?!\\d))', re.I)   # a copy of finlit/myinvest/week.PERIOD_END; the test holds the two equal
_MON = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
_D1 = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-/]+([A-Za-z]{3,9})[\s\-/,]+((?:19|20)\d{2})\b")
_D2 = re.compile(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+((?:19|20)\d{2})\b")
_D3 = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-]((?:19|20)\d{2})\b")

KINDS = (("pledge or encumbrance", re.compile(r"\bencumb\w*|\bpledg\w*|regulation\s*31\s*\(\s*[12]|reg\.?\s*31\s*\(\s*[12]", re.I)),
         ("yearly declaration", re.compile(r"regulation\s*31\s*\(\s*4|reg\.?\s*31\s*\(\s*4|\bannual disclosure|\bdeclaration\b", re.I)),
         ("trading window", re.compile(r"\btrading window\b|\bclosure of trading\b", re.I)),
         ("Form C or Regulation 7(2) by its title", re.compile(r"\bform\s*c\b|regulation\s*7\s*\(\s*2|reg\.?\s*7\s*\(\s*2|continual disclosure", re.I)),
         ("takeover code", re.compile(r"regulation\s*(?:10|29)\b|reg\.?\s*(?:10|29)\b|\bsast\b|substantial acquisition", re.I)))


def dates_in(text):
    out = []
    for rx, order in ((_D1, (3, 2, 1)), (_D2, (3, 1, 2)), (_D3, (3, 2, 1))):
        for m in rx.finditer(text):
            y, mo, d = (m.group(i) for i in order)
            mo = int(mo) if mo.isdigit() else _MON.get(mo[:3].lower())
            try:
                out.append(datetime.date(int(y), mo, int(d)))
            except (TypeError, ValueError):
                pass
    return out


def meeting_notice(category, title, lead, filed):
    """The same answer as finlit/ask/answerfacts.meeting_notice: {"on", "changed"} or None. Pure: tested."""
    text = f"{title} {(lead or '')[:600]}"
    is_notice = (category or "").lower().startswith("board meeting") or bool(_MEETING.search(text))
    if not is_notice or not _FOR_RESULTS.search(text) or _NOT_NOTICE.search(title or "") or (category or "").lower().startswith("outcome"):
        return None
    later = sorted(d for d in dates_in(_PERIOD_END.sub(" ", text)) if filed < d <= filed + datetime.timedelta(days=400))
    return {"on": later[0], "changed": bool(re.search(r"re-?scheduled|postponed|preponed|cancel|revised date|change in (?:the )?date", text, re.I))} if later else None


def notice_counts(filings, calendar, today):
    """{"notices", "companies", "calendar", "same_day", "other_day", "none"}: filings (symbol, item_date, title, lead, category), calendar
    (symbol, item_date). The newest notice of a company decides its date. Pure: tested."""
    newest = {}
    n = 0
    for f in sorted(filings, key=lambda f: f["item_date"]):
        got = meeting_notice(f["category"], f["title"] or "", f["lead"] or "", f["item_date"])
        if got:
            n += 1
            newest[f["symbol"]] = got["on"]
    out = {"notices": n, "companies": len(newest), "calendar": 0, "same_day": 0, "other_day": 0, "none": 0}
    for c in calendar:
        out["calendar"] += 1
        on = newest.get(c["symbol"])
        out["same_day" if on == c["item_date"] else "other_day" if on else "none"] += 1
    return out


def form_kinds(titles):
    """{kind: count} of the not_form files' titles, each counted once under the first kind it names, else "other". Pure: tested."""
    out = {}
    for t in titles:
        k = next((name for name, rx in KINDS if rx.search(t or "")), "other")
        out[k] = out.get(k, 0) + 1
    return out


async def main(conn=None, today=None):
    import asyncpg
    own = conn is None
    if own:
        conn = await asyncpg.connect(os.environ["DATABASE_URL"], server_settings={"default_transaction_read_only": "on", "statement_timeout": "60000"})
    today = today or datetime.date.today()
    try:
        filings = await conn.fetch("SELECT symbol, item_date, title, lead, category FROM feed_items WHERE source = $1 AND symbol IS NOT NULL AND item_date "
                                   "BETWEEN $2 AND $3 AND (category ILIKE 'board meeting%' OR title ~* 'board meeting|meeting of the board')",
                                   FILING_SOURCE, today - datetime.timedelta(days=BACK), today)
        calendar = await conn.fetch("SELECT DISTINCT symbol, item_date FROM feed_items WHERE kind = 'result' AND source = $1 AND item_date BETWEEN $2 AND $3",
                                    SOURCE_RESULTS, today - datetime.timedelta(days=BACK), today + datetime.timedelta(days=AHEAD))
        titles = [r["title"] for r in await conn.fetch("SELECT f.title FROM insider_read r JOIN feed_items f ON f.id = r.feed_id WHERE r.status = 'not_form'")]
    finally:
        if own:
            await conn.close()
    c = notice_counts([dict(r) for r in filings], [dict(r) for r in calendar], today)
    print(f"1. Board-meeting filings read ({BACK} days): {len(filings)}; notices naming a later results date: {c['notices']}, for {c['companies']} companies")
    print(f"   Results calendar dates (last {BACK} and next {AHEAD} days): {c['calendar']}; a notice gives the same day: {c['same_day']}, "
          f"another day: {c['other_day']}, none: {c['none']}")
    k = form_kinds(titles)
    print(f"2. Insider files recorded as not a form: {len(titles)}; by their title: " + ", ".join(f"{v} {n}" for n, v in sorted(k.items(), key=lambda x: -x[1])))
    print("END")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
