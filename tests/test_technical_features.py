from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from stocksift import TechnicalAssessment
from stocksift.technical_features import (
    consecutive_above,
    crossover_above,
    drawdown,
    rate_of_change,
    relative_distance,
    rising_ratio,
)


class TechnicalFeaturesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def assessment(self, dates, **ticker_prices):
        data = pd.DataFrame({"date": dates, **ticker_prices})
        data.to_csv(self.root / "prices.csv", index=False)
        return TechnicalAssessment(price_csv="prices.csv", data_root=self.root)

    def test_ma_features_against_hand_calculation(self):
        dates = pd.date_range("2026-01-02", periods=7, freq="W-FRI")
        run = self.assessment(dates, **{"1": [10, 12, 14, 11, 12, 13, 13]})
        result = run.features(trend_period=3, recovery_period=2, slope_lookback=2,
                              rising_lookback=2, drawdown_lookback=4)
        rows = result.values.xs("000001", level="ticker")
        row = rows.loc[dates[4]]
        self.assertAlmostEqual(row.trend_sma, 37 / 3)
        self.assertAlmostEqual(row.recovery_sma, 11.5)
        self.assertAlmostEqual(row.ma_slope, (37 / 3) / 12 - 1)
        self.assertAlmostEqual(row.ma_rising_ratio, 0.5)
        self.assertAlmostEqual(row.drawdown, 1 - 12 / 14)
        self.assertAlmostEqual(row.ma_distance, 12 / (37 / 3) - 1)
        self.assertTrue(row.ma_cross_up)
        self.assertEqual(row.ma_above_periods, 1)
        self.assertEqual(rows.loc[dates[5], "ma_above_periods"], 2)
        self.assertEqual(rows.loc[dates[6], "ma_above_periods"], 0)
        self.assertAlmostEqual(rows.loc[dates[6], "ma_rising_ratio"], 0.5)
        self.assertFalse(rows.loc[dates[6], "ma_cross_up"])
        self.assertTrue(pd.isna(rows.loc[dates[1], "ma_cross_up"]))
        self.assertNotEqual(run.features(trend_period=2).values.loc[(dates[4], "000001"),
                                                                  "trend_sma"], row.trend_sma)

    def test_calendar_gap_and_missing_ticker_close_are_preserved(self):
        dates = ["2026-01-02", "2026-01-09", "2026-01-22", "2026-01-23", "2026-01-30"]
        run = self.assessment(dates, **{"1": [10, 12, 13, np.nan, 16],
                                        "2": [20, 21, 23, 24, 25]})
        table = run.features(trend_period=2, recovery_period=2).values
        self.assertTrue(pd.isna(table.loc[("2026-01-16", "000002"), "close"]))
        self.assertTrue(pd.isna(table.loc[("2026-01-23", "000001"), "close"]))
        self.assertEqual(table.loc[("2026-01-23", "000002"), "close"], 24)
        self.assertTrue(pd.isna(table.loc[("2026-01-30", "000001"), "ma_cross_up"]))
        self.assertTrue(pd.isna(table.loc[("2026-01-30", "000001"), "trend_sma"]))

    def test_completion_coverage_and_friday_holidays(self):
        run = self.assessment(["2026-01-02", "2026-01-08", "2026-01-12"],
                              **{"1": [10, 12, 14]})
        before = run.features(as_of="2026-01-09")
        self.assertEqual(before.week_end, pd.Timestamp("2026-01-02"))
        after = run.features(as_of="2026-01-12")
        self.assertEqual(after.week_end, pd.Timestamp("2026-01-09"))
        self.assertEqual(after.effective_data_date, pd.Timestamp("2026-01-08"))
        self.assertEqual(after.values.loc[("2026-01-09", "000001"), "close"], 12)
        self.assertEqual(after.values.loc[("2026-01-09", "000001"), "data_date"],
                         pd.Timestamp("2026-01-08"))

    def test_future_append_and_new_ticker_leave_history_intact(self):
        dates = pd.date_range("2026-01-02", periods=30, freq="W-FRI")
        original = self.assessment(dates, **{"1": range(10, 40)})
        extended = self.assessment(
            dates.append(pd.DatetimeIndex(["2026-07-31"])),
            **{"1": list(range(10, 40)) + [500], "2": [np.nan] * 30 + [25]})
        as_of = dates[-1] + pd.Timedelta(days=1)
        historical = original.features(as_of=as_of)
        from_extended = extended.features(as_of=as_of)
        self.assertEqual(historical.tickers, from_extended.tickers)
        pd.testing.assert_frame_equal(historical.values, from_extended.values)

    def test_empty_coverage_and_invalid_period(self):
        run = self.assessment(["2026-01-01"], **{"1": [10]})
        result = run.features()
        self.assertIsNone(result.week_end)
        self.assertEqual(result.tickers, ("000001",))
        self.assertTrue(result.values.empty)
        self.assertEqual(run.features(as_of="2025-12-20").tickers, ())
        with self.assertRaisesRegex(ValueError, "trend_period"):
            run.features(trend_period=True)

    def test_supplied_prices_end_during_an_incomplete_week(self):
        run = TechnicalAssessment(price_csv="kospi200_prices_261203.csv",
                                  data_root=Path(__file__).resolve().parents[1])
        result = run.features()
        self.assertEqual(result.requested_as_of, pd.Timestamp("2026-12-03"))
        self.assertEqual(result.effective_data_date, pd.Timestamp("2026-11-27"))
        self.assertEqual(result.week_end, result.effective_data_date)
        self.assertAlmostEqual(result.values.loc[("2026-11-27", "005930"), "trend_sma"],
                               result.values.xs("005930", level="ticker").close.tail(20).mean())


class SharedFeatureTest(unittest.TestCase):
    def test_individual_measurements_on_a_price_series_and_aligned_indicator(self):
        close = pd.Series([10.0, 12.0, 14.0, 11.0, 12.0])
        reference = pd.Series([10.0, 10.0, 12.0, 12.0, 12.0])
        pd.testing.assert_series_equal(rate_of_change(close, periods=2),
                                       pd.Series([np.nan, np.nan, 0.4, 11 / 12 - 1, 12 / 14 - 1]))
        pd.testing.assert_series_equal(rising_ratio(close, window=2),
                                       pd.Series([np.nan, np.nan, 1.0, 0.5, 0.5]))
        pd.testing.assert_series_equal(relative_distance(close, reference),
                                       pd.Series([0.0, 0.2, 14 / 12 - 1, 11 / 12 - 1, 0.0]))
        pd.testing.assert_series_equal(drawdown(close, window=3),
                                       pd.Series([np.nan, np.nan, 0.0, 1 - 11 / 14, 1 - 12 / 14]))

    def test_crossover_and_streak_distinguish_equal_prices_and_gaps(self):
        close = pd.Series([9, 10, 11, 12, None, 11, 12, 10, 11, 12], dtype="Float64")
        reference = pd.Series([10] * 8 + [None, 10], dtype="Float64")
        pd.testing.assert_series_equal(
            crossover_above(close, reference).astype("boolean"),
            pd.Series([None, False, True, False, None, None, False, False, None, None], dtype="boolean"),
        )
        pd.testing.assert_series_equal(
            consecutive_above(close, reference).astype("Int64"),
            pd.Series([0, 0, 1, 2, None, 1, 2, 0, None, 1], dtype="Int64"),
        )
