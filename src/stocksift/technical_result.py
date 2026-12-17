"""Shared price history and results for technical Profiles."""

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class TechnicalFeatures:
    """Weekly Feature history indexed by Friday week end and ticker."""

    requested_as_of: pd.Timestamp
    effective_data_date: pd.Timestamp | None
    week_end: pd.Timestamp | None
    tickers: tuple[str, ...]
    values: pd.DataFrame


@dataclass(frozen=True)
class WeeklyPrices:
    requested_as_of: pd.Timestamp
    tickers: tuple[str, ...]
    close: pd.DataFrame
    sessions: pd.Series

    def with_features(self, values: pd.DataFrame) -> TechnicalFeatures:
        observed = self.sessions.dropna()
        return TechnicalFeatures(
            requested_as_of=self.requested_as_of,
            effective_data_date=observed.iloc[-1] if len(observed) else None,
            week_end=self.close.index[-1] if len(self.close.index) else None,
            tickers=self.tickers,
            values=values,
        )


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


def add_result_labels(result: TechnicalEvaluation) -> None:
    """Add display columns to tables freshly produced by an implementation."""
    labels = result.config["labels"]
    for table in (result.stocks, result.episodes):
        table["stage_label"] = table["stage"].map(labels["stages"])
        if "end_stage" in table:
            table["end_stage_label"] = table["end_stage"].map(labels["stages"])
    for table in (result.steps, result.conditions):
        table["step_label"] = table["step"].map(labels["steps"])
        table["outcome_label"] = table["outcome"].map(labels["outcomes"])
    result.conditions["condition_label"] = result.conditions["condition"].map(labels["conditions"])
    result.conditions["role_label"] = result.conditions["role"].map(labels["roles"])
