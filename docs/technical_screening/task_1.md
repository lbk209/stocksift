# Shared data and indicator refactoring

The baseline was captured from main at `8e7f265` using both supplied KOSPI 200 CSVs. [Baseline values and comparison digests](shared_baseline.json) include all fundamental Features and full selection results on June 30 and November 27, 2026. The file records the selected ticker order, example Features for 005930, and each chart indicator's last finite date and value.

The shared market-data module handles CSV resolution, overlap and consolidation checks, ticker normalization, and ticker-name loading. The fundamental assessment retains its existing price and ratio workflow. The indicator module contains SMA, Bollinger Bands, RSI, ATR, MFI, Disparity, and undisplaced Ichimoku components. Chart callers still distinguish close-derived ranges from actual bar highs and lows. The chart layer applies Ichimoku displacement, including the lagging close.

Run `poetry run python -m unittest tests.test_shared_regression -v`. Both original snapshot checks passed on main and after refactoring with the locked pandas and Plotly versions. The four chart cases compare every trace and the figure layout for synthetic daily and weekly close-only and OHLCV inputs. The additional Ichimoku check verifies that appending later bars leaves the undisplaced historical values unchanged.
