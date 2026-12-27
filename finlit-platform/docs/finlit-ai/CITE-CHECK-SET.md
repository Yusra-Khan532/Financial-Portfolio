# A test set for the writer check by id

The check by id (`backend/finlit/ask/citecheck.py`) reads one written line against one answer document and cuts the line or lets it pass. A set measures it: some lines that are right, some that are wrong, each against the document of the company it is about.

## The one command

From `finlit-platform/backend`:

```
python scripts/cite_check_set.py /path/to/your_set.py
```

It prints each line the check got wrong (a right line it cut, with its reasons, or a wrong line it passed), then the two counts:

```
wrong passed N of W (x%); right cut M of R (y%)
```

Add `--all` to print every line. The script changes nothing and reads nothing outside the set's file.

## The set: one Python file with three names

**`DOCS`**: `{symbol: document}`, one answer document per company, in the answer format (`finlit/ask/answerdoc.py`):

```
{"subject": {"kind": "company", "id": "SYMBOL"},
 "private": False,
 "cells":  {cell id: cell},
 "blocks": [...]}
```

- **A cell** is a figure FinLit holds, made with `answerdoc.cell(value, unit, period, source, basis)`. A worked-out figure (a growth, its size, a share, a difference, a ratio) is made with `answerdoc.derive(op, formula, inputs, cells, unit, period)`. Make the cells with these two functions so that each display is exactly what the format shows.
- **A cell id** is lower case, starts with a letter, and holds only letters, digits, dots and underscores, for example `abc.np.q2fy27`.
- **Units:** `inr_cr`, `inr`, `pct`, `pct2`, `pp`, `pp2`, `pts2`, `x`, `count`, `days`, `text`.
- **Periods:** written as `Q2 FY27`, `FY26` and the like.
- **Basis:** `consolidated` or `standalone`.
- **The blocks** hold the sentences a line may rest on:
  - `quote`: up to 3 items `{text, speaker, source}`;
  - `timeline`: items `{date, what, source}`;
  - `definition`: `{kind, text, source}`, where the source's link starts with `/learn/`;
  - `sources`: `{kind: "sources", items: [{id, name, link, date}]}`, which every source id above must name. A company's own page is `/stocks/SYMBOL`.

**`LINES`**: a list of `{"company": SYMBOL, "text": line, "right": True or False}`. A `"kind"` label may be added; the script ignores it.

- **A figure** in a line is written `{cell id}`, which stands for that cell's display. A figure typed as plain text is also allowed: the check attaches it when exactly one held cell fits it.
- **A claim** rests on a sentence of the document, written `[eN]`. N counts from 1 in the order `answerwords.evidence(doc)` lists the sentences: the quotes, then the timeline, then the definitions. Work N out with that function rather than counting by hand.

**`NAMES`** (optional): `{symbol: [names]}`, the names each company goes by (full name, short name, one word). The check uses them to tell which company a line names.
