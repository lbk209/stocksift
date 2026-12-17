"""Point-in-time regression fixture captured from main before Session 2."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from stocksift import TechnicalAssessment

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "docs/technical_screening/session_2/baseline.json"


def _snapshot(frame):
    csv = frame.to_csv(float_format="%.17g")
    return {"rows": len(frame), "sha256": hashlib.sha256(csv.encode()).hexdigest()}


def technical_snapshot():
    assessment = TechnicalAssessment(price_csv=ROOT / "kospi200_prices_261203.csv")
    cutoff = {"as_of": "2026-11-27"}
    cases = {
        "november": cutoff,
        "october": {"as_of": "2026-10-30"},
        "latest": {},
        "thresholds": {**cutoff, "overrides": {"min_slope": 0.005, "max_drawdown": 0.20}},
        "ma_periods": {**cutoff, "overrides": {"trend_period": 18, "recovery_period": 6}},
        "roles": {**cutoff, "profile": {"roles": {"trend_consistency": "supporting",
                                                 "recovery_crossover": "supporting",
                                                 "trend_break": "disabled"}}},
        "setup_only": {**cutoff, "through": "setup"},
        "no_data": {"as_of": "2020-01-01"},
    }
    snapshots = {name: _evaluation_snapshot(assessment, **kwargs) for name, kwargs in cases.items()}
    with TemporaryDirectory() as directory:
        path = Path(directory) / "missing.csv"
        dates = pd.date_range("2025-01-03", periods=33, freq="W-FRI")
        pd.DataFrame({"date": dates, "000001": [*range(80, 140, 2), 119, None, 135],
                      "000002": 70}).to_csv(path, index=False)
        missing = TechnicalAssessment(price_csv=path)
        snapshots["missing_close"] = _evaluation_snapshot(missing, as_of=dates[-2])
        snapshots["short_history"] = _evaluation_snapshot(missing, as_of=dates[4])
    return snapshots


def _evaluation_snapshot(assessment, **kwargs):
    result = assessment.evaluate(**kwargs)
    tables = {name: _snapshot(getattr(result, name))
              for name in ("stocks", "steps", "conditions", "episodes", "features")}
    return {
        "requested_as_of": str(result.requested_as_of),
        "effective_data_date": str(result.effective_data_date),
        "week_end": str(result.week_end),
        "through": result.through,
        "tables": tables,
        "stage_counts": result.stocks.stage.fillna("<blank>").value_counts().to_dict(),
        "triggered": _snapshot(assessment.select(result, stage="triggered")),
        "setup_selected": _snapshot(assessment.select(result, step="setup")),
        "diagnosis": {
            f"{step}_{outcome}": _snapshot(assessment.diagnose(result, step=step, outcome=outcome))
            for step, outcome in (("setup", "pass"), ("setup", "fail"),
                                  ("context", "unknown"), ("trigger", "not_evaluated"))
        },
    }


class TechnicalSessionBaselineTest(unittest.TestCase):
    def test_session_1_results(self):
        expected = json.loads(FIXTURE.read_text())["technical"]
        for case, actual in technical_snapshot().items():
            with self.subTest(case=case):
                self.assertEqual(expected[case], actual)
