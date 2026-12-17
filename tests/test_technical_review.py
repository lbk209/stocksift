import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from stocksift import TechnicalAssessment

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-11-27"


class TechnicalReviewTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.technical = TechnicalAssessment(price_csv=ROOT / "kospi200_prices_261203.csv")
        cls.original = cls.technical.evaluate(as_of=DATE)

    def test_summary_keeps_step_eligibility_and_blank_stages(self):
        result = self.original
        summary = result.summary()
        totals = summary.steps.groupby("step").stocks.sum()
        self.assertTrue(totals.eq(len(result.stocks)).all())
        self.assertEqual(summary.steps.query("step == 'setup' and outcome == 'pass'").stocks.item(), 6)
        self.assertEqual(summary.steps.query("step == 'trigger' and eligible").stocks.sum(), 3)
        self.assertEqual(summary.stages.query("stage == 'triggered'").stocks.item(), 1)
        blank = summary.stages[summary.stages.stage.isna()].iloc[0]
        self.assertEqual((blank.stocks, blank.stage_label), (result.stocks.stage.isna().sum(), "Unknown"))
        empty = self.technical.evaluate(as_of="2020-01-01").summary()
        self.assertTrue(empty.steps.empty and empty.stages.empty)

    def test_diagnose_filters_step_and_condition_outcomes_independently(self):
        settings = {"roles": {"recovery_crossover": "supporting", "trend_break": "disabled"}}
        result = self.technical.evaluate(profile=settings, as_of=DATE)
        supporting = self.technical.diagnose(result, ticker=11200, step="trigger",
                                             outcome="not_evaluated", condition_outcome="pass")
        self.assertEqual(supporting.condition.tolist(), ["recovery_crossover"])
        self.assertEqual(supporting.step_outcome.tolist(), ["not_evaluated"])
        disabled = self.technical.diagnose(result, ticker="011200", condition_outcome="not_evaluated")
        self.assertIn("trend_break", disabled.condition.tolist())
        unknown = self.technical.diagnose(result, ticker="0220W0", condition_outcome="unknown")
        self.assertIn("trend_slope", unknown.condition.tolist())
        failed = self.technical.diagnose(result, step="setup", condition_outcome="fail")
        self.assertFalse(failed.empty)
        self.assertTrue(failed.outcome.eq("fail").all())
        self.assertTrue(self.technical.diagnose(result, ticker="999999").empty)
        with self.assertRaisesRegex(ValueError, "unknown Condition outcome"):
            self.technical.diagnose(result, condition_outcome="skipped")

    def test_reviews_use_saved_indicators_dates_and_events(self):
        settings = {"labels": {"steps": {"setup": "Pullback Check"}}}
        modified = self.technical.evaluate(profile=settings, as_of=DATE, overrides={"trend_period": 18})
        failures = self.technical.diagnose(modified, step="setup", outcome="fail")
        examples = ["011200", failures.ticker.iloc[0]]
        saved = {name: getattr(modified, name).copy(deep=True)
                 for name in ("stocks", "steps", "conditions", "episodes", "features")}
        for ticker in examples:
            with self.subTest(ticker=ticker):
                chart = self.technical.review(modified, ticker, period="ALL")
                history = modified.features.xs(ticker, level="ticker")
                self.assertEqual(pd.Timestamp(chart.data[0].x[-1]), modified.week_end)
                np.testing.assert_equal(chart.data[0].y, history.close.to_numpy())
                np.testing.assert_equal(chart.data[1].y, history.trend_sma.to_numpy())
                np.testing.assert_equal(chart.data[2].y, history.recovery_sma.to_numpy())
                self.assertEqual(chart.data[1].name, "Trend SMA 18")
        for name, frame in saved.items():
            pd.testing.assert_frame_equal(getattr(modified, name), frame)

        chart = self.technical.review(self.technical.evaluate(profile=settings, as_of=DATE), 11200)
        events = chart.data[-1]
        self.assertEqual(events.name, "Episode events")
        self.assertIn((pd.Timestamp("2026-11-13"), "Pullback Check"),
                      [(pd.Timestamp(x), text) for x, text in zip(events.x, events.text)])
        self.assertIn("Latest Pullback Check", events.text)
        self.assertIn("Trigger", events.text)
        with self.assertRaisesRegex(ValueError, "absent from this evaluation"):
            self.technical.review(modified, "999999")

    def test_chart_retains_missing_prices_and_marks_missing_evidence(self):
        dates = pd.date_range("2025-01-03", periods=33, freq="W-FRI")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "prices.csv"
            pd.DataFrame({"date": dates, "000001": [*range(80, 140, 2), 119, None, 135],
                          "000002": 70}).to_csv(path, index=False)
            assessment = TechnicalAssessment(price_csv=path)
            result = assessment.evaluate(as_of=dates[-2])
        chart = assessment.review(result, "000001")
        self.assertEqual(pd.Timestamp(chart.data[0].x[-1]), dates[-2])
        self.assertTrue(np.isnan(chart.data[0].y[-1]))
        self.assertFalse(chart.data[0].connectgaps)
        self.assertEqual(pd.Timestamp(chart.layout.annotations[0].x), dates[-2])

    def test_compare_reports_threshold_changes_and_joins_on_ids(self):
        custom = {"labels": {"stages": {"awaiting_trigger": "Waiting"}}}
        modified = self.technical.evaluate(profile=custom, as_of=DATE,
                                           overrides={"min_slope": 0.005, "max_drawdown": 0.20})
        comparison = self.technical.compare(self.original, modified)
        waiting = comparison.stages.set_index("stage").loc["awaiting_trigger"]
        self.assertEqual((waiting.original, waiting.modified, waiting.delta, waiting.stage_label), (8, 9, 1, "Waiting"))
        changes = comparison.settings.set_index("setting")
        self.assertEqual(changes.loc["min_slope", ["original", "modified"]].tolist(), [0.01, 0.005])
        self.assertEqual(changes.loc["max_drawdown", ["original", "modified"]].tolist(), [0.15, 0.20])
        self.assertFalse(comparison.stocks.empty)
        self.assertTrue(comparison.stocks.population.eq("both").all())
        self.assertEqual(comparison.steps.groupby("step").delta.sum().abs().sum(), 0)
        identical = self.technical.compare(self.original, self.original)
        self.assertTrue(identical.stocks.empty and identical.settings.empty)
        self.assertTrue(identical.stages.delta.eq(0).all())

        empty = self.technical.evaluate(as_of="2020-01-01")
        populated = self.technical.compare(empty, self.original)
        self.assertTrue(populated.stocks.population.eq("right_only").all())
        self.assertEqual(populated.stages.delta.sum(), len(self.original.stocks))
        self.assertEqual(populated.steps.query("step == 'context'").delta.sum(), len(self.original.stocks))
        self.assertTrue(self.technical.compare(empty, empty).steps.empty)

        partial = self.technical.evaluate(as_of=DATE, through="setup")
        through_setup = self.technical.compare(self.original, partial)
        blank = through_setup.stages.loc[through_setup.stages.stage.isna()].iloc[0]
        self.assertEqual(blank.modified, len(self.original.stocks))
        self.assertTrue(through_setup.stocks.stage_modified.isna().all())
