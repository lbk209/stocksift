import unittest
from copy import deepcopy
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

import pandas as pd

from stocksift import TechnicalAssessment
from stocksift.technical_features import rate_of_change
from stocksift.technical_profile import _load_catalog
from stocksift.technical_result import TechnicalEvaluation

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = "uptrend_pullback_ma"


class ProfileRegistrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.technical = TechnicalAssessment(price_csv=ROOT / "kospi200_prices_261203.csv")

    def test_named_profiles_reuse_an_implementation(self):
        catalog = _load_catalog()
        variant = deepcopy(catalog["profiles"][DEFAULT])
        variant["label"] = "Longer recovery"
        variant["parameters"]["recovery_period"] = 6
        catalog["profiles"]["longer_recovery"] = variant
        with patch("stocksift.technical_profile._load_catalog", return_value=catalog):
            default = self.technical.evaluate(as_of="2026-11-27")
            alternate = self.technical.evaluate(profile="longer_recovery", as_of="2026-11-27")
            overridden = self.technical.profile_config("longer_recovery", overrides={"recovery_period": 7})
            self.assertEqual(alternate.config["id"], "longer_recovery")
            self.assertEqual(alternate.profile_label, "Longer recovery")
            self.assertEqual(overridden["parameters"]["recovery_period"], 7)
            self.assertEqual(default.config["implementation"], alternate.config["implementation"])
            self.assertEqual(default.config["parameters"]["recovery_period"], 5)
            self.assertEqual(alternate.config["parameters"]["recovery_period"], 6)
            self.assertFalse(default.features.recovery_sma.equals(alternate.features.recovery_sma))

    def test_an_independent_implementation_uses_shared_apis(self):
        catalog = _load_catalog()
        catalog["contexts"]["fixture_context"] = {"enabled": True}
        catalog["profiles"]["fixture"] = {
            "implementation": "fixture_impl", "label": "Fixture", "context": "fixture_context",
            "intent": "neutral", "parameters": {"mode": "yes"}, "roles": {"example": "required"},
            "labels": {"steps": {"check": "Check"}, "stages": {"matched": "Matched"}},
        }
        fixture = ModuleType("fixture_impl")
        fixture.STEPS = ("check",)
        fixture.STAGES = ("matched",)

        def validate(config, context):
            if config["parameters"]["mode"] not in {"yes", "no"} or not context["enabled"]:
                raise ValueError("invalid fixture settings")

        def evaluate(assessment, config, context, through, as_of):
            date = pd.Timestamp(as_of)
            outcome = "pass" if config["parameters"]["mode"] == "yes" else "fail"
            stocks = pd.DataFrame({"ticker": ["011200"], "stage": ["matched" if outcome == "pass" else None]})
            steps = pd.DataFrame({"ticker": ["011200"], "step": [through], "eligible": [True],
                                  "outcome": [outcome]})
            values = rate_of_change(pd.Series([10.0, 12.0]), periods=1)
            conditions = steps.drop(columns="eligible").assign(condition="example", role="required",
                                                                 value=values.iloc[-1])
            return TechnicalEvaluation(date, date, None, through, config, stocks, steps, conditions,
                                       stocks.iloc[:0].copy(), pd.DataFrame())

        fixture.validate_config = validate
        fixture.evaluate = evaluate
        with (patch("stocksift.technical_profile._load_catalog", return_value=catalog),
              patch.dict("stocksift.technical_profile._IMPLEMENTATIONS", {"fixture_impl": fixture})):
            config = self.technical.profile_config({"base": "fixture", "id": "alias"})
            result = self.technical.evaluate(profile=config, as_of="2026-11-27")
            self.assertEqual(result.config, config)
            self.assertEqual(result.through_label, "Check")
            self.assertEqual(self.technical.select(result, stage="matched").ticker.tolist(), ["011200"])
            self.assertEqual(self.technical.select(result, step="check").ticker.tolist(), ["011200"])
            evidence = self.technical.diagnose(result, step="check").iloc[0]
            self.assertEqual(evidence.step_outcome_label, "Pass")
            self.assertAlmostEqual(evidence.value, 0.2)
            with self.assertRaisesRegex(ValueError, "unknown Step"):
                self.technical.evaluate(profile="fixture", through="setup")
            with self.assertRaisesRegex(ValueError, "invalid fixture settings"):
                self.technical.profile_config("fixture", overrides={"mode": 3})
