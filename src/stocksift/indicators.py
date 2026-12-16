"""Shared indicator calculations on observations in chronological order."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd


def sma(close: pd.Series | pd.DataFrame, *, window: int) -> pd.Series | pd.DataFrame:
    """Simple moving average with a full window of observations."""
    return close.rolling(window).mean()


def bollinger(
    close: pd.Series,
    *,
    window: int,
    n_std: float,
) -> pd.DataFrame:
    middle = sma(close, window=window)
    std = close.rolling(window).std()
    return pd.DataFrame(
        {
            "upper": middle + n_std * std,
            "lower": middle - n_std * std,
        }
    )



def disparity(
    close: pd.Series,
    *,
    windows: Sequence[int],
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            window: close / sma(close, window=window) * 100
            for window in windows
        }
    )


def rsi(close: pd.Series, *, window: int) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / window,
        adjust=False,
        min_periods=window,
    ).mean()
    avg_loss = loss.ewm(
        alpha=1 / window,
        adjust=False,
        min_periods=window,
    ).mean()

    rs = avg_gain / avg_loss
    rsi = 100 - 100 / (1 + rs)
    rsi = rsi.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    return rsi.mask((avg_loss == 0) & (avg_gain == 0), 50.0)



def atr(
    data: pd.DataFrame,
    *,
    window: int,
) -> pd.Series:
    high = data["high"]
    low = data["low"]
    close = data["close"]
    prev_close = close.shift(1)

    true_range = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    return true_range.ewm(
        alpha=1 / window,
        adjust=False,
        min_periods=window,
    ).mean()


def mfi(
    data: pd.DataFrame,
    *,
    window: int,
) -> pd.Series:
    typical = (
        data["high"]
        + data["low"]
        + data["close"]
    ) / 3
    raw_flow = typical * data["volume"]

    direction = typical.diff()
    positive = raw_flow.where(direction > 0, 0.0)
    negative = raw_flow.where(direction < 0, 0.0)

    positive_sum = positive.rolling(window).sum()
    negative_sum = negative.rolling(window).sum()

    ratio = positive_sum / negative_sum
    mfi = 100 - 100 / (1 + ratio)
    mfi = mfi.mask(
        (negative_sum == 0) & (positive_sum > 0),
        100.0,
    )
    return mfi.mask(
        (negative_sum == 0) & (positive_sum == 0),
        50.0,
    )


def ichimoku_components(
    data: pd.DataFrame, *, windows: tuple[int, int, int]
) -> pd.DataFrame:
    """Return undisplaced Ichimoku values at the dates they become available.

    Use actual bar highs and lows where available. Close-only chart callers
    supply ranges derived from closes, which are an approximation.
    """
    tenkan_n, kijun_n, senkou_b_n = windows
    high, low = data["high"], data["low"]

    tenkan = (
        high.rolling(tenkan_n).max()
        + low.rolling(tenkan_n).min()
    ) / 2
    kijun = (
        high.rolling(kijun_n).max()
        + low.rolling(kijun_n).min()
    ) / 2

    senkou_a = (tenkan + kijun) / 2
    senkou_b = (
        high.rolling(senkou_b_n).max()
        + low.rolling(senkou_b_n).min()
    ) / 2

    return pd.DataFrame({
        "tenkan": tenkan,
        "kijun": kijun,
        "senkou_a": senkou_a,
        "senkou_b": senkou_b,
    })
