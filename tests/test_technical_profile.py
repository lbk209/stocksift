from pathlib import Path
import tempfile
import unittest

import pandas as pd
import yaml

from stocksift import TechnicalAssessment


class UptrendPullbackTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def assessment(self, later, *, prefix=range(80, 140, 2), extra=None):
        prices = [*prefix, *later]
        self.dates = pd.date_range("2025-01-03", periods=len(prices), freq="W-FRI")
        wide = {"date": self.dates, "1": prices, **(extra or {})}
        pd.DataFrame(wide).to_csv(self.root / "prices.csv", index=False)
        return TechnicalAssessment(price_csv="prices.csv", data_root=self.root)

    def at(self, run, offset, **config):
        return run.evaluate(as_of=self.dates[30 + offset], **config)

    def test_default_setup_trigger_confirmation_and_reporting_boundary(self):
        run = self.assessment([119, 135, 137, 137, 137, 137, 137, 137])
        setup = self.at(run, 0)
        self.assertEqual(setup.stocks.iloc[0].stage, "awaiting_trigger")
        self.assertTrue(setup.stocks.iloc[0].current_setup_match)
        self.assertTrue(setup.stocks.iloc[0].valid_setup_episode)
        self.assertEqual(run.diagnose(setup, step="trigger").step_outcome.iloc[0], "not_evaluated")

        triggered = self.at(run, 1)
        row = run.select(triggered, stage="triggered").iloc[0]
        self.assertFalse(row.current_setup_match)
        self.assertFalse(row.valid_setup_episode)
        self.assertTrue(row.trigger_event)
        self.assertEqual(row.setup_date, self.dates[30])
        self.assertEqual(row.trigger_date, self.dates[31])
        self.assertEqual(run.diagnose(triggered, step="confirmation").step_outcome.iloc[0], "fail")

        still_triggered = self.at(run, 2, overrides={"confirmation_weeks": 3}).stocks.iloc[0]
        self.assertEqual(still_triggered.stage, "triggered")
        self.assertTrue(pd.isna(still_triggered.trigger_event))
        confirmed = self.at(run, 2).stocks.iloc[0]
        self.assertEqual(confirmed.stage, "confirmed")
        self.assertEqual(confirmed.confirmation_date, self.dates[32])
        self.assertEqual(self.at(run, 5).stocks.iloc[0].stage, "confirmed")
        expired = self.at(run, 6).stocks.iloc[0]
        self.assertEqual(expired.stage, "expired")
        self.assertEqual(expired.reason, "reporting_window_elapsed")
        self.assertEqual(self.at(run, 7).stocks.iloc[0].stage, "inactive")

    def test_new_setup_refreshes_until_trigger_but_never_after(self):
        run = self.assessment([119, 121, 135, 131, 130, 132, 127])
        refresh = self.at(run, 1).stocks.iloc[0]
        self.assertEqual(refresh.stage, "awaiting_trigger")
        self.assertEqual(refresh.latest_setup_date, self.dates[31])
        triggered = self.at(run, 2, overrides={"setup_validity_weeks": 1}).stocks.iloc[0]
        self.assertEqual(triggered.stage, "triggered")
        self.assertEqual(triggered.setup_date, self.dates[30])
        self.assertEqual(triggered.latest_setup_date, self.dates[31])
        later = self.at(run, 6).stocks.iloc[0]
        self.assertTrue(later.current_setup_match)
        self.assertEqual(later.latest_setup_date, self.dates[31])
        self.assertEqual(later.stage, "confirmed")

    def test_setup_window_includes_fourth_week_and_expiry_precedes_late_trigger(self):
        run = self.assessment([119, 125, 126, 127, 128, 129])
        awaiting = self.at(run, 3).stocks.iloc[0]
        self.assertFalse(awaiting.current_setup_match)
        self.assertTrue(awaiting.valid_setup_episode)
        self.assertEqual(self.at(run, 4).stocks.iloc[0].stage, "triggered")
        expired = self.at(run, 4, overrides={"setup_validity_weeks": 3})
        self.assertEqual(expired.stocks.iloc[0].reason, "setup_window_elapsed")
        self.assertEqual(expired.stocks.iloc[0].stage, "expired")
        self.assertEqual(run.diagnose(expired, step="trigger").step_outcome.iloc[0],
                         "not_evaluated")

    def test_crossover_and_repeated_setup_use_prior_setup_date(self):
        run = self.assessment([119, 135])
        row = self.at(run, 1, overrides={"max_distance": 0.12, "min_drawdown": 0.02}).stocks.iloc[0]
        self.assertTrue(row.current_setup_match)
        self.assertEqual(row.stage, "triggered")
        self.assertEqual(row.latest_setup_date, self.dates[30])

        only_a_same_week_setup = self.at(run, 1, overrides={"max_distance": 0.12,
                                                           "min_drawdown": 0.02,
                                                           "max_drawdown": 0.10}).stocks.iloc[0]
        self.assertTrue(only_a_same_week_setup.current_setup_match)
        self.assertEqual(only_a_same_week_setup.stage, "awaiting_trigger")
        self.assertTrue(pd.isna(only_a_same_week_setup.trigger_date))

    def test_invalidation_is_or_and_takes_precedence_over_trigger(self):
        run = self.assessment([119, 135])
        result = self.at(run, 1, overrides={"invalidation_slope": 0.06, "min_slope": 0.06})
        self.assertTrue(result.features.iloc[-1].ma_cross_up)
        row = result.stocks.iloc[0]
        self.assertEqual(row.stage, "invalidated")
        self.assertEqual(row.reason, "trend_deterioration")
        self.assertTrue(pd.isna(row.trigger_date))
        self.assertEqual(run.diagnose(result, step="invalidation").outcome.to_list(),
                         ["pass", "fail"])
        later_run = self.assessment([119, 110])
        result = self.at(later_run, 1)
        self.assertEqual(result.stocks.iloc[0].reason, "trend_break")
        self.assertEqual(later_run.diagnose(result, step="invalidation").outcome.to_list(),
                         ["fail", "pass"])

    def test_interrupted_recovery_and_separate_episode(self):
        run = self.assessment([119, 135, 120, 121, 137])
        broken = self.at(run, 2).stocks.iloc[0]
        self.assertEqual(broken.stage, "invalidated")
        self.assertEqual(broken.reason, "recovery_interrupted")
        later = self.at(run, 4)
        self.assertEqual(later.stocks.iloc[0].setup_date, self.dates[33])
        self.assertEqual(len(later.episodes), 2)
        self.assertEqual(later.episodes.iloc[0].setup_date, self.dates[30])
        # Entry slope may weaken while the episode remains valid.
        self.assertEqual(self.at(run, 1, overrides={"min_slope": 0.06}).stocks.iloc[0].stage,
                         "triggered")

    def test_partial_scope_and_supporting_trigger_never_claim_trigger_failure(self):
        run = self.assessment([119, 110, 135])
        partial = self.at(run, 1, through="setup")
        self.assertTrue(partial.stocks.stage.isna().all())
        self.assertTrue(partial.stocks.iloc[0].valid_setup_episode)
        self.assertTrue(partial.stocks.trigger_event.isna().all())
        for step in ("trigger", "confirmation", "invalidation"):
            self.assertTrue(run.diagnose(partial, step=step).outcome.eq("not_evaluated").all())
        self.assertEqual(run.diagnose(partial, step="setup", outcome="fail").shape[0], 2)
        self.assertEqual(run.select(self.at(run, 0, through="setup"), step="setup").shape[0], 1)

        run = self.assessment([119, 135])
        config = {"roles": {"recovery_crossover": "supporting",
                            "trend_break": "disabled"}}
        result = self.at(run, 1, profile=config)
        self.assertTrue(result.stocks.stage.isna().all())
        self.assertTrue(result.stocks.iloc[0].valid_setup_episode)
        trigger = run.diagnose(result, step="trigger").iloc[0]
        self.assertEqual((trigger.role, trigger.outcome, trigger.step_outcome),
                         ("supporting", "pass", "not_evaluated"))
        self.assertEqual((trigger.role_label, trigger.outcome_label, trigger.step_outcome_label),
                         ("Supporting", "Pass", "Not Evaluated"))
        excluded = run.diagnose(result, step="invalidation").query("role == 'disabled'").iloc[0]
        self.assertEqual(excluded.outcome, "not_evaluated")
        self.assertTrue(pd.isna(excluded.value))

    def test_supporting_invalidation_and_confirmation_roles_do_not_gate(self):
        run = self.assessment([119, 110, 135, 120])
        profile = {"roles": {"trend_break": "supporting", "recovery_persistence": "supporting"}}
        supported = self.at(run, 1, profile=profile)
        self.assertEqual(supported.stocks.iloc[0].stage, "awaiting_trigger")
        self.assertEqual(run.diagnose(supported, step="invalidation").outcome.to_list(),
                         ["fail", "pass"])
        self.assertEqual(self.at(run, 3, profile=profile).stocks.iloc[0].stage, "triggered")

    def test_configuration_overrides_yaml_and_inclusive_drawdown(self):
        run = self.assessment([119, 135])
        config = run.profile_config()
        config["labels"]["stages"]["awaiting_trigger"] = "Waiting for Recovery"
        config["parameters"]["min_drawdown"] = 1 - 119 / 138
        config["parameters"]["max_drawdown"] = 1 - 119 / 138 - 1e-16
        with self.assertRaisesRegex(ValueError, "min_drawdown"):
            self.at(run, 0, profile=config)
        config["parameters"]["max_drawdown"] = config["parameters"]["min_drawdown"]
        config_file = self.root / "profile.yaml"
        config_file.write_text(yaml.safe_dump(config), encoding="utf-8")
        original = self.at(run, 0, profile=config_file)
        self.assertEqual(original.stocks.iloc[0].stage_label, "Waiting for Recovery")
        self.assertEqual(original.stocks.iloc[0].stage, "awaiting_trigger")
        altered = self.at(run, 0, profile=config, overrides={"max_drawdown": 0.20,
                                                            "trend_period": 18})
        self.assertNotEqual(altered.features.iloc[-1].trend_sma,
                            original.features.iloc[-1].trend_sma)
        self.assertEqual(original.config, config)
        self.assertEqual(run.profile_config()["parameters"]["max_drawdown"], 0.15)
        self.assertEqual(run.profile_config()["labels"]["stages"]["awaiting_trigger"],
                         "Awaiting Trigger")

    def test_invalid_settings_are_rejected(self):
        run = self.assessment([119])
        for overrides, key in (
            ({"no_such_parameter": 1}, "no_such_parameter"),
            ({"confirmation_weeks": 0}, "confirmation_weeks"),
            ({"trend_period": True}, "trend_period"),
            ({"invalidation_slope": float("inf")}, "invalidation_slope"),
            ({"min_rising_ratio": 1.01}, "min_rising_ratio"),
        ):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                run.evaluate(overrides=overrides)
        with self.assertRaisesRegex(ValueError, "unknown role"):
            run.evaluate(profile={"roles": {"trend_break": "ignore"}})
        with self.assertRaisesRegex(ValueError, "unknown Context"):
            run.evaluate(profile={"context": "other_context"})
        with self.assertRaisesRegex(ValueError, "unknown Step"):
            run.evaluate(through="other_step")

    def test_default_labels_are_available_in_evaluation_and_diagnosis(self):
        run = self.assessment([119, 110])
        result = self.at(run, 1)
        self.assertEqual((result.profile_label, result.intent_label, result.through_label),
                         ("Uptrend Pullback MA", "Buy", "Invalidation"))
        for table in (result.stocks, result.episodes):
            self.assertEqual(table.loc[0, "stage_label"], "Invalidated")
            self.assertEqual(table.loc[0, "end_stage_label"], "Invalidated")
        step = result.steps.set_index("step").loc["invalidation"]
        self.assertEqual((step.step_label, step.outcome_label), ("Invalidation", "Pass"))
        condition = result.conditions.set_index("condition").loc["trend_break"]
        self.assertEqual(condition.condition_label, "Close at or below invalidation distance")
        self.assertEqual((condition.step_label, condition.role_label, condition.outcome_label),
                         ("Invalidation", "Required", "Pass"))
        evidence = run.diagnose(result, step="invalidation", outcome="pass").set_index("condition")
        trend = evidence.loc["trend_deterioration"]
        self.assertEqual((trend.step_outcome, trend.outcome), ("pass", "fail"))
        self.assertEqual((trend.step_outcome_label, trend.outcome_label), ("Pass", "Fail"))

    def test_custom_yaml_labels_change_display_only(self):
        run = self.assessment([119], extra={"2": [70] * 31})
        original = self.at(run, 0)
        path = self.root / "labels.yaml"
        path.write_text(yaml.safe_dump({"labels": {
            "profile": "Weekly Pullback Review",
            "intents": {"buy": "Entry watchlist"},
            "stages": {
                "awaiting_trigger": "Waiting for Recovery", "inactive": "Waiting for Recovery",
            },
            "steps": {"setup": "Pullback Check", "invalidation": "Review Exit"},
            "conditions": {"pullback_drawdown": "Recent Peak Decline"},
            "roles": {"required": "Mandatory"},
            "outcomes": {"pass": "Matches"},
        }}), encoding="utf-8")
        custom = self.at(run, 0, profile=path)
        self.assertEqual(custom.config["id"], original.config["id"])
        self.assertEqual(custom.config["intent"], "buy")
        self.assertEqual((custom.profile_label, custom.intent_label, custom.through_label),
                         ("Weekly Pullback Review", "Entry watchlist", "Review Exit"))

        for table_name in ("stocks", "steps", "conditions", "episodes", "features"):
            with self.subTest(table=table_name):
                before = getattr(original, table_name)
                after = getattr(custom, table_name)
                raw = [column for column in before if not column.endswith("_label")]
                pd.testing.assert_frame_equal(before[raw], after[raw])

        selected = run.select(custom, stage="awaiting_trigger")
        self.assertEqual(selected["ticker"].tolist(), ["000001"])
        self.assertEqual(selected["ticker"].tolist(),
                         run.select(original, stage="awaiting_trigger")["ticker"].tolist())
        self.assertEqual(selected.iloc[0].stage_label, "Waiting for Recovery")
        self.assertEqual(custom.episodes.iloc[0].stage_label, "Waiting for Recovery")
        self.assertEqual(original.stocks.iloc[0].stage_label, "Awaiting Trigger")
        setup = custom.steps.set_index(["ticker", "step"]).loc[("000001", "setup")]
        self.assertEqual((setup.step_label, setup.outcome_label), ("Pullback Check", "Matches"))
        self.assertEqual(run.select(custom, step="setup")["ticker"].tolist(),
                         run.select(original, step="setup")["ticker"].tolist())
        evidence = run.diagnose(custom, step="setup", outcome="pass").set_index("condition")
        before = run.diagnose(original, step="setup", outcome="pass").set_index("condition")
        raw = [column for column in before if not column.endswith("_label")]
        pd.testing.assert_frame_equal(before[raw], evidence[raw])
        drawdown = evidence.loc["pullback_drawdown"]
        self.assertEqual(
            (drawdown.step_label, drawdown.condition_label, drawdown.role_label,
             drawdown.step_outcome_label, drawdown.outcome_label),
            ("Pullback Check", "Recent Peak Decline", "Mandatory", "Matches", "Matches"),
        )

    def test_missing_evidence_and_empty_results(self):
        run = self.assessment([119, None, 135], extra={"2": [70] * 33})
        missing = self.at(run, 1)
        row = missing.stocks.query("ticker == '000001'").iloc[0]
        self.assertTrue(pd.isna(row.stage))
        self.assertEqual(row.reason, "missing_invalidation_evidence")
        later = self.at(run, 2)
        self.assertTrue(pd.isna(later.stocks.query("ticker == '000001'").iloc[0].stage))
        short = run.evaluate(as_of=self.dates[4])
        self.assertTrue(short.stocks.stage.isna().all())
        self.assertEqual(len(run.diagnose(short, step="context", outcome="unknown")), 4)
        self.assertTrue(run.select(short, stage="triggered").empty)
        before = run.evaluate(as_of="2020-01-01")
        self.assertTrue(run.select(before, stage="triggered").empty)
        diagnosis = run.diagnose(before, step="setup", outcome="fail")
        self.assertTrue(diagnosis.empty)
        self.assertIn("step_outcome_label", diagnosis.columns)

    def test_point_in_time_evaluation_matches_after_future_append(self):
        run = self.assessment([119, 135])
        as_of = self.dates[-1]
        original = run.evaluate(as_of=as_of)
        extended = self.assessment([119, 135, 137, 70],
                                   extra={"2": [None] * 32 + [80, 90]}).evaluate(as_of=as_of)
        for table in ("stocks", "steps", "conditions", "episodes", "features"):
            pd.testing.assert_frame_equal(getattr(original, table), getattr(extended, table))
        self.assertEqual(original.config, extended.config)
