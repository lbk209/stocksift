# Task 3 · Notebook and integration

The [technical analysis notebook](../../../example_technical_analysis.ipynb) uses the public summary, selection, diagnosis, review, and comparison APIs. It demonstrates the default evaluation, selected and rejected stocks, MA periods and roles, Setup-only evaluation, a fixed October 30 cohort, and YAML overrides with custom labels. The notebook has eight code cells with 59 lines of code. The repository copy is output-free.

## Verification

| Command | Result |
|---|---|
| `poetry run python -m unittest discover -s tests -v` | 34 tests passed, including all 10 Session 2 baseline scenarios and the Fundamental and chart fixtures. |
| `poetry run jupyter nbconvert --to notebook --execute example_technical_analysis.ipynb --ExecutePreprocessor.timeout=120 --output /tmp/stocksift-technical-session2.ipynb` | All eight cells executed using the supplied prices. Both chart outputs and the expected tables were verified. |
| `poetry build --output /tmp/stocksift-session2-dist` | Built the wheel and source archive. The wheel includes both YAML resources and the new technical modules. |
| `poetry check --lock` | Passed. |

The 34-test suite also passed with the wheel installed into a temporary target and that target on `PYTHONPATH`.

In the executed notebook, the latest request is December 3 and the latest completed week is November 27. The default counts include 36 Context passes, six Setup passes, one Triggered stock, eight Awaiting Trigger, and one blank Stage among 201 stocks. The review figures show selected ticker `011200` and failed Setup ticker `000080`. Both end on November 27 with 20- and five-week SMA traces. For `011200`, the saved chart events show Setup on November 13, latest Setup on November 20, and Trigger on November 27. The YAML example displays `Waiting for Recovery`, `Pullback Check`, and `Recent Peak Decline`, and its selection matches the evaluation with the same thresholds.
