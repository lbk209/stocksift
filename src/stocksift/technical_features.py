"""Reusable technical measurements on observations in chronological order."""

from __future__ import annotations

from numbers import Integral

import numpy as np
import pandas as pd

from .indicators import sma
from .technical_result import TechnicalFeatures, WeeklyPrices

type _History = pd.Series | pd.DataFrame


def validate_period(value: object, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def relative_distance(values: _History, reference: _History) -> _History:
    """Signed fractional distance from an aligned reference series or frame."""
    return values / reference - 1


def rate_of_change(values: _History, *, periods: int) -> _History:
    """Fractional change between observations a fixed number of periods apart."""
    return relative_distance(values, values.shift(periods))


def rising_ratio(values: _History, *, window: int) -> _History:
    """Fraction of positive changes across a full window of consecutive changes."""
    changes = values.diff()
    return changes.gt(0).where(changes.notna()).rolling(window).mean()


def drawdown(close: _History, *, window: int) -> _History:
    """Fractional decline from the highest close in a full rolling window."""
    return 1 - close / close.rolling(window).max()


def crossover_above(values: _History, reference: _History) -> _History:
    """Upward crossover, defined only when both observations are known."""
    known = values.notna() & reference.notna()
    above = values.gt(reference).fillna(False)
    return (above & ~above.shift(fill_value=False)).where(known & known.shift(fill_value=False))


def consecutive_above(values: _History, reference: _History) -> _History:
    """Count consecutive observations above an aligned reference, breaking at any gap."""
    above = values.gt(reference).fillna(False)
    known = values.notna() & reference.notna()
    counts = above.cumsum()
    resets = counts.where(~above).ffill().fillna(0)
    return (counts - resets).where(known)


def weekly_ma_features(
    prices: WeeklyPrices,
    *,
    trend_period: int,
    recovery_period: int,
    slope_lookback: int,
    rising_lookback: int,
    drawdown_lookback: int,
) -> TechnicalFeatures:
    """Build the weekly MA Feature table exposed by TechnicalAssessment.features()."""
    for name, value in (("trend_period", trend_period), ("recovery_period", recovery_period),
                        ("slope_lookback", slope_lookback), ("rising_lookback", rising_lookback),
                        ("drawdown_lookback", drawdown_lookback)):
        validate_period(value, name)

    close = prices.close
    trend = sma(close, window=trend_period)
    recovery = trend if trend_period == recovery_period else sma(close, window=recovery_period)
    index = pd.MultiIndex.from_product([close.index, close.columns], names=["week_end", "ticker"])
    values = {
        "close": close,
        "trend_sma": trend,
        "recovery_sma": recovery,
        "ma_slope": rate_of_change(trend, periods=slope_lookback),
        "ma_rising_ratio": rising_ratio(trend, window=rising_lookback),
        "drawdown": drawdown(close, window=drawdown_lookback),
        "ma_distance": relative_distance(close, trend),
        "ma_cross_up": crossover_above(close, recovery),
        "ma_above_periods": consecutive_above(close, recovery),
    }
    table = pd.DataFrame({key: value.to_numpy().ravel() for key, value in values.items()},
                         index=index)
    table["ma_cross_up"] = table["ma_cross_up"].astype("boolean")
    table["ma_above_periods"] = table["ma_above_periods"].astype("Int64")
    data_dates = pd.DatetimeIndex(np.repeat(prices.sessions.to_numpy(), len(close.columns)))
    table.insert(0, "data_date", data_dates.where(table["close"].notna()))
    return prices.with_features(table)
