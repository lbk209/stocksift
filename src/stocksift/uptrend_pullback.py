"""Conditions and episode progression for the weekly MA pullback Profile."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isclose, isfinite
from numbers import Integral, Real
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from .indicators import sma
from .technical_result import TechnicalEvaluation, TechnicalFeatures, WeeklyPrices

if TYPE_CHECKING:
    from .technical import TechnicalAssessment

STEPS = ("context", "setup", "trigger", "confirmation", "invalidation")
STAGES = ("inactive", "awaiting_trigger", "triggered", "confirmed", "invalidated", "expired")
FEATURE_PARAMETERS = (
    "trend_period", "recovery_period", "slope_lookback", "rising_lookback", "drawdown_lookback",
)
PERIOD_PARAMETERS = (*FEATURE_PARAMETERS, "setup_validity_weeks", "confirmation_weeks",
                     "reporting_weeks")


def positive_period(value: object, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
        raise ValueError(f"{name} must be a positive integer")


def _calculate_features(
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


def ma_features(prices: WeeklyPrices, parameters: dict) -> TechnicalFeatures:
    """Calculate weekly MA and pullback Features from completed prices."""
    windows = {name: parameters[name] for name in FEATURE_PARAMETERS}
    for name, value in windows.items():
        positive_period(value, name)
    return prices.with_features(_calculate_features(prices.close, prices.sessions, **windows))


@dataclass(frozen=True)
class _Condition:
    id: str
    feature: str
    minimum: str | None = None
    maximum: str | None = None
    expected: bool | None = None


_CONTEXT_CONDITIONS = {
    "trend_slope": _Condition("trend_slope", "ma_slope", minimum="min_slope"),
    "trend_consistency": _Condition("trend_consistency", "ma_rising_ratio",
                                    minimum="min_rising_ratio"),
}
_PULLBACK_CONDITIONS = {
    "setup": (
        _Condition("pullback_drawdown", "drawdown", "min_drawdown", "max_drawdown"),
        _Condition("trend_proximity", "ma_distance", "min_distance", "max_distance"),
    ),
    "trigger": (_Condition("recovery_crossover", "ma_cross_up", expected=True),),
    "confirmation": (
        _Condition("recovery_persistence", "ma_above_periods", minimum="confirmation_weeks"),
    ),
    "invalidation": (
        _Condition("trend_deterioration", "ma_slope", maximum="invalidation_slope"),
        _Condition("trend_break", "ma_distance", maximum="invalidation_distance"),
    ),
}

def validate_config(config: dict, context: dict) -> None:
    parameters = config["parameters"]
    for key, value in parameters.items():
        if key in PERIOD_PARAMETERS:
            positive_period(value, key)
        elif not isinstance(value, Real) or isinstance(value, bool) or not isfinite(value):
            raise ValueError(f"{key} must be a finite number")
    for key in ("min_rising_ratio", "min_drawdown", "max_drawdown"):
        if not 0 <= parameters[key] <= 1:
            raise ValueError(f"{key} must be between 0 and 1")
    for low, high in (("min_drawdown", "max_drawdown"), ("min_distance", "max_distance")):
        if parameters[low] > parameters[high]:
            raise ValueError(f"{low} must be less than or equal to {high}")

    conditions = context.get("conditions")
    if not isinstance(conditions, list) or not conditions or any(
        not isinstance(key, str) or key not in _CONTEXT_CONDITIONS for key in conditions
    ):
        raise ValueError(f"Context {config['context']!r} must list supported trend conditions")
    active_conditions = set(conditions) | {c.id for group in _PULLBACK_CONDITIONS.values() for c in group}
    if missing := active_conditions - config["roles"].keys():
        raise ValueError(f"missing Condition roles: {', '.join(sorted(missing))}")


NOT_EVALUATED = "not_evaluated"
UNKNOWN = "unknown"
PASS = "pass"
FAIL = "fail"


@dataclass
class _Episode:
    setup_date: pd.Timestamp
    latest_setup_date: pd.Timestamp
    trigger_date: pd.Timestamp | None = None
    confirmation_date: pd.Timestamp | None = None
    ended_date: pd.Timestamp | None = None
    end_stage: str | None = None
    reason: str | None = None

    def finish(self, date: pd.Timestamp, stage: str | None, reason: str) -> str | None:
        self.ended_date, self.end_stage, self.reason = date, stage, reason
        return stage

    @property
    def stage(self) -> str | None:
        if self.ended_date is not None:
            return self.end_stage
        if self.confirmation_date is not None:
            return "confirmed"
        return "awaiting_trigger" if self.trigger_date is None else "triggered"


class _Review:
    """Condition and Step evidence for one ticker on one observation week."""

    def __init__(self, scopes, criteria, config, row):
        self.scopes = scopes
        self.criteria = criteria
        self.config = config
        self.row = row
        self.outcomes = dict.fromkeys(STEPS, NOT_EVALUATED)
        self.eligible: set[str] = set()
        self.evidence: dict[str, tuple] = {}

    def _condition(self, condition, reached):
        parameters = self.config["parameters"]
        role = self.config["roles"][condition.id]
        low = parameters.get(condition.minimum)
        high = parameters.get(condition.maximum)
        value = None
        outcome = NOT_EVALUATED
        if reached and role != "disabled":
            value = getattr(self.row, condition.feature, None)
            if pd.isna(value):
                outcome = UNKNOWN
            elif condition.expected is not None:
                outcome = PASS if value == condition.expected else FAIL
            else:
                # Computed decimal fractions can differ at an inclusive bound
                # by rounding error (for example 1 - 85 / 100).
                meets_min = low is None or value >= low or isclose(value, low, abs_tol=1e-12,
                                                                   rel_tol=0)
                meets_max = high is None or value <= high or isclose(value, high, abs_tol=1e-12,
                                                                     rel_tol=0)
                outcome = PASS if meets_min and meets_max else FAIL
        self.evidence[condition.id] = (
            condition.id, condition.feature, role, value, low, high, condition.expected, outcome,
        )
        return outcome if role == "required" else NOT_EVALUATED

    def check(self, step):
        if step not in self.scopes:
            return NOT_EVALUATED
        self.eligible.add(step)
        required = {self._condition(c, True) for c in self.criteria[step]} - {NOT_EVALUATED}
        decisive, fallback = (PASS, FAIL) if step == "invalidation" else (FAIL, PASS)
        if not required:
            if step in {"context", "setup"}:
                outcome = PASS if pd.notna(getattr(self.row, "close", None)) else UNKNOWN
            else:
                outcome = NOT_EVALUATED
        elif decisive in required:
            outcome = decisive
        elif UNKNOWN in required:
            outcome = UNKNOWN
        else:
            outcome = fallback
        self.outcomes[step] = outcome
        return outcome

    def condition_rows(self):
        for step in STEPS:
            for condition in self.criteria[step]:
                if condition.id not in self.evidence:
                    self._condition(condition, False)
                yield (step, *self.evidence[condition.id])


def _progress(episode, week, review, parameters, trigger_required, setup_match):
    """Advance one live episode after the current Context and Setup checks."""
    start = episode.trigger_date or episode.latest_setup_date
    elapsed = (week - start).days // 7
    waiting = episode.trigger_date is None
    limit = parameters["setup_validity_weeks" if waiting else "reporting_weeks"]
    if elapsed > limit:
        reason = "setup_window_elapsed" if waiting else "reporting_window_elapsed"
        return episode.finish(week, "expired", reason)

    invalidation = review.check("invalidation")
    if invalidation == PASS:
        reasons = [key for key, _, role, _, _, _, _, outcome in review.evidence.values()
                   if role == "required" and outcome == PASS
                   and key in {"trend_deterioration", "trend_break"}]
        return episode.finish(week, "invalidated", ", ".join(reasons))
    if invalidation == UNKNOWN:
        return episode.finish(week, None, "missing_invalidation_evidence")

    if waiting and elapsed > 0:
        trigger = review.check("trigger")
        if trigger == PASS:
            episode.trigger_date = week
        elif trigger == UNKNOWN:
            return episode.finish(week, None, "missing_trigger_evidence")
        elif setup_match is True:
            episode.latest_setup_date = week
        elif pd.isna(setup_match):
            return episode.finish(week, None, "missing_setup_refresh_evidence")

    if episode.trigger_date is not None and episode.confirmation_date is None:
        confirmation = review.check("confirmation")
        if confirmation == UNKNOWN:
            return episode.finish(week, None, "missing_confirmation_evidence")
        if confirmation in {PASS, FAIL}:
            elapsed_since_trigger = (week - episode.trigger_date).days // 7
            if review.row.ma_above_periods <= elapsed_since_trigger:
                return episode.finish(week, "invalidated", "recovery_interrupted")
            if confirmation == PASS:
                episode.confirmation_date = week

    if episode.stage == "awaiting_trigger" and not trigger_required:
        return None
    return episode.stage


def _replay(rows, criteria, config, scopes):
    parameters = config["parameters"]
    trigger_required = any(config["roles"][c.id] == "required" for c in criteria["trigger"])
    episode, uncertainty_until = None, None
    episodes = []
    for week, row in rows:
        if episode is not None and episode.ended_date is not None:
            episode = None
        review = _Review(scopes, criteria, config, row)
        context = review.check("context")
        setup = review.check("setup") if context == PASS else NOT_EVALUATED
        has_close = row is not None and pd.notna(row.close)
        setup_match = pd.NA
        if "setup" in scopes and has_close:
            if context == FAIL or setup == FAIL:
                setup_match = False
            elif setup == PASS:
                setup_match = True

        if episode is None and setup_match is True:
            episode = _Episode(week, week)
            episodes.append(episode)
            uncertainty_until = None

        if episode is not None:
            stage = _progress(episode, week, review, parameters, trigger_required, setup_match)
            setup_pending = episode.stage == "awaiting_trigger"
            if episode.ended_date is not None and stage is None:
                setup_pending = pd.NA
                cutoff = (
                    episode.trigger_date + pd.Timedelta(weeks=parameters["reporting_weeks"])
                    if episode.trigger_date is not None
                    else week + pd.Timedelta(weeks=parameters["setup_validity_weeks"]
                                             + parameters["reporting_weeks"])
                )
                uncertainty_until = cutoff
        else:
            uncertain = uncertainty_until is not None and week <= uncertainty_until
            stage = "inactive" if setup_match is False and not uncertain else None
            setup_pending = False if stage == "inactive" else pd.NA

    if "invalidation" not in scopes:
        stage = None
    trigger_outcome = review.outcomes["trigger"]
    new_trigger = trigger_outcome == PASS if trigger_outcome in {PASS, FAIL} else pd.NA
    return review, stage, setup_match, setup_pending, new_trigger, episode, episodes


_EPISODE_COLUMNS = list(_Episode.__dataclass_fields__)
_STOCK_COLUMNS = [
    "ticker", "ticker_name", "stage", "data_date", "current_setup_match", "valid_setup_episode",
    "trigger_event", *_EPISODE_COLUMNS,
]
_CONDITION_COLUMNS = [
    "ticker", "step", "condition", "feature", "role", "value", "minimum", "maximum", "expected",
    "outcome",
]


def evaluate(
    assessment: TechnicalAssessment, config: dict, context: dict, through: str,
    as_of: str | pd.Timestamp | None,
) -> TechnicalEvaluation:
    history = ma_features(assessment._weekly_prices(as_of), config["parameters"])
    criteria = {"context": tuple(_CONTEXT_CONDITIONS[key] for key in context["conditions"]),
                **_PULLBACK_CONDITIONS}
    scopes = STEPS[:STEPS.index(through) + 1]
    stocks, steps, conditions, episodes = [], [], [], []
    grouped = dict(iter(history.values.groupby(level="ticker", sort=False)))
    for ticker in history.tickers:
        table = grouped.get(ticker)
        rows = ((row.Index[0], row) for row in table.itertuples()) if table is not None else (
            (None, None),
        )
        review, stage, match, pending, trigger, current, all_episodes = _replay(
            rows, criteria, config, scopes
        )
        episode_fields = asdict(current) if current is not None else {}
        stocks.append({"ticker": ticker, "ticker_name": assessment.ticker_names.get(ticker), "stage": stage,
                       "data_date": getattr(review.row, "data_date", None),
                       "current_setup_match": match, "valid_setup_episode": pending,
                       "trigger_event": trigger, **episode_fields})
        steps.extend((ticker, step, step in review.eligible, review.outcomes[step]) for step in STEPS)
        conditions.extend((ticker, *entry) for entry in review.condition_rows())
        episodes.extend({"ticker": ticker, "stage": episode.stage, **asdict(episode)}
                        for episode in all_episodes)

    stock_table = pd.DataFrame(stocks, columns=_STOCK_COLUMNS)
    for column in ("current_setup_match", "valid_setup_episode", "trigger_event"):
        stock_table[column] = stock_table[column].astype("boolean")
    episode_table = pd.DataFrame(episodes, columns=["ticker", "stage", *_EPISODE_COLUMNS])
    if "invalidation" not in scopes:
        episode_table["stage"] = None
    elif config["roles"]["recovery_crossover"] != "required":
        episode_table.loc[episode_table["stage"].eq("awaiting_trigger"), "stage"] = None

    for column in ("setup_date", "latest_setup_date", "trigger_date", "confirmation_date",
                   "ended_date"):
        stock_table[column] = pd.to_datetime(stock_table[column])
        episode_table[column] = pd.to_datetime(episode_table[column])
    stock_table["data_date"] = pd.to_datetime(stock_table["data_date"])

    step_table = pd.DataFrame(steps, columns=["ticker", "step", "eligible", "outcome"])
    condition_table = pd.DataFrame(conditions, columns=_CONDITION_COLUMNS)
    parameters = config["parameters"]
    return TechnicalEvaluation(
        history.requested_as_of, history.effective_data_date, history.week_end, through, config,
        stock_table, step_table, condition_table, episode_table, history.values,
        price_indicators={"trend_sma": f"Trend SMA {parameters['trend_period']}",
                          "recovery_sma": f"Recovery SMA {parameters['recovery_period']}"},
    )
