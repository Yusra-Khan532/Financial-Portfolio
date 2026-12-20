"""Task #831 (FinLit AI plan D10, "the AI comes to you"): a morning brief per member and alerts when a holding's measure breaks its own trend.

  build.py   what a member's brief holds, by code (no outside model): new filings and results of the companies they hold and follow, each with
             its figure and source link; the day's Indian policy releases; insider and SAST trades when that table exists; the trend breaks
  job.py     the weekday-morning `member-brief` job: one brief row and one bell item per member with something new, one bell item per trend break
  api.py     GET /api/me/brief (the member's own briefs; personal, never cached publicly)
Describes only; never advises.
"""
