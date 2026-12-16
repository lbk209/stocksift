# stocksift — Technical Analysis Concept Reference

## Purpose and scope

This is a reference for the concepts and terminology used in stocksift's technical screening. It is intended for both users interpreting analysis results and developers implementing or extending the analysis.

Technical screening identifies stocks whose price movements satisfy a defined technical state. A selected stock is a candidate for further investigation, not an instruction to trade. Actual execution, position sizing, portfolio management, and investment-performance evaluation are separate activities.

The definitions below establish a common vocabulary. They do not prescribe a software architecture, a complete user guide, or the numerical settings of an individual Profile. The examples illustrate possible interpretations, not universally accepted rules or proven trading strategies. Not every concept listed is necessarily implemented in the current version.

## Contents

- [1. Technical states and analysis methods](#1-technical-states-and-analysis-methods)
- [2. Analytical components](#2-analytical-components)
- [3. Analytical steps](#3-analytical-steps)
- [4. Progression states (Stage)](#4-progression-states-stage)
- [5. Condition roles and evaluation outcomes](#5-condition-roles-and-evaluation-outcomes)
- [6. Analysis intent](#6-analysis-intent)
- [7. Time and data concepts](#7-time-and-data-concepts)
- [8. Common technical measurements](#8-common-technical-measurements)
- [9. Price structure and chart patterns](#9-price-structure-and-chart-patterns)
- [10. Uptrend Pullback: worked conceptual example](#10-uptrend-pullback-worked-conceptual-example)
- [11. Selection and diagnosis terminology](#11-selection-and-diagnosis-terminology)
- [12. Identifiers, labels, and user settings](#12-identifiers-labels-and-user-settings)

## 1. Technical states and analysis methods

A **technical state** is a recognizable condition or development in a stock's price behavior. It may describe the current price structure, a trend, or a sequence of events. States can overlap, especially across different analytical time frames.

| Technical state | Meaning |
|---|---|
| Uptrend | An established tendency toward rising prices, measured using a specified trend definition and time frame. |
| Downtrend | An established tendency toward falling prices. |
| Consolidation | A period of sideways movement or price-range compression without a clearly established directional trend. |
| Uptrend Pullback | A temporary adverse price movement within an existing uptrend; a subsequent recovery may indicate continuation. |
| Downtrend Rally | A temporary upward movement within an existing downtrend; it may or may not develop into an upward reversal. |
| Bullish Reversal | A transition from an earlier bearish price structure toward a bullish one. |
| Bearish Reversal | A transition from an earlier bullish price structure toward a bearish one. |
| Bullish Breakout | An upward move beyond a defined resistance level, range, or pattern boundary. |
| Bearish Breakdown | A downward move beyond a defined support level, range, or pattern boundary. |
| Uptrend Overextension | A substantially extended price movement relative to a chosen trend or volatility reference while the broader uptrend remains intact. It is not, by itself, a reversal. |
| Momentum Weakening | A loss of strength or persistence in the current directional price movement. It may occur without an immediate change in the primary trend. |

The following terms describe broad analytical approaches rather than specific technical states.

| Approach | Meaning |
|---|---|
| Trend Following | Identifying and participating in an established directional trend. |
| Trend Continuation | Looking for the resumption or persistence of an existing trend. |
| Pullback Analysis | Identifying a correction against the prevailing trend and, optionally, its subsequent recovery. |
| Reversal Analysis | Identifying a possible transition from one directional trend to another. |
| Breakout Analysis | Identifying price movement through a relevant boundary, such as a resistance level. |
| Price Action / Price Structure | Evaluating price movement, swings, levels, channels, and formations directly, rather than relying exclusively on derived indicators. |

An uptrend does not guarantee that prices will continue to rise, and a pullback cannot be known in advance to be merely temporary. These terms describe technical evidence under a stated definition.

## 2. Analytical components

| Concept | Meaning | Example |
|---|---|---|
| Indicator | A measurement or series derived from market data. | Simple moving average (SMA), RSI, Bollinger Bands. |
| Feature | A measurable characteristic or identifiable event derived from price data, indicators, or price structure. | Rate of change of an SMA, distance from an SMA, upward crossover. |
| Condition | A criterion applied to a Feature to determine whether it satisfies a particular requirement. | SMA rate of change is greater than or equal to a specified threshold. |
| Context | Background conditions that give the subsequent technical observation its meaning. | An existing weekly uptrend. |
| Profile | A named definition of a technical state or pattern, including its relevant conditions and any required temporal relationships. | Uptrend Pullback MA. |
| Parameter | A configurable value used in a calculation or evaluation. | MA period, lookback, threshold, validity period. |
| Threshold | A Parameter defining a comparison boundary used by a Condition. | Minimum MA rate of change, maximum pullback depth. |

An Indicator can support multiple Features. The same Feature can be used by different Conditions, and the same Context can be relevant to multiple Profiles.

For example, an MA can be used to measure its direction, consistency of ascent, price distance from the MA, and crossover events. The MA itself does not specify whether any of these measurements is favorable or unfavorable.

A Feature is a measurement or event; a Condition interprets that measurement. A Profile establishes how the relevant evidence relates to the technical state being identified. A single Feature does not carry a universal buy threshold, sell threshold, or importance ranking.

A long-term or primary trend and a shorter-term movement can be represented separately. Context often describes the broader trend, while Setup and Trigger describe a shorter-term development within it. However, the terms Context, Setup, and Trigger do not intrinsically require particular time frames.

## 3. Analytical steps

A **Step** is a component of an analytical method. Steps describe the questions that need to be answered; they are not necessarily mutually exclusive current states.

| Step ID | Default label | Meaning | Example |
|---|---|---|---|
| `context` | Context | Establishes the background within which a potential pattern is interpreted. | The medium-term MA is rising. |
| `setup` | Setup | Recognizes the formation of conditions worth monitoring. | Price has corrected toward the trend reference. |
| `trigger` | Trigger | Identifies a specified event indicating that the expected development has begun. | Price crosses above a shorter-term MA following a valid Setup. |
| `confirmation` | Confirmation | Provides further evidence that the triggered movement persists or meets a follow-up criterion. | Price remains above the shorter-term MA for a specified period. |
| `invalidation` | Invalidation | Detects evidence that the original technical interpretation is no longer valid. | Price breaks a defined support level or the broader trend deteriorates. |

Key distinctions:

- A Setup can be a meaningful selection target before any Trigger occurs.
- A Condition can be true at a given time without a distinct new event occurring at that time.
- Trigger is an analytical event, not necessarily an instruction to execute a trade.
- Confirmation adds evidence but does not guarantee success. Waiting for Confirmation can delay recognition of the movement.
- Invalidation negates the original analytical premise; it does not automatically establish the opposite premise.
- Not every Profile needs every Step. Some describe a current state without requiring a Trigger or Confirmation.
- The Context required when a pattern begins need not remain unchanged throughout its subsequent development. For example, a reversal may begin in a downtrend but succeed by departing from that downtrend.

## 4. Progression states (Stage)

A **Stage** describes the progression of a particular technical episode, as opposed to the analytical Step being examined.

The following six states are used by the Uptrend Pullback progression model. They are not a mandatory universal lifecycle for every Profile.

| Stage ID | Default label | Meaning |
|---|---|---|
| `inactive` | Inactive | There is sufficient information to evaluate the Profile, but no currently reportable qualifying episode exists. |
| `awaiting_trigger` | Awaiting Trigger | A valid Setup episode has begun, and the evaluated Trigger has not yet occurred within that episode. |
| `triggered` | Triggered | A valid Trigger event has occurred after Setup, and Confirmation has not yet been established. |
| `confirmed` | Confirmed | The defined post-Trigger Confirmation criterion has been satisfied. |
| `invalidated` | Invalidated | An active episode has been terminated by a specified invalidation criterion or failure rule. |
| `expired` | Expired | An episode's defined validity or reporting period has ended without continued eligibility. Expiry does not itself imply technical failure. |

The normal progression for a successful Uptrend Pullback episode is:

```text
Inactive -> Awaiting Trigger -> Triggered -> Confirmed
```

An eligible episode may instead become Invalidated or Expired according to its applicable rules. Terminal states refer to a previously established episode and need not remain reportable indefinitely. A new qualifying Setup may establish a later, separate episode.

### Setup versus Awaiting Trigger

**Setup** denotes the satisfaction of setup criteria or the event in which that satisfaction establishes an episode. **Awaiting Trigger** denotes the resulting temporal state after a valid Setup, while an evaluated Trigger has not occurred.

They are not two consecutive stages. A stock can remain in Awaiting Trigger after its current setup criteria cease to hold, provided the earlier Setup is still valid.

### Current conditions versus event history

- Current Setup match: whether the relevant setup criteria are met now.
- Valid Setup episode: whether an earlier qualifying Setup remains eligible under its time and invalidation rules.
- Trigger event: whether a new qualifying event occurs at a particular date.
- Triggered stage: whether an episode remains in its triggered state at the evaluation date, even when no new Trigger occurs that day.

The requested evaluation date and the occurrence dates of the Setup, Trigger, and Confirmation may differ.

**Inactive is not the same as unevaluable.** Missing data or insufficient history may prevent determining a Stage at all. Similarly, a Trigger that was not evaluated is not a failed Trigger and must not be presented as one. A Setup-only analysis does not establish the full progression state.

## 5. Condition roles and evaluation outcomes

### 5.1 Condition role

| Role ID | Default label | Meaning |
|---|---|---|
| `required` | Required | Participates in the definition of the analytical criterion. The applicable combination of required conditions determines whether the criterion is met. |
| `supporting` | Supporting | Provides additional evidence for inspection but does not independently exclude a stock or establish a mandatory state transition. |
| `disabled` | Disabled | Is not used or evaluated for the relevant judgment. |

The role belongs to a Condition in its analytical context, not permanently to a Feature or Indicator. A momentum measurement may be required in one Profile and supporting in another.

For example, a price recovery condition may establish the Trigger, while an RSI recovery condition provides supporting evidence. Moving all Trigger-defining requirements to Supporting does not create a valid automatic Trigger; the user may instead choose to evaluate only through Setup.

Required is not synonymous with a global AND operation across every Step. The meaning depends on the applicable condition group. For example, either of two invalidation conditions may be sufficient to terminate an episode.

### 5.2 Evaluation outcome

| Outcome ID | Default label | Meaning |
|---|---|---|
| `pass` | Pass | Sufficient evidence shows that the criterion is met. |
| `fail` | Fail | Sufficient evidence shows that the criterion is not met. |
| `unknown` | Unknown | The criterion cannot be determined from the available information. |
| `not_evaluated` | Not Evaluated | The criterion was outside the requested evaluation scope, disabled, or not reached under the applicable episode rules. |

These are outcomes of a particular Condition or Step, not the Stage of the entire Profile. A positive outcome on an Invalidation condition means that the invalidation criterion is met; it is not evidence in favor of continued selection.

A Follow-up Trigger may be absent because an episode is still waiting, not because a price-based criterion evaluated on every subsequent date has definitively failed. The relevant comparison population, date, and episode must be clear when interpreting outcomes.

## 6. Analysis intent

| Intent ID | Default label | Meaning |
|---|---|---|
| `buy` | Buy | The identified state is of interest for potential entry or increased exposure. |
| `sell` | Sell | The identified state is of interest for potential exit or reduced exposure. |
| `neutral` | Neutral | The state is identified without assigning an entry or exit direction. |

Intent categorizes the analytical purpose. It is not an order, recommendation, position, or prediction of investment performance.

For example, Uptrend Pullback and Uptrend Overextension may share a common uptrend Context but be relevant to different analytical intents. An overextension can occur without an earlier identified pullback. Neither Profile is inherently a required predecessor of the other.

Three distinct reasons for reviewing a potential exit are failure of a previous recovery, substantial extension away from a trend reference, and deterioration of the underlying trend. These are not equivalent technical states. In particular, overextension or an overbought indicator reading alone does not establish that a price decline has started.

## 7. Time and data concepts

| Concept | Meaning |
|---|---|
| Requested as-of date | The reference date specified for an analysis. No evidence unavailable at that date may contribute to the judgment. |
| Effective data date | The actual latest eligible market observation or completed bar used at the requested as-of date. |
| Frequency / time frame | The sampling interval of a market-data or analytical series. Daily (D) and weekly (W) are examples. |
| Bar | One observation or aggregate for a trading interval. Where available, a bar has open, high, low, close, and volume. |
| Completed bar | A bar whose interval has ended under the applicable trading calendar or documented completion convention. A partial current week is not a completed weekly bar. |
| Lookback | The historical window used to compute a measurement or condition. |
| Warm-up / sufficient history | The prior observations required before a measurement can be determined reliably under its defined calculation. |
| Event date | The date on which a qualifying Setup, Trigger, Confirmation, Invalidation, or other event occurs. |
| Recognition / availability date | The earliest date at which an event or pattern can actually be identified with information available at that time. It may be later than its apparent occurrence date. |
| Episode | One identifiable instance of a technical pattern for a stock and Profile, with a beginning and subsequent developments. |
| Validity period | The specified interval during which an episode or event remains eligible for follow-up evaluation. |
| Reporting period | The interval during which an already triggered, confirmed, or terminated episode is still relevant to current screening. |
| Cohort | A fixed group of stocks or episodes selected at one date and examined at later dates without silently substituting a different group. |
| Universe | The set of stocks supplied for an analysis. A present-day index membership list applied retrospectively is not necessarily the historical membership at each date. |

### Price basis and missing information

Close-only data, price bars with actual OHLC values, and volume data provide different information. The maximum of daily or weekly closes is not an intraday high. A Feature defined on close must not silently be reinterpreted as one defined on high or low. Adjusted and unadjusted price histories also have different meanings.

Calendar periods and numbers of observed bars are not interchangeable when observations are missing. The treatment of market holidays, missing bars, and partial bars matters for interpreting a period-based Indicator or Feature.

No look-ahead means that a past evaluation cannot depend on later prices, measurements, completed bars, or pattern confirmations. Retrospective visualization may show what happened subsequently, but that information was not available at the original decision date.

## 8. Common technical measurements

Indicators describe different aspects of price behavior and are not automatically independent sources of evidence.

| Indicator group | Examples | What it describes |
|---|---|---|
| Trend | SMA, Ichimoku | Direction, persistence, and relationships to trend references. |
| Momentum | RSI | Strength and changes in directional price movement. |
| Volatility | Bollinger Bands, ATR | Variability, range, contraction, and expansion. |
| Volume / money flow | Volume, MFI | Trading participation or volume-weighted directional activity. |
| Price distance | Disparity | Distance from a specified price reference. |

An overbought or oversold reading is a measurement under a chosen definition, not an automatic reversal or trade signal.

### MA-based Features

Let C(t) be the close of an eligible bar at time t and M_n(t) the simple moving average of closing prices over n bars. The named features below express measurements, not selection thresholds. Let k denote a specified lookback.

| Feature | Meaning and calculation |
|---|---|
| Simple moving average (SMA) | Arithmetic mean of the n closing prices in the defined rolling window, including the current bar. |
| MA rate of change (`ma_slope`) | M_n(t) / M_n(t-k) - 1. This is relative change over the window, not the slope of a fitted regression line. |
| MA rising ratio (`ma_rising_ratio`) | Fraction of the last k consecutive MA differences that are strictly positive. This describes consistency rather than magnitude. |
| Current close drawdown (`drawdown`) | 1 - C(t) / maximum of closes in the defined rolling window, including the current close. A positive fraction represents a decline. |
| Signed MA distance (`ma_distance`) | C(t) / M_n(t) - 1. Positive above the MA, zero at the MA, negative below it. |
| Upward crossover (`ma_cross_up`) | A new event when C(t-1) <= M_n(t-1) and C(t) > M_n(t), using successive eligible bars. |
| Downward crossover | A new event when C(t-1) >= M_n(t-1) and C(t) < M_n(t). |
| Consecutive bars above MA (`ma_above_periods`) | Number of consecutive eligible closes strictly above the MA, ending at the evaluation bar. |

A current drawdown is not the same as the maximum peak-to-trough drawdown observed anywhere within a historical interval. Signed MA distance also differs from a disparity index expressed as price / MA x 100, which has 100 rather than zero as the reference value.

Ratios may be expressed as decimal fractions internally and formatted as percentages for display. The units used for measurements and thresholds must agree. The periods and numerical thresholds are specified in each Profile's settings, not in this reference.

### Supporting evidence and relative comparison

Stocks satisfying the same technical state may differ in slope magnitude, correction depth, proximity to a reference level, or momentum. Comparing those measurements can be useful without converting them into a composite score. Greater measured trend strength does not establish greater future investment returns.

Supporting evidence describes additional observations. It does not imply a calibrated probability of success, and indicators derived from the same prices may be correlated.

## 9. Price structure and chart patterns

These terms are useful for future analytical methods that examine price movements themselves rather than only derived Indicators.

| Concept | Meaning |
|---|---|
| Swing High / Swing Low | A local peak or trough identified by a defined significance or neighborhood criterion. |
| Higher High / Higher Low | Successive identified peaks or troughs that are higher than their relevant predecessors. |
| Lower High / Lower Low | Successive identified peaks or troughs that are lower than their relevant predecessors. |
| Support / Resistance | A price level or zone at which declines or advances have previously encountered resistance to further movement, as defined by the method. |
| Trendline | A line fitted or drawn using relevant price swings to describe directional structure. |
| Price Channel | A price structure bounded by two defined trend or range lines. |
| Flag / Pennant | A relatively short consolidation or correction following a directional movement, often examined for a continuation breakout. |
| Wedge | A formation bounded by converging, generally similarly directed trendlines. The subsequent break direction matters. |
| Head and Shoulders | A formation involving three principal peaks, with a higher middle peak and a reference neckline; a downside neckline break can form part of a bearish reversal definition. The inverse formation reverses the geometry. |
| Candlestick pattern | A formation defined by the relationship of one or more bars' open, high, low, and close values. |

Pattern descriptions are qualitative unless the method defines precise swing, geometry, tolerance, and recognition rules. A swing inferred only after later price movements cannot be treated as information known on its original date.

## 10. Uptrend Pullback: worked conceptual example

An Uptrend Pullback describes a correction against an existing upward trend, optionally followed by evidence of recovery. It is distinct from an upward reversal coming out of an established downtrend.

Consider a hypothetical MA-based weekly method.

| Observation time | Context | Current Setup | New Trigger | Stage |
|---|---|---|---|---|
| T0 | Uptrend present | No | No | Inactive |
| T1 | Uptrend present | Yes: price has corrected near the trend MA | No | Awaiting Trigger |
| T2 | Uptrend present | No: price has moved away from the setup range | No | Awaiting Trigger, if the Setup remains valid |
| T3 | Original premise remains valid | No | Yes: price crosses above the recovery MA | Triggered |
| T4 | Original premise remains valid | Not required | No new event | Confirmed, if follow-up criteria are met |

At T3, the current Setup condition is not satisfied. Nevertheless, an earlier valid Setup followed by the later Trigger can establish a qualifying recovery. Requiring every criterion to be simultaneously true on T3 would miss this sequence.

If a specified invalidation occurs before T3, or the Setup expires before a Trigger occurs, the episode is no longer eligible. Confirmation is a distinct follow-up judgment, not a repetition of the Trigger event.

If the automatic Trigger definition is not satisfactory, the user may stop evaluation at Setup, inspect qualifying stocks, and assess the recovery manually. The unevaluated Trigger must not be confused with an evaluated Trigger that has not yet occurred.

Numerical MA periods, correction thresholds, validity periods, and specific transition rules depend on the Profile definition. This example intentionally does not set those values.

## 11. Selection and diagnosis terminology

| Concept | Meaning |
|---|---|
| Evaluation | Determination of Feature values, Condition outcomes, and any applicable Profile state or episode history for the requested scope. |
| Selection | Identification of the subset of evaluated stocks that satisfies the requested analytical criterion or Stage. |
| Diagnosis | Examination of the evidence behind evaluation and selection, including reasons for inclusion, exclusion, or inability to evaluate. |
| Partial evaluation | Deliberate restriction of analysis to a chosen Step, without treating unexamined downstream criteria as failed conditions. |
| Current match | Satisfaction of a criterion at the evaluation date. |
| Historical event | A qualifying occurrence at an earlier date. |
| Near miss | A stock that fails a specified criterion by a relatively small margin under a stated comparison; it is not a universal numerical category. |
| Empty selection | A valid evaluation resulting in no qualifying stocks. It is not inherently an implementation error. |

One analytical judgment can support both routine selection and more detailed diagnosis. Diagnosis should distinguish current measurements, relevant historical events, actual failures, and cases with inadequate information. A stage-by-stage count is meaningful only when the population and dates associated with each count are understood.

For example, Context and Setup may be inspected on a chosen date, while a later Trigger is identified by following the same valid episodes through their observation period. A single-date sequential filter and a fixed-cohort follow-up answer different questions.

**Calculation validation** checks whether measurements and state rules have been applied correctly. **Technical-state validation** checks whether those rules identify the intended kind of price behavior. **Investment-performance evaluation** asks whether a subsequent trading strategy would be useful. These three tasks must not be conflated.

## 12. Identifiers, labels, and user settings

A stable identifier is the value used to refer to a concept, such as `awaiting_trigger`. A display label is its user-facing name, such as "Awaiting Trigger." Editing a display label—for example, to "Waiting for Recovery"—does not change the meaning of the identifier or the underlying analytical logic.

The tables in this reference provide the agreed vocabulary and default English labels. Display names can be managed through YAML. Adding a new meaningful Step or Stage is different from renaming an existing display label: it may require new analytical logic, transition rules, and tests, rather than a YAML entry alone.

A calculation Parameter, decision threshold, condition role, or validity period changes an analytical definition or evaluation. A label change changes presentation only. Effective settings should be distinguished from defaults when interpreting or comparing analysis results.

Profile-specific settings and the currently implemented public API are authoritative for the exact quantitative behavior. This reference is intended to retain its usefulness as those implementation details evolve.
