"""Global Desk Part 24 (docs/WORLD.md): heavy batch work runs off the server, on free machines (GitHub Actions first; Kaggle and an optional Oracle
helper on the same contract), and its results come back through one guarded upload route.

    contract.py   the signing rules both sides share (standard library only)
    betas.py      the first task's arithmetic, world betas of Indian companies (standard library only; the runner and the on-box fallback run it)
    factors.py    Part 14a's arithmetic, factor statistics of the 35 sectors and the 500 largest companies (D65-D68; standard library only)
    analogs.py    Part 14b's arithmetic, analogs and event studies of the 35 sectors (D85-D88; standard library only)
    client.py    what any runner calls: fetch the signed export, compute, post the signed results (standard library only)
    lint.py       fails any .github/workflows/offload-*.yml that could print rows (standard library only)
    tasks.py      the offload task registry: workflow, inputs export, results schema, atomic writer, deadline and fallback (server)
    analog_tasks.py  Part 14b's export (the Nifty 500 from the index store, the event rules and world_event_log), schema, snapshot writer (server)
    ledger.py    the run ledger (offload_runs): /api/jobs/status rows, freshness and alerts (server)
    dispatch.py   the offload-dispatch job (and the impact-stats job, weekday nights, for factor-betas and analog-stats): workflow_dispatch, deadlines, the on-box
                  reduced fallback (server)
    api.py        the signed export, the authenticated idempotent results route, and Console > Data health's Offloaded work (server)

The standard-library modules (contract, betas, factors, analogs, client, lint) import nothing from the server, so a runner needs only a checkout and Python: no pip install.
"""
