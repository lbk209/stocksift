# Task 2 · Diagnosis, review, and comparison

`result.summary()` returns Step counts grouped by eligibility and outcome alongside Stage counts. A blank Stage remains a missing identifier and uses the configured Unknown display label. `diagnose()` accepts a ticker and a separate `condition_outcome` filter. The existing `outcome` filter still selects by the aggregate Step outcome, so a supporting Condition can pass within an unevaluated Step.

`technical.review(result, ticker)` returns a Plotly figure built with the chart package and the evaluation's saved closes and Indicators. It preserves gaps in the observation grid and uses episode dates and display labels from the supplied evaluation. The figure includes historical Setup, latest Setup, Trigger, Confirmation, and end events within the requested chart period when present.

`technical.compare(original, modified)` returns Step and Stage count tables with deltas, ticker Stage or population changes, and evaluation setting changes. Counts match on identifiers and use the modified labels where available.

## Review evidence

With the supplied prices through November 27, 2026, ticker `011200` shows Setup on November 13, latest Setup on November 20, and Trigger on November 27. Reviewing with `trend_period=18` uses the saved 18-week SMA. A failed Setup can be reviewed through the same API using a ticker returned by `diagnose(result, step="setup", outcome="fail")`.

With `min_slope=0.005` and `max_drawdown=0.20`, Awaiting Trigger increases from eight to nine and Confirmed increases from zero to one. A comparison through Setup retains the blank Stage count for all 201 stocks. The 34-test suite covers these workflows, missing closes and episode markers, empty evaluations, and preservation of the baseline tables and charts.

```sh
poetry run python -m unittest discover -s tests -p test_technical_review.py -v
poetry run python -m unittest discover -s tests -v
```
