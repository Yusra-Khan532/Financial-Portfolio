"""FinLit's free-quota AI router (Global Desk Part 23, docs/WORLD.md). One way for every AI call of the desk to reach a model:

  providers.py   the provider kinds (address and key names fixed in code), the tasks, the reset clocks, the provider table (ai_providers, migration
                 185) and the Console's edit rules. Model ids are Console data only, never in code.
  quota.py       Redis counters per provider per provider-day, the minute caps, the 20% morning reserve, 429 rests and header-reported limits.
  clients.py     the HTTP call for each kind, and how a 429 or quota error is told apart from any other failure.
  validators.py  the checks every answer passes: JSON schema, entities only from the candidate list, numbers that match the given facts, the
                 expected direction, and the wording check (finlit.wording.problems).
  router.py      the router (order per task, the data rule, next provider on a quota error, one retry after a failed check, the facts-only floor)
                 and the card cache keyed by story version.
  canary.py      the daily canary (job ai-canary): a small fixed set through each enabled provider; a provider whose score drops is demoted.
  api.py         Console > AI quotas (administrators): calls used and left, the order per task, canary scores, the provider table editor (audited).
"""
