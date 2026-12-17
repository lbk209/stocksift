from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd
import yaml

from stocksift import TechnicalAssessment
from stocksift.technical_profile import _load_catalog


class ProfileParameterValidationTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        dates = pd.date_range("2026-01-02", periods=8, freq="W-FRI")
        path = self.root / "prices.csv"
        pd.DataFrame({"date": dates, "000001": range(10, 26, 2)}).to_csv(path, index=False)
        self.technical = TechnicalAssessment(price_csv=path)
        self.catalog = _load_catalog()
        self.profile = deepcopy(self.catalog["profiles"]["uptrend_pullback_ma"])
        self.catalog["profiles"]["review_fixture"] = self.profile

    def use_catalog(self):
        (self.root / "technical_profiles.yaml").write_text(yaml.safe_dump(self.catalog), encoding="utf-8")
        return patch("stocksift.technical_profile.files", return_value=self.root)

    def test_all_required_parameters_are_checked_in_a_named_catalog_profile(self):
        parameters = self.profile["parameters"]
        for name, value in tuple(parameters.items()):
            with self.subTest(parameter=name):
                del parameters[name]
                message = rf"missing required parameters: {name}\b"
                with self.use_catalog(), self.assertRaisesRegex(ValueError, message):
                    self.technical.profile_config("review_fixture")
                parameters[name] = value

    def test_misspelled_threshold_stops_before_feature_or_condition_evaluation(self):
        parameters = self.profile["parameters"]
        parameters["mim_slope"] = parameters.pop("min_slope")
        message = "missing required parameters: min_slope, unknown parameters: mim_slope"
        for role in ("required", "disabled"):
            self.profile["roles"]["trend_slope"] = role
            with (self.subTest(role=role), self.use_catalog(),
                  patch.object(self.technical, "features") as features,
                  patch("stocksift.uptrend_pullback._Review._condition") as condition):
                with self.assertRaisesRegex(ValueError, message):
                    self.technical.evaluate(profile="review_fixture")
                features.assert_not_called()
                condition.assert_not_called()

    def test_missing_feature_window_stops_before_evaluation(self):
        del self.profile["parameters"]["trend_period"]
        with self.use_catalog(), patch("stocksift.uptrend_pullback.evaluate") as evaluate:
            with self.assertRaisesRegex(ValueError, "missing required parameters: trend_period"):
                self.technical.evaluate(profile="review_fixture", overrides={"recovery_period": 4})
            evaluate.assert_not_called()

    def test_unrecognized_parameter_is_rejected_even_with_all_required_parameters(self):
        self.profile["parameters"]["extra_window"] = 5
        with self.use_catalog(), self.assertRaisesRegex(ValueError, "unknown parameters: extra_window"):
            self.technical.profile_config("review_fixture")

    def test_named_profile_requires_a_parameter_mapping(self):
        del self.profile["parameters"]
        message = "Profile 'review_fixture' parameters must be a mapping"
        with self.use_catalog(), self.assertRaisesRegex(ValueError, message):
            self.technical.profile_config("review_fixture", overrides={"trend_period": 3})

    def test_values_and_relationships_are_validated_before_evaluation(self):
        cases = (
            ({"recovery_period": 2.0}, "recovery_period must be a positive integer"),
            ({"min_slope": False}, "min_slope must be a finite number"),
            ({"min_slope": 10 ** 400}, "min_slope must be a finite number"),
            ({"max_drawdown": float("nan")}, "max_drawdown must be a finite number"),
            ({"min_rising_ratio": 1.01}, "min_rising_ratio must be between 0 and 1"),
            ({"min_distance": 0.05}, "min_distance must be less than or equal to max_distance"),
        )
        with self.use_catalog(), patch("stocksift.uptrend_pullback.evaluate") as evaluate:
            for overrides, message in cases:
                with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                    self.technical.evaluate(profile="review_fixture", overrides=overrides)
            evaluate.assert_not_called()

    def test_named_yaml_and_mapping_overrides_preserve_threshold_evidence(self):
        self.profile["parameters"].update(trend_period=3, slope_lookback=1, rising_lookback=1)
        custom = {"base": "review_fixture", "id": "custom", "parameters": {"min_slope": 0.5}}
        path = self.root / "custom.yaml"
        path.write_text(yaml.safe_dump(custom), encoding="utf-8")
        overrides = {"min_slope": 0.02}
        with self.use_catalog():
            named = self.technical.profile_config("review_fixture")
            strict = self.technical.evaluate(profile=path, through="context")
            overridden = self.technical.evaluate(profile=path, through="context", overrides=overrides)
            mapping = self.technical.evaluate(profile=custom, through="context", overrides=overrides)
        self.assertEqual(named["parameters"]["trend_period"], 3)
        self.assertEqual(overridden.config, mapping.config)
        pd.testing.assert_frame_equal(overridden.features, mapping.features)
        pd.testing.assert_frame_equal(overridden.conditions, mapping.conditions)
        for evaluation, minimum, outcome in ((strict, 0.5, "fail"), (overridden, 0.02, "pass")):
            with self.subTest(outcome=outcome):
                evidence = self.technical.diagnose(evaluation, step="context").set_index("condition")
                slope = evidence.loc["trend_slope"]
                self.assertEqual((slope.minimum, slope.outcome, slope.step_outcome), (minimum, outcome, outcome))
