"""Statistical estimates of a company's revenue and profit, and the walk-forward test that measures them. Pure: no I/O, no database.

models.py         naive, drift (past CAGR), damped trend, Theta, seasonal naive, and their combination
prophet_model.py  an optional adapter for the Prophet curve-fitting library (quarters only); returns a reason when it is not installed
backtest.py       the walk-forward test: forecast from each past origin, compare with what was reported later
calibrate.py      80% ranges from the measured errors, and their coverage on later origins

See docs/forecast/TEST.md for the measured results.
"""
