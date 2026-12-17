"""Point-in-time technical assessment of completed weekly closes."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pandas as pd

from .market_data import FileInput, consolidate_prices, normalize_ticker, read_ticker_names
from .technical_profile import DEFAULT_PROFILE, resolve_profile
from .technical_result import TechnicalEvaluation, TechnicalFeatures, WeeklyPrices, add_result_labels
from .technical_review import compare, review
from .uptrend_pullback import ma_features


def _weekly_closes(
    daily: pd.DataFrame, as_of: pd.Timestamp,
) -> tuple[pd.DataFrame, pd.Series]:
    """Sample the last common market observation of each completed week."""
    available = daily.loc[:as_of].dropna(how="all")
    if available.empty:
        return available, pd.Series(dtype="datetime64[ns]")

    last_date = available.index[-1]
    last_friday = last_date - pd.Timedelta(days=(last_date.weekday() - 4) % 7)
    weeks = pd.date_range(available.index[0], last_friday, freq="W-FRI", name="week_end")
    sessions = available.index.to_series().resample("W-FRI").last().reindex(weeks)
    weekly = available.reindex(pd.DatetimeIndex(sessions))
    weekly.index = weeks
    return weekly, sessions


class TechnicalAssessment:
    """Assess technical Features using a wide CSV of daily closing prices."""

    compare = staticmethod(compare)
    review = staticmethod(review)

    def __init__(
        self,
        *,
        price_csv: FileInput,
        ticker_name_csv: str | Path | None = None,
        data_root: str | Path | None = None,
    ) -> None:
        self.consolidation_failures: list[dict] = []
        self.prices = consolidate_prices(
            price_csv, data_root=data_root, failure_log=self.consolidation_failures
        )
        self.ticker_names: dict[str, str] = {}
        if ticker_name_csv is not None:
            self.ticker_names = {
                normalize_ticker(ticker): name
                for ticker, name in read_ticker_names(ticker_name_csv, data_root=data_root).items()
            }

    def features(
        self,
        *,
        as_of: str | pd.Timestamp | None = None,
        trend_period: int = 20,
        recovery_period: int = 5,
        slope_lookback: int = 4,
        rising_lookback: int = 4,
        drawdown_lookback: int = 8,
    ) -> TechnicalFeatures:
        """Calculate weekly MA and pullback Features available as of a date."""
        parameters = {
            "trend_period": trend_period,
            "recovery_period": recovery_period,
            "slope_lookback": slope_lookback,
            "rising_lookback": rising_lookback,
            "drawdown_lookback": drawdown_lookback,
        }
        return ma_features(self._weekly_prices(as_of), parameters)

    def _weekly_prices(self, as_of: str | pd.Timestamp | None) -> WeeklyPrices:
        date = self.prices["date"].max() if as_of is None else pd.Timestamp(as_of)
        if pd.isna(date):
            raise ValueError("as_of must be a valid date")
        date = date.tz_localize(None).normalize()

        daily = self.prices.set_index("date").sort_index().loc[:date]
        daily = daily.apply(pd.to_numeric, errors="coerce").astype(float)
        daily = daily.where(np.isfinite(daily) & daily.gt(0))
        # Tickers first observed after the cutoff cannot enter historical results.
        daily = daily.dropna(axis=1, how="all")
        weekly, sessions = _weekly_closes(daily, date)
        return WeeklyPrices(date, tuple(daily.columns), weekly, sessions)

    @staticmethod
    def profile_config(
        profile: str | Path | Mapping = DEFAULT_PROFILE, *, overrides: Mapping | None = None,
    ) -> dict:
        """Inspect or export the settings and display labels for a Profile."""
        config, _, _ = resolve_profile(profile, overrides=overrides)
        return config

    def evaluate(
        self,
        *,
        profile: str | Path | Mapping = DEFAULT_PROFILE,
        as_of: str | pd.Timestamp | None = None,
        overrides: Mapping | None = None,
        through: str | None = None,
    ) -> TechnicalEvaluation:
        """Evaluate a Profile through its requested or final Step."""
        config, context, implementation = resolve_profile(profile, overrides=overrides)
        if through is None:
            through = implementation.STEPS[-1]
        if through not in implementation.STEPS:
            raise ValueError(f"unknown Step: {through!r}")
        result = implementation.evaluate(self, config, context, through, as_of)
        add_result_labels(result)
        return result

    @staticmethod
    def select(
        result: TechnicalEvaluation, *, stage: str | None = None, step: str | None = None,
    ) -> pd.DataFrame:
        """Select stock rows by Stage or by passage of a Step."""
        if (stage is None) == (step is None):
            raise ValueError("specify one Stage or Step")
        if stage is not None:
            if stage not in result.config["labels"]["stages"]:
                raise ValueError(f"unknown Stage: {stage!r}")
            return result.stocks.loc[result.stocks["stage"].eq(stage)].copy()
        if step not in result.config["labels"]["steps"]:
            raise ValueError(f"unknown Step: {step!r}")
        passed = result.steps.loc[result.steps["step"].eq(step) & result.steps["outcome"].eq("pass")]
        return result.stocks.loc[result.stocks["ticker"].isin(passed["ticker"])].copy()

    @staticmethod
    def diagnose(
        result: TechnicalEvaluation, *, step: str | None = None, outcome: str | None = None,
        ticker: str | int | None = None, condition_outcome: str | None = None,
    ) -> pd.DataFrame:
        """Inspect Condition evidence, with separate filters for Step and Condition outcomes."""
        labels = result.config["labels"]
        if step is not None and step not in labels["steps"]:
            raise ValueError(f"unknown Step: {step!r}")
        if outcome is not None and outcome not in labels["outcomes"]:
            raise ValueError(f"unknown outcome: {outcome!r}")
        if condition_outcome is not None and condition_outcome not in labels["outcomes"]:
            raise ValueError(f"unknown Condition outcome: {condition_outcome!r}")

        population, conditions = result.steps, result.conditions
        if ticker is not None:
            ticker = normalize_ticker(ticker)
            population = population.loc[population["ticker"].eq(ticker)]
            conditions = conditions.loc[conditions["ticker"].eq(ticker)]
        if step is not None:
            population = population.loc[population["step"].eq(step)]
            conditions = conditions.loc[conditions["step"].eq(step)]
        if outcome is not None:
            population = population.loc[population["outcome"].eq(outcome)]
        if condition_outcome is not None:
            conditions = conditions.loc[conditions["outcome"].eq(condition_outcome)]
        step_outcomes = population[["ticker", "step", "eligible", "outcome"]]
        diagnosis = step_outcomes.rename(columns={"outcome": "step_outcome"}).merge(
            conditions, on=["ticker", "step"], how="inner",
        )
        diagnosis["step_outcome_label"] = diagnosis["step_outcome"].map(labels["outcomes"])
        return diagnosis
