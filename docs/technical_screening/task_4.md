# Notebook and integration

The [Technical Analysis notebook](../../example_technical_analysis.ipynb) loads
the supplied prices, evaluates and diagnoses the default Profile, charts a
Triggered stock and a failed Setup, changes parameters and roles, evaluates
through Setup, follows a fixed cohort at a later date, and applies custom
YAML display labels. Its two charts use the evaluation's completed weeks and
SMA values. The original cutoff is November 27, 2026. The cohort comparison
links October 30 episodes by ticker and initial Setup date.

| Command | Outcome |
|---|---|
| `poetry run python -m unittest tests.test_technical_integration -v` | 3 passed. Checked the supplied-data result, existing chart API, and optional ticker names. |
| `poetry build --output /tmp/stocksift-technical-dist` | Built the source archive and wheel. Verified that the installed wheel includes both YAML resources. |
| `poetry run python -m unittest discover -v` | 24 passed against the built wheel installed into a temporary target, with that target on `PYTHONPATH`. |
| `poetry run jupyter nbconvert --to notebook --execute example_technical_analysis.ipynb --output /tmp/stocksift-technical-executed.ipynb` | Executed all 8 code cells. Both Plotly outputs ended on November 27, 2026. |
| `poetry check --lock` | Passed. |

The notebook source is kept output-free for reruns. Its charts display
ticker 011200 with its episode dates and ticker 000080 as a failed Setup.
The [guide](README.md) documents the public API and links the review data and
test evidence from the preceding tasks.
