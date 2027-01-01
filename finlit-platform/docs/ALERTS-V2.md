# Alerts (task #958)

The new Alerts feature, built from the team's developer pack of 29 Dec 2026 ("FinLit Alerts", attached to workspace task #958). The pack itself is not in this
repository. Code: `backend/finlit/alerts2/`. Everything stands behind the switch `alerts_v2`, which is **off**.

## The switch

| State | What happens |
|---|---|
| Off (now) | The site looks and works as before, for administrators too. The new addresses answer 404. The new jobs end at once. |
| Off, with testers | The members in `alert_testers` see the new page and get the new alerts; nobody else does. |
| On | Everyone. `PUT /api/admin/features/alerts_v2 {"enabled": true}` |

To turn it off in one step: the same call with `false`. Today's page and engine then have every old alert again, as they were.

## Today's alerts

`alerts2/copyold.py`. An old alert is copied when one of the 32 ready-made alerts says exactly the same; the others stay in the old table, are checked by
today's engine and still show under "Alerts you added". The old table is only read. `python -m finlit.worker copy-alerts --dry-run` prints how many are read,
copied and skipped, with the reasons; without `--dry-run` it copies. It can run any number of times.

## Undo

`backend/finlit/alerts2/undo.sql`, by hand, after the switch is off and after a backup.

## Settings

`alerts2/options.py` lists every value the pack marks (setting) and every open decision, with the pack's starting value. A row of `alert_options` replaces one.
