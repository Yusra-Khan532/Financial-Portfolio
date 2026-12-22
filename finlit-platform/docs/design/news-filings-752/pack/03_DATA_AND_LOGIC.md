# 03 · Data and logic

Source of truth: `extracted/logic.js`. Function names below match that file.

## 1. Filing record (one row of `data/sample-filings.json`)

| Field | Type | Example | Meaning |
|---|---|---|---|
| `id` | int | 1 | Unique id |
| `d` | int 0–6 | 0 | Day index, 0 = latest day (13 Dec), 6 = oldest (7 Dec) |
| `sym` | string | JINDALPOLY | NSE symbol, or BSE code (e.g. 540795) when there is no symbol |
| `co` | string | Jindal Poly Films | Company name |
| `t` | string | Update on a pending court case or dispute | FinLit plain headline, shown in the feed |
| `orig` | string | Pendency of Litigation(s)/dispute(s) | The exchange's own headline |
| `tp` | enum | `legal` | Topic: results, meetings, orders, deals, business, people, capital, rating, legal, compliance, other |
| `cat` | string | Pendency of Litigation(s)/dispute(s) or the outcome impacting the Company | Exchange category; also used to pick the "In plain words" text (`MEANS`) |
| `tone` | enum | `neu` | `pos`, `neu`, `neg`, or empty = not scored |
| `lv` | enum | `key` | Importance flag: `key` (worth a look), `std`, `rtn` (routine) |
| `res` | bool | false | Is it a results filing |

The sample holds 144 filings: 36 `key`, 84 `std`, 24 `rtn`; tone: 3 positive, 88 neutral, 1 negative, 52 empty.

## 2. Impact (the column the page is built around)

`impactOf(f)`:

```
if lv == 'key'  → High
if lv == 'rtn'  → Low
else            → Medium if tp ∈ {results, orders, deals, capital, legal, rating}, otherwise Low
```

Explanations shown on hover and in the reader (`IMPN`):

- **High**: Results, orders, big deals, regulator actions and disruptions. These usually matter to the share.
- **Medium**: Business updates, fund raising and tie-ups. Worth knowing, rarely decisive alone.
- **Low**: Routine or administrative. Usually no effect on the share.

Production note: this rule is a placeholder derived from `lv` and `tp`. Replace it with FinLit's real impact score if one exists, and keep the three labels.

## 3. Tone of the wording

`TONES`: `pos` → "Neutral–positive", `neu` → "Neutral", `neg` → "Neutral–negative". Routine filings (`lv = rtn`) and filings with no tone show **Not scored**.
Gauge marker position: neg 17 %, neu 50 %, pos 83 %. Copy under the gauge says it "describes the words, not the share". Keep that wording; tone is not a price call.

## 4. Topics and groups

11 topics (`TOPICS`) roll into 6 groups (`GROUPS`) used by the topic chips and the heat map:

| Group | Topics inside |
|---|---|
| Results & meetings | results, meetings |
| Orders, deals & business | orders, deals, business |
| Board & people | people |
| Shares, money & ratings | capital, rating |
| Rules & legal | legal, compliance |
| Other updates | other |

## 5. Filtering — `okF(state, filing)`

A filing is listed only if all of these pass:

1. Search `q` matches company + symbol + headline + category (case-insensitive)
2. Topic group `grp` (unless "all")
3. Day `day` (unless −1)
4. Impact `imp` (`all`, `hi`, `md`, `lo`)
5. Tone `tone` (`all`, `neg`, `neu`, `pos`, `none`)
6. Routine hidden: `hideRtn` (default true) drops `lv = rtn`
7. "Worth a look only": `keyOnly` keeps `lv = key`
8. My names: `mine` keeps symbols in the watchlist
9. Single company `coF`
10. Saved only `savedOnly`

Quick views (`PRE` in `TI`) set several of these at once. **Clear all** resets to `TDEF`.
Chip counts come from `nOf(overrides)`: how many filings would match if that chip were chosen with the other filters kept.

## 6. Sorting and grouping

- `sortKey = 'new'` newest first (day order, then id). `'key'` puts days' groups containing a `key` filing first.
- `byCo` groups the same company's filings under one row.
- Per day: first 6 rows, "Show 10 more" adds 10, "Load the next 50" pulls more. Routine filings are counted in "N routine hidden · show".

## 7. Period control

