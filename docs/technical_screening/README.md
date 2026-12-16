# Technical screening

```python
import stocksift as ss

technical = ss.TechnicalAssessment(price_csv="kospi200_prices_261203.csv")
result = technical.evaluate(profile="uptrend_pullback_ma", as_of="2026-11-27")
triggered = technical.select(result, stage="triggered")
setup_failures = technical.diagnose(result, step="setup", outcome="fail")
```

`TechnicalAssessment` accepts a single wide price CSV, a path pattern, or
a list of compatible CSVs. Use `data_root` for relative paths and
`ticker_name_csv` for an optional EUC-KR name file containing `종목코드` and
`종목명`. Prices are sufficient to evaluate the Profile.

## Inspect the evaluation

| Attribute | Contents |
|---|---|
| `requested_as_of` | Requested date, defaulting to the last price date in the input |
| `effective_data_date` | Latest observed session used in the completed-week data |
| `week_end` | Latest Friday week label evaluated |
| `stocks` | Stock-level Stage, current Setup match, valid pre-Trigger Setup, and event dates |
| `steps` | One row per stock and Step with eligibility and outcome |
| `conditions` | Raw Condition values, thresholds, roles, and outcomes at the last eligible week |
| `episodes` | Dates and ending evidence for each observable episode up to the cutoff |
| `features` | Weekly close and MA Feature history indexed by Friday and ticker |
| `config` | Effective parameters, roles, and labels |

A blank Stage indicates insufficient evidence or a partial scope. Use
`technical.select(result, step="setup")` for current qualifying Setups, or
`result.stocks["valid_setup_episode"]` for still-valid pre-Trigger episodes
established on current or earlier weeks. Follow an earlier cohort by joining
later `episodes` on both `ticker` and `setup_date`. Each table is a raw DataFrame
that can be styled or exported by the caller.

Use `stage_label` and `end_stage_label` for display in stocks and episodes.
Step and Condition tables include `step_label` and `outcome_label`.
Condition and diagnosis rows also include `condition_label` and `role_label`.
Diagnosis adds `step_outcome_label` for the aggregate Step outcome alongside
the individual Condition's `outcome_label`. Use `result.profile_label`,
`result.intent_label`, and `result.through_label` in captions and summaries.
Continue to pass identifiers such as `stage="awaiting_trigger"` or
`step="setup"` to the API and use their raw columns for joins and grouping.

## Change parameters or labels

```python
modified = technical.evaluate(
    as_of="2026-11-27", overrides={"min_slope": 0.005, "max_drawdown": 0.20}
)
partial = technical.evaluate(as_of="2026-11-27", through="setup")
settings = technical.profile_config()
settings["roles"]["trend_consistency"] = "supporting"
settings["labels"]["stages"]["awaiting_trigger"] = "Waiting for Recovery"
custom = technical.evaluate(profile=settings, as_of="2026-11-27")
```

Use `yaml.safe_dump(settings)` to save a YAML Profile and pass its path to
`evaluate(profile=...)`. YAML and Python mappings can specify only the fields
they intend to change. `overrides` accepts named parameters and takes
precedence over the Profile values. Ratio settings are decimal fractions. The
packaged YAML defines the shared weekly uptrend Context reference, initial
Profile settings, and display labels for the Profile, Steps, Stages, Conditions,
roles, outcomes and intents. Profile IDs on custom settings are descriptive.
The evaluation uses the MA Uptrend Pullback lifecycle.

## Data and review evidence

- [Task 1 report](task_1.md) and [baseline comparison data](shared_baseline.json) cover the shared data and chart refactoring.
- [Task 2 report](task_2.md) documents completed weeks, trading holidays, missing observations, and Feature calculations. See the [weekly Feature sample](weekly_features.csv).
- [Task 3 report](task_3.md) documents episode boundaries and shows the supplied-data [stock results](evaluations_2026-11-27.csv), [Step counts](step_counts_2026-11-27.csv), and [Condition diagnosis](diagnosis_2026-11-27.csv).
- The [Technical Analysis notebook](../../example_technical_analysis.ipynb) demonstrates the complete workflow. Run it from the repository root.
- [Task 4 report](task_4.md) records notebook execution, wheel checks and integration tests.
