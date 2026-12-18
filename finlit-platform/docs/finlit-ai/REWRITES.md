# Rewrites on results season (FinLit AI plan C3, task #838)

PLAN.md C3: "flagged sections rewritten (by a model in batch or in a session), audited, then published; failing text is held, never shown."

## The flow

1. **Flagged (C1, task #802).** Every night, the nightly facts flag each Full report whose written figures moved (`doc_facts.moved`, `moved_at`).
2. **Queue.** `rewrites.queue()` lists the flagged reports and, for each one, the sections its moves touch. A section leaves the queue once it has a rewrite published after the move. The sections each kind of move touches:

   | Move | Sections |
   |---|---|
   | a new quarter | key highlights, the latest quarter, scale and peers, profitability, what to watch, company snapshots |
   | results restated | the latest quarter, peers, profitability, company snapshots |
   | the quarter's sums | key highlights, the latest quarter, profitability |
   | companies counted | key highlights, the industry today, method |
   | the split | the industry today, peers |

3. **Brief.** `rewrites.brief()` gives the writer what moved, tonight's facts (from FinLit's database), each section's current text and the rules: describe, never advise; every figure from the facts; keep the tables, the live marks and at least 60% of the prose.
4. **Writer.** Today the writer is a session:
   - `python -m finlit.worker learn-rewrites --export DIR` writes one brief per report;
   - `--import FILE` hands the rewritten sections back.

   The admin routes do the same: `GET /api/admin/learn/rewrites/queue`, `GET .../brief/{doc_id}`, `POST /api/admin/learn/rewrites`, and `GET /api/admin/learn/rewrites` for the list. A batch model is the other route PLAN.md names; whether one is used, and which, is decided under NO-API.md, so nothing here calls an outside model.
5. **Audit, by code.** Each section has to pass three checks:
   - **The site's own checks** (`learn/checks.py`), after the site's cleaning: the one-line answer, no advice words, no unofficial link, no sample values.
   - **Figures:** every figure must be in tonight's facts, the report's fact file, or the report's sections that are not being rewritten. The number rules are those of `scripts/deep_report_audit.py`: rounding is allowed, and years and small counts are labels, not figures. On the server the fact file is not in the image, so only tonight's facts and the unchanged sections count there, which is stricter.
   - **Depth:** at least 60% of the old prose, and no fewer tables.

   A text written against facts that have changed since is held: the writer asks for a new brief.
6. **Published or held.** Each outcome is kept in `doc_rewrite` (migration 311):
   - **Published:** one current text per section; an earlier one is marked superseded.
   - **Held:** kept with its reasons, and never shown.
7. **Shown.** The nightly learn-docs run lays the published texts over the pack's sections (`loader.views`). It then runs the site's checks again, so a text that would fail there is held there too. The section gets a new version in `doc_section` (its history kept, task #764), and FinLit AI's chunks and pieces are rebuilt from it.

## Measured

On the Banks Full report, its six flagged sections are audited in 0.12 s (74 MB for the process). Its current text passes, so the audit does not hold good text. An invented figure, an advice word, a section cut short or a stale digest is held.

## Open

- **The batch-model route,** decided under NO-API.md.
- **The first results-season run:** the next new quarter of the largest companies.
- **#1790 (C1):** this PR is stacked on it. Once #1790 merges, `main` is merged in (never a force-push).
