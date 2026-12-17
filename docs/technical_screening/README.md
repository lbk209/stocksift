# Technical screening

```python
import stocksift as ss

technical = ss.TechnicalAssessment(price_csv="kospi200_prices_261203.csv")
result = technical.evaluate(profile="uptrend_pullback_ma", as_of="2026-11-27")
summary = result.summary()
display(summary.steps, summary.stages)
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
| `config` | Effective Profile ID, implementation ID, Context, intent, parameters, roles, and labels |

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

### Summaries, diagnosis, and charts

`result.summary()` returns `steps` and `stages` DataFrames. A Step count groups
stocks by eligibility and outcome. A Stage count includes any blank Stage with
the configured Unknown display label. The evaluation's `through` identifies its scope.

```python
technical.diagnose(result, ticker="011200")
technical.diagnose(result, step="setup", outcome="fail", condition_outcome="fail")
technical.review(result, ticker="011200", period="6M").show()
technical.review(result, ticker=setup_failures["ticker"].iat[0]).show()
```

`diagnose()` accepts `pass`, `fail`, `unknown`, and `not_evaluated` for both
outcome filters. `outcome` applies to the Step and `condition_outcome` applies to
each Condition. Supply a ticker for all of its Steps or add `step` to restrict the
evidence. The chart returns a Plotly figure using saved prices, Indicators, and
episode events from the supplied evaluation. Use `3M`, `6M`, `1Y`, `3Y`, or `ALL`
for `period`. Missing closes remain visible as gaps in the price line.

### Change and compare settings

```python
modified = technical.evaluate(
    as_of="2026-11-27", overrides={"min_slope": 0.005, "max_drawdown": 0.20}
)
comparison = technical.compare(result, modified)
display(comparison.settings, comparison.stages, comparison.stocks)
partial = technical.evaluate(as_of="2026-11-27", through="setup")
settings = technical.profile_config()
settings["roles"]["trend_consistency"] = "supporting"
settings["labels"]["stages"]["awaiting_trigger"] = "Waiting for Recovery"
custom = technical.evaluate(profile=settings, as_of="2026-11-27")
```

`compare()` returns `steps` and `stages` with counts for each evaluation and a
delta computed as modified minus original. `stocks` lists tickers whose Stage
or membership changed. `settings` lists changed dates, scope, Profile fields,
parameters, and roles. Count rows match by stable IDs so custom labels remain
available for display.

## Profile configuration

The [packaged YAML catalog](../../src/stocksift/technical_profiles.yaml) has
`labels` for shared display names, `contexts` for reusable Context definitions,
and `profiles` for named configurations. Each entry in `profiles` identifies its
implementation and Context and defines its own parameters, roles, and labels.
Several Profile IDs can share the same implementation. The catalog comments
describe how each Uptrend Pullback parameter is measured and applied. Ratio
values are decimal fractions, and time windows count completed weeks.

Pass a named Profile, a YAML file path, or a Python mapping to `profile_config()`
or `evaluate()`. A custom mapping or file can supply only the fields it changes.
Use `base` to extend a specific named Profile and `id` to give that configuration
its own identifier. The default base is `uptrend_pullback_ma`. A supplied `id`
that matches a named Profile uses that Profile as its base unless `base` is set.
Use `yaml.safe_dump(technical.profile_config(...))` to export effective settings.
`overrides` applies named parameters after the YAML or mapping settings.
The implementation validates the effective parameter names, types, ranges, and
relationships before evaluation. For Uptrend Pullback, a missing Condition
threshold is a configuration error even if that Condition is disabled.

```yaml
base: uptrend_pullback_ma
id: longer_recovery
label: Longer Recovery MA
parameters:
  recovery_period: 6
roles:
  trend_consistency: supporting
labels:
  stages:
    awaiting_trigger: Waiting for Recovery
```

The existing flat `labels.profile` field also sets the Profile display name.
`technical.features()` provides the standalone weekly MA Features. Use
`result.features` to see the actual Feature history from an evaluation and its
effective parameters.

To add an implementation, register its module in `technical_profile.py` and
add a named entry to the catalog. The module declares supported `STEPS` and
`STAGES`, validates the effective settings and Context with `validate_config()`,
and implements `evaluate()` using the shared `TechnicalEvaluation` result.
Profiles can select individual measurements from [shared technical Features](../../src/stocksift/technical_features.py),
which build on the basic calculations in [Indicators](../../src/stocksift/indicators.py).
Implementations can attach `price_indicators`, a mapping from saved Feature
columns to chart labels. Tests can use the existing Profile registry tests as
examples.

## Data and review evidence

- The [Technical Analysis notebook](../../example_technical_analysis.ipynb) demonstrates the complete workflow. Run it from the repository root.
- Session 2 reports record [Profile generalization](session_2/task_1.md), [diagnosis and review](session_2/task_2.md), [notebook and integration](session_2/task_3.md), and [parameter validation and shared Features](session_2/task_4.md). The [Session 2 baseline](session_2/baseline.json) records the pre-refactor analytical results.
- Session 1 evidence covers the [shared data and chart refactoring](task_1.md), [weekly Feature calculations](task_2.md), [episode boundaries and sample results](task_3.md), and [notebook and packaging integration](task_4.md).
