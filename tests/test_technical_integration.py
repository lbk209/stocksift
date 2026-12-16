from importlib.resources import files
from pathlib import Path
import tempfile
import unittest

import pandas as pd

from stocksift import TechnicalAssessment
from stocksift.charts import plot_price_chart

ROOT = Path(__file__).resolve().parents[1]


class TechnicalIntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.technical = TechnicalAssessment(price_csv="kospi200_prices_261203.csv", data_root=ROOT)
        cls.result = cls.technical.evaluate(as_of="2026-11-27")

    def test_default_profile_and_latest_partial_week_agree(self):
        run = self.technical
        result = self.result
        latest = run.evaluate()
        self.assertTrue(files("stocksift").joinpath("technical_profiles.yaml").is_file())
        self.assertEqual(latest.requested_as_of, pd.Timestamp("2026-12-03"))
        self.assertEqual(latest.effective_data_date, pd.Timestamp("2026-11-27"))
        self.assertEqual(latest.week_end, result.week_end)
        for table in ("stocks", "steps", "conditions", "episodes", "features"):
            pd.testing.assert_frame_equal(getattr(result, table), getattr(latest, table))

        selected = run.select(result, stage="triggered")
        self.assertEqual(selected["ticker"].tolist(), ["011200"])
        self.assertEqual(len(run.select(result, stage="awaiting_trigger")), 8)
        self.assertTrue(run.select(result, stage="confirmed").empty)
        self.assertEqual(len(run.select(run.evaluate(as_of="2026-10-30"), stage="confirmed")), 1)
        row = selected.iloc[0]
        self.assertEqual(row.setup_date, pd.Timestamp("2026-11-13"))
        self.assertEqual(row.latest_setup_date, pd.Timestamp("2026-11-20"))
        self.assertEqual(row.trigger_date, pd.Timestamp("2026-11-27"))
        self.assertTrue(row.trigger_event)

    def test_existing_weekly_chart_can_review_screened_prices(self):
        for ticker in ("011200", "005930"):
            with self.subTest(ticker=ticker):
                review = self.result.features.xs(ticker, level="ticker")
                weekly = review[["close"]].rename(columns={"close": ticker}).reset_index()
                fig = plot_price_chart(
                    weekly, ticker, date_col="week_end", freq="W",
                    indicators=["ma"], ma_windows=(5, 20),
                )
                self.assertEqual(pd.Timestamp(fig.data[0].x[-1]), self.result.week_end)
                self.assertEqual(fig.data[0].y[-1], review.iloc[-1].close)
                self.assertAlmostEqual(fig.data[1].y[-1], review.iloc[-1].recovery_sma)
                self.assertAlmostEqual(fig.data[2].y[-1], review.iloc[-1].trend_sma)

    def test_optional_ticker_names_reach_stock_results(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "names.csv"
            path.write_text("종목코드,종목명\n11200,HMM\n", encoding="euc-kr")
            named = TechnicalAssessment(
                price_csv="kospi200_prices_261203.csv", ticker_name_csv=path, data_root=ROOT
            )
            selected = named.select(named.evaluate(as_of="2026-11-27"), stage="triggered")
            self.assertEqual(selected.iloc[0].ticker_name, "HMM")
