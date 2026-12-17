# Task 4 · Parameter validation and shared Features

The task started from the remote Session 2 commit `ac4a9f0`. Uptrend Pullback now checks its required Feature windows, episode periods, and Condition thresholds before evaluation. It reports missing and unknown names together, so changing `min_slope` to `mim_slope` identifies both problems. The implementation derives required thresholds from its Condition definitions and looks up each configured bound directly. Existing type, range, and relationship checks apply to the effective configuration after overrides.

The shared [Feature module](../../../src/stocksift/technical_features.py) provides rate of change, rising ratio, relative distance, drawdown, upward crossover, and consecutive observations above a reference. Each measurement accepts an ordered Series or DataFrame. The weekly MA entry point assembles the existing Feature table from those measurements and the SMA Indicator. Uptrend Pullback selects the Feature windows and owns the Conditions, roles, and episode progression.

## Verification

- All 43 tests passed. The nine new tests cover malformed named YAML entries, validation before calculation, override precedence and threshold evidence, and individual Feature calculations with gaps. The test-only implementation also uses a shared Feature directly.
- All 10 [Session 2 baseline cases](baseline.json) matched, including Feature values, Steps, Conditions, Stages, episodes, selection, and diagnosis. The existing Fundamental and chart snapshots passed.
- All eight notebook code cells executed. Their output payloads matched the run at `ac4a9f0`, including the selected and rejected stock charts, episode markers, comparison tables, and custom labels.

Run from the repository root.

```sh
poetry run python -m unittest discover -s tests -v
poetry run jupyter nbconvert --to notebook --execute example_technical_analysis.ipynb \
  --ExecutePreprocessor.timeout=120 --output /tmp/stocksift-technical-session2-task4.ipynb
```

To reproduce the notebook comparison, execute the notebook at `ac4a9f0` into a separate file and compare the code cells' `outputs` lists. Notebook execution metadata contains run-specific timestamps.
