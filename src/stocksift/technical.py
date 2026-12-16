"""Point-in-time technical assessment of completed weekly closes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Integral
from pathlib import Path

import numpy as np
import pandas as pd

from .indicators import sma
from .market_data import FileInput, consolidate_prices, normalize_ticker, read_ticker_names
from .technical_profile import DEFAULT_PROFILE, FEATURE_PARAMETERS, STEPS, resolve_profile
from .uptrend_pullback import TechnicalEvaluation, evaluate_pullback


@dataclass(frozen=True)
class TechnicalFeatures:
    """Weekly Feature history indexed by Friday week end and ticker."""

    requested_as_of: pd.Timestamp
    effective_data_date: pd.Timestamp | None
    week_end: pd.Timestamp | None
    tickers: tuple[str, ...]
    values: pd.DataFrame


def positive_period(value: object, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
        raise ValueError(f"{name} must be a positive integer")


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


def _features(
    close: pd.DataFrame,
    sessions: pd.Series,
    *,
    trend_period: int,
    recovery_period: int,
    slope_lookback: int,
    rising_lookback: int,
    drawdown_lookback: int,
) -> pd.DataFrame:
    trend = sma(close, window=trend_period)
    recovery = trend if trend_period == recovery_period else sma(close, window=recovery_period)
    changes = trend.diff()
    rising = changes.gt(0).where(changes.notna()).rolling(rising_lookback).mean()

    above = close.gt(recovery)
    known = close.notna() & recovery.notna()
    # A missing close or MA breaks the observable run.
    counts = above.cumsum()
    resets = counts.where(~above).ffill().fillna(0)
    cross = (above & ~above.shift(fill_value=False)).where(
        known & known.shift(fill_value=False)
    )

    index = pd.MultiIndex.from_product([close.index, close.columns], names=["week_end", "ticker"])
    values = {
        "close": close,
        "trend_sma": trend,
        "recovery_sma": recovery,
        "ma_slope": trend / trend.shift(slope_lookback) - 1,
        "ma_rising_ratio": rising,
        "drawdown": 1 - close / close.rolling(drawdown_lookback).max(),
        "ma_distance": close / trend - 1,
        "ma_cross_up": cross,
        "ma_above_periods": (counts - resets).where(known),
    }
    table = pd.DataFrame({key: value.to_numpy().ravel() for key, value in values.items()},
                         index=index)
    table["ma_cross_up"] = table["ma_cross_up"].astype("boolean")
    table["ma_above_periods"] = table["ma_above_periods"].astype("Int64")
    data_dates = pd.DatetimeIndex(np.repeat(sessions.to_numpy(), len(close.columns)))
    table.insert(0, "data_date", data_dates.where(table["close"].notna()))
    return table


class TechnicalAssessment:
    """Assess technical Features using a wide CSV of daily closing prices."""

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
        """Calculate neutral Features for the price history available as of a date."""
        parameters = {
            "trend_period": trend_period,
            "recovery_period": recovery_period,
            "slope_lookback": slope_lookback,
            "rising_lookback": rising_lookback,
            "drawdown_lookback": drawdown_lookback,
        }
        for name, value in parameters.items():
            positive_period(value, name)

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
        observed = sessions.dropna()
        return TechnicalFeatures(
            requested_as_of=date,
            effective_data_date=observed.iloc[-1] if len(observed) else None,
            week_end=weekly.index[-1] if len(weekly.index) else None,
            tickers=tuple(daily.columns),
            values=_features(weekly, sessions, **parameters),
        )

    @staticmethod
    def profile_config(
        profile: str | Path | Mapping = DEFAULT_PROFILE, *, overrides: Mapping | None = None,
    ) -> dict:
        """Inspect or export the settings and display labels for a Profile."""
        config, _ = resolve_profile(profile, overrides=overrides)
        return config

    def evaluate(
        self,
        *,
        profile: str | Path | Mapping = DEFAULT_PROFILE,
        as_of: str | pd.Timestamp | None = None,
        overrides: Mapping | None = None,
        through: str | None = None,
    ) -> TechnicalEvaluation:
        """Evaluate an MA pullback Profile through the requested Step."""
        if through is None:
            through = STEPS[-1]
        if through not in STEPS:
            raise ValueError(f"unknown Step: {through!r}")
        config, context = resolve_profile(profile, overrides=overrides)
        history = self.features(
            as_of=as_of, **{name: config["parameters"][name] for name in FEATURE_PARAMETERS}
        )
        return evaluate_pullback(history, config, context, through, self.ticker_names)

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
        if step not in STEPS:
            raise ValueError(f"unknown Step: {step!r}")
        passed = result.steps.loc[result.steps["step"].eq(step) & result.steps["outcome"].eq("pass")]
        return result.stocks.loc[result.stocks["ticker"].isin(passed["ticker"])].copy()

    @staticmethod
    def diagnose(
        result: TechnicalEvaluation, *, step: str, outcome: str | None = None,
    ) -> pd.DataFrame:
        """Review current Condition evidence for a Step, optionally by Step outcome."""
        if step not in STEPS:
            raise ValueError(f"unknown Step: {step!r}")
        if outcome is not None and outcome not in result.config["labels"]["outcomes"]:
            raise ValueError(f"unknown outcome: {outcome!r}")
        population = result.steps.loc[result.steps["step"].eq(step)]
        if outcome is not None:
            population = population.loc[population["outcome"].eq(outcome)]
        conditions = result.conditions.loc[result.conditions["step"].eq(step)]
        step_outcomes = population[["ticker", "step", "eligible", "outcome"]]
        diagnosis = step_outcomes.rename(columns={"outcome": "step_outcome"}).merge(
            conditions, on=["ticker", "step"], how="inner",
        )
        diagnosis["step_outcome_label"] = diagnosis["step_outcome"].map(
            result.config["labels"]["outcomes"]
        )
        return diagnosis
