# Weekly data and MA Features

`TechnicalAssessment(price_csv=...)` loads wide daily closing prices independently of ratios. `features(as_of=..., trend_period=..., recovery_period=..., slope_lookback=..., rising_lookback=..., drawdown_lookback=...)` returns the date metadata and a raw DataFrame indexed by Friday week end and ticker. The Feature windows are calculated on demand.

A week ends on Friday. Data coverage through Friday is required. A market-wide Friday holiday is recognized once the next observed market date is present by the requested date. The week then uses its last observed session, which may be Thursday or earlier. This coverage convention works without an exchange calendar. An analysis on the holiday itself defers that week's bar. `week_end` is the calendar label and `data_date` records the actual session. At the stock level a missing close on the final market session leaves the week missing. An entirely missing week retains its place in the calendar.

Rolling averages, drawdown and the rising fraction require their full windows. The MA rate of change uses the two calendar-aligned endpoints. An unknown bar breaks the observable run above the recovery MA, and crossover requires successive known observations. Missing, nonfinite and nonpositive closes do not supply evidence. Calculations use the supplied closes as-is, including whatever price adjustment the source applied. Point-in-time replay assumes earlier input observations and the source's history consolidation have remained stable.

The [weekly Feature sample](weekly_features.csv) shows four eligible weeks for three supplied tickers. The latest request defaults to December 3, 2026, with Friday, November 27 as the effective date. For 005930 the last weekly close is 179,500, its 20-week SMA is 241,270, and its five-week SMA is 196,680.

`poetry run python -m unittest tests.test_technical_features -v` passed six tests, including hand-calculated values, the end-of-data cutoff, missing observations, and exact historical DataFrame equality after appending a future date and ticker.
