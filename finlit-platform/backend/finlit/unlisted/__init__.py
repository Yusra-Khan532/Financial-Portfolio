"""Unlisted companies and their reported figures (FinLit AI plan A12b, task #791, part of #790; the owner, 18 Dec 2026: "In the deep documents
there should be also unlisted companies, not only listed companies").

  register.json    the editor's register: the unlisted companies the readers may write figures for, and the names each source family uses for them
  store.py         the tables (migration 292): companies, figures (refused without link, quote, period, value and unit), document flags, families
  readers/         one rule-based reader per free official source family (no outside AI model: Track F; zero budget): AMFI, TRAI
                   (task #791), the General Insurance Council and FADA (task #797), SEBI's draft offer documents (task #801)
  files.py         the checked per-industry files (docs/learn-deep/unlisted/<doc_id>.json, the A3 session's) loaded like a reader
  job.py           the `unlisted` night job: each family read on its own publication rhythm, each step on its own

Rules: describe, never advise; a figure is a reported figure with its period and source, never estimated and never live; an unlisted company never
gets a market value, P/E, P/B or return (it has no price); no member data. docs/finlit-ai/UNLISTED.md has the families and what each one measured.
"""
