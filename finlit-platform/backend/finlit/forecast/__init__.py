"""Statistical estimates of a company's revenue and profit, and the walk-forward test that measures them. Pure (no I/O, no database) except job.py and router.py.

models.py         naive, drift (past CAGR), damped trend, Theta, seasonal naive, and their combination
prophet_model.py  an optional adapter for the Prophet curve-fitting library (quarters only); returns a reason when it is not installed
backtest.py       the walk-forward test: forecast from each past origin, compare with what was reported later
calibrate.py      80% ranges from the measured errors, and their coverage on later origins
accuracy.py       the nightly accuracy test of the models the page shows: percentiles, the percentile pair, accuracy per horizon and size (Part 2)
job.py            the nightly job forecast-calibrate: reads the stored financials, runs accuracy.py, replaces forecast_calibration in one transaction
service.py        the response of GET /api/forecast/{symbol}: estimates, ranges and accuracy for one company, every blank with its reason (Part 3)
router.py         GET /api/forecast/{symbol} (Platinum, as the Outlook page); docs/forecast/API.md

See docs/forecast/TEST.md for the measured results.
"""
