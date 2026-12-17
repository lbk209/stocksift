"""Compare and visualize saved technical evaluations."""

from collections import defaultdict
from dataclasses import dataclass

import pandas as pd
from plotly.graph_objects import Figure

from .charts import _slice_period, _ticker_label, plot_price_chart
from .market_data import normalize_ticker
from .technical_result import TechnicalEvaluation


@dataclass(frozen=True)
class TechnicalComparison:
    """Count deltas, changed stock Stages or membership, and changed settings."""

    steps: pd.DataFrame
    stages: pd.DataFrame
    stocks: pd.DataFrame
    settings: pd.DataFrame


def _compare_counts(
    original: pd.DataFrame, modified: pd.DataFrame, keys: list[str], labels: list[str],
) -> pd.DataFrame:
    result = original.merge(modified, on=keys, how="outer", suffixes=("_original", "_modified"))
    for label in labels:
        result[label] = result.pop(f"{label}_modified").combine_first(result.pop(f"{label}_original"))
    result["original"] = result.pop("stocks_original").fillna(0).astype(int)
    result["modified"] = result.pop("stocks_modified").fillna(0).astype(int)
    result["delta"] = result["modified"] - result["original"]
    return result


def _comparison_settings(result: TechnicalEvaluation) -> dict:
    settings = {("evaluation", key): getattr(result, key) for key in (
        "requested_as_of", "effective_data_date", "week_end", "through",
    )}
    settings.update({("profile", key): result.config[key]
                     for key in ("id", "implementation", "context", "intent")})
    for group in ("parameters", "roles"):
        settings.update({(group, key): value for key, value in result.config[group].items()})
    return settings


def compare(original: TechnicalEvaluation, modified: TechnicalEvaluation) -> TechnicalComparison:
    """Compare two evaluations by stable IDs, with deltas computed as modified minus original."""
    before, after = original.summary(), modified.summary()
    steps = _compare_counts(before.steps, after.steps, ["step", "eligible", "outcome"],
                            ["step_label", "outcome_label"])
    stages = _compare_counts(before.stages, after.stages, ["stage"], ["stage_label"])

    columns = ["ticker", "stage", "stage_label"]
    rows = original.stocks[columns].merge(
        modified.stocks[columns], on="ticker", how="outer", indicator="population",
        suffixes=("_original", "_modified"), validate="one_to_one",
    )
    stage_a, stage_b = rows["stage_original"], rows["stage_modified"]
    same_stage = stage_a.eq(stage_b).fillna(False) | (stage_a.isna() & stage_b.isna())
    stocks = rows.loc[rows["population"].ne("both") | ~same_stage].reset_index(drop=True)

    old_settings, new_settings = _comparison_settings(original), _comparison_settings(modified)
    changes = []
    for key in sorted(old_settings.keys() | new_settings.keys()):
        before_value, after_value = old_settings.get(key), new_settings.get(key)
        if before_value != after_value or key not in old_settings or key not in new_settings:
            changes.append((*key, before_value, after_value))
    settings = pd.DataFrame(changes, columns=["group", "setting", "original", "modified"])
    return TechnicalComparison(steps, stages, stocks, settings)


def _episode_events(result: TechnicalEvaluation, ticker: str, dates: pd.Index) -> dict:
    labels = result.config["labels"]
    episodes = result.episodes.loc[result.episodes["ticker"].eq(ticker)]
    events = defaultdict(list)
    for episode in episodes.itertuples(index=False):
        for step, label in labels["steps"].items():
            date = getattr(episode, f"{step}_date", None)
            if not pd.isna(date) and date in dates:
                events[date].append(label)
        latest = getattr(episode, "latest_setup_date", None)
        if "setup" in labels["steps"] and not pd.isna(latest) and latest in dates:
            first = getattr(episode, "setup_date", None)
            if pd.isna(first) or latest != first:
                events[latest].append(f"Latest {labels['steps']['setup']}")
        ended = getattr(episode, "ended_date", None)
        if not pd.isna(ended) and ended in dates:
            stage = getattr(episode, "end_stage", None)
            events[ended].append(labels["stages"].get(stage, "Episode ended"))
    return events


def review(result: TechnicalEvaluation, ticker: str | int, *, period: str = "6M") -> Figure:
    """Chart one stock's saved closes, price Indicators, and episode events."""
    ticker = normalize_ticker(ticker)
    stock = result.stocks.loc[result.stocks["ticker"].eq(ticker)]
    if stock.empty:
        raise ValueError(f"ticker {ticker!r} is absent from this evaluation")
    if "close" not in result.features or "ticker" not in result.features.index.names:
        raise ValueError("this evaluation has no price Feature history")
    if ticker not in result.features.index.get_level_values("ticker"):
        raise ValueError(f"ticker {ticker!r} has no price Feature history in this evaluation")
    history = result.features.xs(ticker, level="ticker").sort_index()
    visible = _slice_period(history, period=period)
    if not visible["close"].notna().any():
        raise ValueError(f"ticker {ticker!r} has no observed closes in this review period")

    wide = visible[["close"]].rename(columns={"close": ticker}).rename_axis("date").reset_index()
    chart = plot_price_chart(wide, ticker, freq="W" if history.index.name == "week_end" else "D",
                             indicators=())
    # Chart construction drops missing closes. Restore the evaluation's full grid for all traces.
    chart.data[0].update(x=visible.index, y=visible["close"], connectgaps=False)
    for column, label in result.price_indicators.items():
        chart.add_scatter(x=visible.index, y=visible[column], name=label, mode="lines", connectgaps=False)

    events = _episode_events(result, ticker, visible.index)
    points = []
    for date, labels in sorted(events.items()):
        label = " · ".join(dict.fromkeys(labels))
        price = visible.at[date, "close"]
        if pd.isna(price):
            chart.add_annotation(x=date, y=1, yref="paper", text=label, showarrow=True)
        else:
            points.append((date, price, label))
    if points:
        dates, prices, labels = zip(*points)
        chart.add_scatter(x=dates, y=prices, text=labels, mode="markers", name="Episode events",
                          hovertemplate="%{text}<extra></extra>", marker={"size": 10, "color": "#7B47C7"})

    names = {ticker: stock.iloc[0].get("ticker_name")}
    title = f"{_ticker_label(ticker, names)} · {result.profile_label}"
    if result.effective_data_date is not None:
        title += f" · data through {result.effective_data_date:%Y-%m-%d}"
    chart.update_layout(title_text=title, margin_t=65)
    return chart
