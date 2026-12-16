# Uptrend Pullback MA Profile and evaluation

`evaluate()` resolves the named Profile, a YAML file, or a Python mapping. The resulting `config` contains the effective parameters, roles and labels. The same stock, Step, and Condition results feed `select()` and `diagnose()`.

A Context pass and Setup pass on the same week establish an episode. `current_setup_match` reflects this joint entry judgment now. `valid_setup_episode` describes a live pre-Trigger Setup within the requested scope. `trigger_event` is true or false when the required Trigger was evaluated on the current week. A blank value indicates a Trigger outside the comparison population, scope, or available evidence. Supporting conditions supply their own outcomes. Disabled conditions retain their configured thresholds and have no evaluated value or outcome.

The initial Setup week is excluded from Trigger eligibility. A subsequent crossover can Trigger through week four after the latest Setup. If a repeated Setup and an eligible crossover occur together, the Trigger takes precedence using the earlier Setup. Otherwise an eligible repeat refreshes the validity window. Once triggered, the episode keeps its Setup dates. Confirmation counts the Trigger week. A known interruption before required Confirmation invalidates the episode. Confirmation is checked on the Trigger week, so a one-week override can confirm immediately.

Reporting includes the Trigger week and the next four weeks by default. Once a window has elapsed, the next weekly bar records expiry before other rules. Within a live window, either required invalidation criterion terminates the episode before any Trigger, Confirmation, or refresh. Invalidation can veto a Setup on its first week. A terminal Stage is reported on its occurrence week. A new episode can begin on a later week, and `episodes` retains the earlier dates and the reason for termination.

A missing required observation that could change a live episode's state or refresh is recorded as insufficient evidence and ends its observable sequence. The stock remains indeterminate until a fresh qualifying Setup or the potential validity windows have elapsed. This protects against assuming that an unobserved crossover, invalidation or confirmation did or did not occur. Partial evaluation reports no full Stage. With every automatic Trigger condition removed from the required group, a valid Setup can still be reviewed with `select(result, step="setup")` or `valid_setup_episode`. Inclusive ratio comparisons use a decimal tolerance of 1e-12 for floating-point rounding.

## Supplied-data evidence

The [stock results](evaluations_2026-11-27.csv), [Step counts](step_counts_2026-11-27.csv), and [Condition diagnosis sample](diagnosis_2026-11-27.csv) compare the unchanged defaults with an override of `min_slope=0.005` and `max_drawdown=0.20`.

- Default settings produced 36 Context passes, six current Setup matches, eight Awaiting Trigger episodes and one Triggered episode among 201 stocks. Three tickers were eligible for a new Trigger on November 27. Ticker 011200 began its Setup on November 13, refreshed on November 20, and triggered on November 27.
- With the overrides, 39 stocks passed Context and seven matched Setup. Nine episodes were Awaiting Trigger, one Triggered and one Confirmed. The default profile on October 30 independently produced two Triggered episodes and one Confirmed episode.
- Ticker 0220W0 had insufficient history for the default Context thresholds on November 27. Its Stage is blank. There were no Confirmed episodes under the default Profile that week.

`poetry run python -m unittest discover -v` passed all 21 tests, including 12 Profile tests with deterministic weekly price sequences. Those tests cover competing events, entry and reporting boundaries, one active episode, the OR rule, missing data, configuration and role changes, empty selections, and historical replay.
