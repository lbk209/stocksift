"""Regression fixtures captured against main before the shared refactoring."""

import hashlib
import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from stocksift import StockAssessment
from stocksift.charts import plot_price_chart
from stocksift.recipes import apply_selection

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "docs/technical_screening/shared_baseline.json"


def frame_digest(frame):
    csv = frame.to_csv(index=False, float_format="%.10g")
    return hashlib.sha256(csv.encode()).hexdigest()


def fundamental_snapshot():
    run = StockAssessment(
        price_csv="kospi200_prices_261203.csv",
        ratio_csv="kospi200_ratios_261203.csv",
        data_root=ROOT,
    )
    snapshot = {}
    for date in ("2026-06-30", "2026-11-27"):
        features = run.assess(as_of=date, print_msg=False)
        selected = apply_selection(features, show_count=False)
        example = features.loc[features.ticker == "005930"].dropna(axis=1)
        snapshot[date] = {
            "feature_rows": len(features),
            "feature_digest": frame_digest(features),
            "selection_digest": frame_digest(selected),
            "selected_tickers": selected.ticker.tolist(),
            "example_features": json.loads(example.to_json(orient="records"))[0],
        }
    return snapshot


def _trace_values(trace):
    values = {}
    for key in ("x", "y", "open", "high", "low", "close"):
        series = getattr(trace, key, None)
        if series is None:
            continue
        if key == "x":
            values[key] = [str(pd.Timestamp(x).date()) for x in series]
        else:
            values[key] = [
                round(float(x), 10) if x is not None and np.isfinite(x) else None
                for x in series
            ]
    return values


def chart_snapshot():
    dates = pd.bdate_range("2023-01-02", periods=196).delete([10, 36, 37, 85])
    i = np.arange(len(dates), dtype=float)
    close = 70 + i / 5 + 8 * np.sin(i / 5)
    wide = pd.DataFrame({"date": dates, "000001": close})
    wide.loc[60, "000001"] = np.nan
    ohlcv = pd.DataFrame(
        {"open": close - 1, "high": close + 3 + i % 3, "low": close - 2,
         "close": close, "volume": 100 + i % 9},
        index=pd.MultiIndex.from_arrays([dates, ["000001"] * len(i)]),
    )
    common = {"ma_windows": (3, 9), "bb_window": 7, "ichimoku_windows": (4, 8, 12),
              "ichimoku_displacement": 5, "rsi_window": 7, "atr_window": 7,
              "mfi_window": 7, "disparity_windows": (3, 9)}
    cases = {}
    for name, frame, extra, freq, period in (
        ("close_daily", wide, set(), "D", "3M"),
        ("close_weekly", wide, set(), "W", "ALL"),
        ("ohlcv_daily", ohlcv, {"mfi", "atr", "volume"}, "D", "3M"),
        ("ohlcv_weekly", ohlcv, {"mfi", "atr", "volume"}, "W", "ALL"),
    ):
        fig = plot_price_chart(
            frame, "000001", indicators={"ma", "bb", "ichimoku", "rsi", "disparity"} | extra,
            freq=freq, period=period, **common,
        )
        traces = [
            {"attributes": {key: value for key, value in trace.to_plotly_json().items()
                            if key not in {"x", "y", "open", "high", "low", "close"}},
             "values": _trace_values(trace)}
            for trace in fig.data
        ]
        layout = fig.layout.to_plotly_json()
        layout.pop("template", None)
        payload = json.dumps({"traces": traces, "layout": layout},
                             sort_keys=True, default=str)
        cases[name] = {
            "digest": hashlib.sha256(payload.encode()).hexdigest(),
            "trace_count": len(traces),
            "last_values": {
                trace["attributes"]["name"]: next(
                    ([x, y] for x, y in reversed(list(zip(trace["values"]["x"],
                                                         trace["values"]["y"])))
                     if y is not None),
                    None,
                )
                for trace in traces
                if "name" in trace["attributes"] and "y" in trace["values"]
                and trace["attributes"].get("hoverinfo") != "skip"
            },
        }
    return cases


class SharedRegressionTest(unittest.TestCase):
    def test_fundamental_features_and_selection(self):
        self.assertEqual(fundamental_snapshot(), json.loads(FIXTURE.read_text())["fundamental"])

    def test_chart_indicators_and_rendering(self):
        self.assertEqual(chart_snapshot(), json.loads(FIXTURE.read_text())["charts"])


class IchimokuAvailabilityTest(unittest.TestCase):
    def test_components_remain_at_their_observation_dates(self):
        from stocksift.indicators import ichimoku_components

        close = pd.Series([5, 7, 6, 10, 8, 12], index=pd.bdate_range("2026-04-01", periods=6))
        bars = pd.DataFrame({"high": close + 2, "low": close - 1, "close": close})
        at_date = ichimoku_components(bars.iloc[:4], windows=(2, 3, 4))
        with_later_prices = ichimoku_components(bars, windows=(2, 3, 4))
        pd.testing.assert_frame_equal(at_date, with_later_prices.loc[at_date.index])
        self.assertEqual(at_date.iloc[-1].to_dict(),
                         {"tenkan": 8.5, "kijun": 8.5, "senkou_a": 8.5, "senkou_b": 8.0})