`range` ∈ 7, 30, 90. Only the latest 7 days are in the sample, so for 30 and 90 the page shows `rangeMsg` and the list does not change. Real build: request filings for the chosen range, add day groups beyond 7, and keep paging per day.

## 8. Reader pane

State `sel` = selected filing id (starts on the first `key` filing of the latest day). Opening a row sets `sel` and marks it read. Arrows move through the filtered list. Buttons: **View PDF** (opens the exchange original in a new tab; the sample only shows a toast), **Save for later** toggles `saved`, **Mark read / unread** toggles `read`. "In plain words" text is `MEANS[cat]` with `TOPIC_MEANS[tp]` as fallback; both are authored copy.

## 9. Other widgets

- **Filing pulse**: `DAYTOPIC["day:topic"]` is the whole-week count; `gDay(group, day)` and `gWeek(group)` sum it. Cell opacity = 0.12 + 0.88 × n / max, empty cells 0.04.
- **Decode the filing**: `QUIZ` = [company, headline, three answers, index of the right one, explanation]. State `qi` (question number), `qp` (answer picked, −1 = none yet), `qr` (right answers), `qs` (current streak, resets to 0 on a wrong answer), `qb` (best streak), `qdone`. Six questions; one answer per question.
- **My names**: `WATCH0` is the starting watchlist; "+ NTPC" style chips add companies; `mine` filters the feed.
- **Surprise me**: `roll()` spins the dice for 650 ms, then picks a random High-impact (`key`) filing that is unread and not the current one (any `key` filing if all are read), opens it in the reader and marks it read.
- **Live · N new**: `newN` starts at 3 in the sample (simulated). The pill reads "N new filings since you opened"; clicking it (`showNew`) sets `newN` to 0 and hides it. A real build should prepend the newly arrived filings at that moment.

## 10. Known gaps to close with real data

1. **Count mismatch.** Topic chips and the heat map use whole-week exchange volume (`DAYTOPIC`, e.g. "All topics 860", "Mon 186"), while Impact and Tone chips and the feed use the 120 loaded filings. In production derive every count from the same query so they agree.
2. **Day headers.** "Sat, 12 Dec · 27 filings" shows the real day total while the list loads in pages. Keep it that way, but label the loaded part ("6 of 27").
3. **30D / 90D** need data (section 7).
4. **Saved / Read / My names** are page state. Persist per user.
5. **Alerts for My names** and **Play digest** have no behaviour defined.
6. **Impact** rule is derived, not scored (section 2).

## 11. Safe to delete from `logic.js`

These came from earlier versions and are not on the final page: `MOVE` and `mvOf` (price move since filing), `DEALS`, `DEAL_DAYS`, `DSUM`, `ACTIVE`, `CLIENTS` (bulk and block deals), `STORY`, and the `tkPause` / ticker state. Removing them also removes the `mv*` fields from `fView`.

## 12. Suggested API

```
GET /api/filings?range=7|30|90&day=YYYY-MM-DD&imp=hi|md|lo&tone=pos|neu|neg|none
    &group=res|biz|ppl|cap|law|oth&q=text&hideRoutine=1&sort=new|key&cursor=…
→ { items: [Filing], counts: { imp:{hi,md,lo}, tone:{pos,neu,neg,none}, group:{…}, day:{…} },
    dayTotals: [{ date, total, worthALook, routine }], nextCursor }

Filing = { id, date, symbol, company, headline, originalHeadline, topic, category,
           tone, importance, impact, isResults, pdfUrl }
```

`counts` must be computed with the same filters as `items` (minus the chip's own dimension) so chip numbers match the list.

## 13. Test cases

| Do this | Expect |
|---|---|
| Load page | Light theme, More panel closed, 7D on, routine filings hidden, first key filing selected |
| Click Impact → High | Feed shows only High rows; chip counts for Tone change; an "actives" pill appears |
| Click Tone → Neutral–negative | One filing (Maruti Suzuki, sample) |
| Click 30D | Note appears; list unchanged (sample) |
| Click the Wed / Results cell in Filing pulse | Feed filtered to that group and day; pill shows both |
| Click bookmark on a row | Icon fills, Saved count 1, toast "Saved for later · {company}" |
| Open More → "My names" | Only Wipro, UPL, Max Estates, Maruti Suzuki, Carborundum Universal filings |
| Turn on reduced motion in the OS | No row or title animation |
