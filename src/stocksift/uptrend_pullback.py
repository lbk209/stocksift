"""Conditions and episode progression for the weekly MA pullback Profile."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from math import isclose
from typing import TYPE_CHECKING

import pandas as pd

from .technical_profile import STEPS

if TYPE_CHECKING:
    from .technical import TechnicalFeatures


@dataclass(frozen=True)
class TechnicalEvaluation:
    """Point-in-time results and the settings used to calculate them."""

    requested_as_of: pd.Timestamp
    effective_data_date: pd.Timestamp | None
    week_end: pd.Timestamp | None
    through: str
    config: dict
    stocks: pd.DataFrame
    steps: pd.DataFrame
    conditions: pd.DataFrame
    episodes: pd.DataFrame
    features: pd.DataFrame

    @property
    def profile_label(self) -> str:
        return self.config["labels"]["profile"]

    @property
    def intent_label(self) -> str:
        return self.config["labels"]["intents"][self.config["intent"]]

    @property
    def through_label(self) -> str:
        return self.config["labels"]["steps"][self.through]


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


def evaluate_pullback(
    history: TechnicalFeatures, config: dict, context: tuple[str, ...], through: str,
    names: dict[str, str],
) -> TechnicalEvaluation:
    criteria = {"context": tuple(_CONTEXT_CONDITIONS[key] for key in context),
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
        stocks.append({"ticker": ticker, "ticker_name": names.get(ticker), "stage": stage,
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
    labels = config["labels"]
    for table in (stock_table, episode_table):
        table["stage_label"] = table["stage"].map(labels["stages"])
        table["end_stage_label"] = table["end_stage"].map(labels["stages"])
    for table in (step_table, condition_table):
        table["step_label"] = table["step"].map(labels["steps"])
        table["outcome_label"] = table["outcome"].map(labels["outcomes"])
    condition_table["condition_label"] = condition_table["condition"].map(labels["conditions"])
    condition_table["role_label"] = condition_table["role"].map(labels["roles"])

    return TechnicalEvaluation(
        history.requested_as_of, history.effective_data_date, history.week_end, through, config,
        stock_table, step_table, condition_table, episode_table, history.values,
    )
