# Fund answer: where it stands (D16, paused 27 Dec 2026, about 09:15 UTC)

PR #2850 (draft, base claude/answer-format), branch claude/fund-answer. Code: backend/finlit/ask/answerfund.py, one hook in answersend.build,
`page=body.page` in ask/api.py, spread.shares_of / pair_overlap; tests/test_answer_fund.py; 15 samples in docs/finlit-ai/answer-doc/fund/fund-*.json
and fund-samples.md.

Done from the coordinator's review of efffb7348: points 1 to 14 (who-holds names the missing houses from the store and the company by name; falls
"about the same" take no side; follow-ups each answered in a test; ETF line one answers the premium asked; sectors and money-mix charts; What
stands out; no-reason line; index "in line"; Regular plan line wherever held; cost note with its date; overlap in words; chart days), `page`
passed, the plan test (same document on every plan, open routes only), managers named where stored (Mirae sample) with "FinLit doesn't hold when
they took over", benchmark and risk level in the scope.

Tests at pause: tests/test_answer_fund.py, test_answer_doc, test_answer_gate, test_mf_spread, test_mf_overlap_keys: 203 passed. The full
answer/ask/mf-portfolio run (3,267 at efffb7348) was stopped by the pause and has not been re-run on this head.

Findings for the coordinator: AMFI's December TER file is newer than FinLit's (daily rows to 27 Dec; FinLit serves early-November costs; UTI
Nifty 50 0.25% -> 0.22%, Mirae 0.75% -> 0.76%, HDFC Mid Cap 0.74% -> 0.73%): the TER job is behind. NIFTYBEES' close is NSE's own (earlier
days differ from the NAV by -0.33% to +0.20%; 24 Dec matched by chance).

Next step:
1. Merge claude/answer-format f54d2c7ed ("fund" subject kind); answerfund then says subject "fund" by itself (SUBJECT reads the schema).
   tests/test_answer_gate.py there pins "no document" for a fund question: put this document in its place for Free, Gold and Platinum.
2. Run the full answer/ask/mf-portfolio suite with the database up (0 skipped), push once, send the coordinator the head; A14 redraws.
3. Then two funds compared (MFD-06), as the coordinator set it out: same category or not said first, returns side by side, falls, cost, overlap
   where both are held, never a winner; two samples of one category and one of two.
Wording PR #2853 (main): managers sentence done and tested; the tracking-error sentence is changed in code (pushed), its own assertion still to add.
