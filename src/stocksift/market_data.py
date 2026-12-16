"""Shared CSV ingestion and normalization for stock price histories."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

FileInput = str | Path | list[str | Path] | tuple[str | Path, ...]


def normalize_ticker(value: object) -> str:
    return str(value).zfill(6)


def normalize_tickers(values: pd.Series) -> pd.Series:
    return values.astype("string").str.zfill(6)


def normalize_price_tickers(prices: pd.DataFrame, *, date_col: str) -> pd.DataFrame:
    return prices.rename(columns={
        column: normalize_ticker(column) for column in prices if column != date_col
    })


def prepare_prices(prices: pd.DataFrame, *, date_col: str) -> pd.DataFrame:
    """Normalize ticker columns and return one sorted row per price date."""
    data = normalize_price_tickers(prices, date_col=date_col)
    data[date_col] = pd.to_datetime(data[date_col], errors="raise")
    return data.sort_values(date_col).drop_duplicates(date_col, keep="last")


def read_ticker_names(
    ticker_name_csv: str | Path,
    *,
    data_root: str | Path | None = None,
    ticker_col: str = "종목코드",
    name_col: str = "종목명",
) -> pd.Series:
    """Read the existing EUC-KR ticker-name CSV format."""
    root = Path.cwd() if data_root is None else Path(data_root).expanduser().resolve()
    names = pd.read_csv(root / ticker_name_csv, encoding="euc-kr")
    return names.set_index(ticker_col)[name_col]


def _resolve_files(
    files: str | Path | list[str | Path] | tuple[str | Path, ...],
    *,
    data_root: str | Path | None = None,
) -> list[Path]:
    """Resolve one explicit file, one ``*`` pattern, or explicit file list."""
    root = Path.cwd() if data_root is None else Path(data_root).expanduser().resolve()

    if isinstance(files, (str, Path)):
        names = [str(files)]
        pattern = "*" in names[0]
    elif isinstance(files, (list, tuple)):
        if not files:
            raise ValueError("at least one input file is required")
        names = [str(file) for file in files]
        pattern = False
        if any("*" in name for name in names):
            raise ValueError("wildcard patterns cannot be used in an explicit file list")
    else:
        raise TypeError("files must be a path, pattern, list, or tuple")

    if any(char in name for name in names for char in ("?", "[", "]")):
        raise ValueError("only '*' is supported as a wildcard")

    if pattern:
        if Path(names[0]).expanduser().is_absolute():
            raise ValueError("wildcard patterns must be relative to data_root")
        paths = sorted(
            [
                path.resolve()
                for path in root.glob(names[0])
                if path.is_file() and path.suffix.lower() == ".csv"
            ],
            key=lambda path: path.name,
        )
        if not paths:
            raise FileNotFoundError(
                f"no CSV files match pattern {names[0]!r} under {root}"
            )
        print(f"INFO: matched {len(paths)} files:")
        for path in paths:
            print(f"  - {path.name}")
    else:
        paths = []
        for name in names:
            path = Path(name).expanduser()
            path = path if path.is_absolute() else root / path
            path = path.resolve()
            if not path.is_file():
                raise FileNotFoundError(f"input file not found: {path}")
            if path.suffix.lower() != ".csv":
                raise ValueError(f"input file must be CSV: {path.name}")
            paths.append(path)

    if len(set(paths)) != len(paths):
        raise ValueError("duplicate input files are not allowed")

    return paths


def _overlap_dates(
    old_dates: pd.Series | pd.Index,
    new_dates: pd.Series | pd.Index,
) -> tuple[pd.DatetimeIndex, pd.Timestamp, pd.Timestamp]:
    """Return common dates within the old-end/new-start boundary."""
    old_dates = pd.DatetimeIndex(pd.Index(old_dates).dropna().unique()).sort_values()
    new_dates = pd.DatetimeIndex(pd.Index(new_dates).dropna().unique()).sort_values()

    old_end = old_dates.max()
    new_start = new_dates.min()

    if new_start > old_end:
        return pd.DatetimeIndex([]), old_end, new_start

    overlap = old_dates.intersection(new_dates).sort_values()
    overlap = overlap[(overlap >= new_start) & (overlap <= old_end)]
    return overlap, old_end, new_start


def _consolidate_long(
    datasets: list[tuple[Path, pd.DataFrame]],
    *,
    ticker_col: str,
    date_col: str,
    value_cols: list[str],
    min_check_dates: int = 10,
    max_check_dates: int = 20,
    tolerance: float = 0.0,
    failure_log: list[dict] | None = None,
) -> pd.DataFrame:
    """Consolidate normalized long histories after boundary consistency checks."""
    if min_check_dates < 1:
        raise ValueError("min_check_dates must be at least 1")
    if max_check_dates < min_check_dates:
        raise ValueError(
            "max_check_dates must be greater than or equal to min_check_dates"
        )
    if tolerance < 0:
        raise ValueError("tolerance must be non-negative")
    if not value_cols:
        raise ValueError("at least one value column is required")
    if failure_log is None:
        failure_log = []

    prepared = []
    for path, frame in datasets:
        if frame.empty:
            raise ValueError(f"input file contains no usable data: {path.name}")
        data = frame.copy()
        data[date_col] = pd.to_datetime(data[date_col], errors="raise")
        data[ticker_col] = normalize_tickers(data[ticker_col])
        data = (
            data.sort_values([ticker_col, date_col])
            .drop_duplicates([ticker_col, date_col], keep="last")
        )
        prepared.append(
            (path, data, data[date_col].min(), data[date_col].max())
        )

    max_dates = pd.Series([item[3] for item in prepared])
    duplicated = max_dates[max_dates.duplicated(keep=False)]
    if not duplicated.empty:
        date = duplicated.iloc[0]
        count = int((max_dates == date).sum())
        raise ValueError(
            f"multiple files have the same max date: {date.date()} ({count} files)"
        )

    prepared.sort(key=lambda item: item[3])
    current = prepared[0][1].copy()
    keys = [ticker_col, date_col]

    for i in range(1, len(prepared)):
        previous_path, previous, _, _ = prepared[i - 1]
        new_path, newer, _, _ = prepared[i]

        file_overlap, old_end, new_start = _overlap_dates(
            previous[date_col],
            newer[date_col],
        )
        n_file_overlap = len(file_overlap)
        if n_file_overlap < min_check_dates:
            raise ValueError(
                f"insufficient file overlap between {previous_path.name} and "
                f"{new_path.name}: {n_file_overlap} common dates; at least "
                f"{min_check_dates} required "
                f"(old_end={old_end.date()}, new_start={new_start.date()})"
            )

        old_tickers = set(current[ticker_col].dropna())
        new_tickers = set(newer[ticker_col].dropna())
        common_tickers = sorted(old_tickers & new_tickers)

        if not common_tickers:
            raise ValueError(
                f"no common tickers between {previous_path.name} and {new_path.name}"
            )

        insufficient_tickers = set()
        failed_tickers = set()
        no_comparable_tickers = set()

        for ticker in common_tickers:
            old_ticker = current.loc[current[ticker_col] == ticker]
            new_ticker = newer.loc[newer[ticker_col] == ticker]
            ticker_overlap, ticker_old_end, ticker_new_start = _overlap_dates(
                old_ticker[date_col],
                new_ticker[date_col],
            )

            common_details = {
                "ticker": ticker,
                "previous_file": previous_path.name,
                "new_file": new_path.name,
                "file_old_end": old_end.date().isoformat(),
                "file_new_start": new_start.date().isoformat(),
                "file_overlap_dates": n_file_overlap,
                "ticker_old_end": ticker_old_end.date().isoformat(),
                "ticker_new_start": ticker_new_start.date().isoformat(),
                "ticker_overlap_dates": len(ticker_overlap),
                "min_check_dates": min_check_dates,
                "max_check_dates": max_check_dates,
                "tolerance": tolerance,
            }

            if len(ticker_overlap) < min_check_dates:
                insufficient_tickers.add(ticker)
                failure_log.append({
                    **common_details,
                    "reason": "insufficient_overlap",
                    "checked_dates": 0,
                    "compared_values": 0,
                    "failed_values": 0,
                    "failed_columns": {},
                })
                continue

            n_check = min(len(ticker_overlap), max_check_dates)
            check_dates = ticker_overlap[-n_check:]
            left = old_ticker.loc[
                old_ticker[date_col].isin(check_dates),
                keys + value_cols,
            ]
            right = new_ticker.loc[
                new_ticker[date_col].isin(check_dates),
                keys + value_cols,
            ]
            compared = left.merge(
                right,
                on=keys,
                suffixes=("_old", "_new"),
            )

            ticker_compared = 0
            ticker_failed = 0
            failed_columns = {}
            for column in value_cols:
                old = pd.to_numeric(
                    compared[f"{column}_old"],
                    errors="raise",
                ).to_numpy(float)
                new = pd.to_numeric(
                    compared[f"{column}_new"],
                    errors="raise",
                ).to_numpy(float)
                valid = np.isfinite(old) & np.isfinite(new)
                old, new = old[valid], new[valid]
                if not len(old):
                    continue

                scale = np.maximum(np.abs(old), np.abs(new))
                rel_diff = np.divide(
                    np.abs(new - old),
                    scale,
                    out=np.zeros_like(scale),
                    where=scale != 0,
                )
                column_failed = int((rel_diff > tolerance).sum())
                ticker_compared += len(rel_diff)
                ticker_failed += column_failed
                if column_failed:
                    failed_columns[column] = column_failed

            if not ticker_compared:
                no_comparable_tickers.add(ticker)
                failure_log.append({
                    **common_details,
                    "reason": "no_comparable",
                    "checked_dates": n_check,
                    "compared_values": 0,
                    "failed_values": 0,
                    "failed_columns": {},
                })
                continue

            if ticker_failed:
                failed_tickers.add(ticker)
                failure_log.append({
                    **common_details,
                    "reason": "tolerance",
                    "checked_dates": n_check,
                    "compared_values": ticker_compared,
                    "failed_values": ticker_failed,
                    "failed_ratio": ticker_failed / ticker_compared,
                    "failed_columns": failed_columns,
                })

        restart_tickers = (
            insufficient_tickers
            | failed_tickers
            | no_comparable_tickers
        )

        if restart_tickers:
            print(
                f"WARNING: {previous_path.name} -> {new_path.name}: "
                f"{len(restart_tickers)}/{len(common_tickers)} common tickers "
                "restarted; older history discarded for those tickers."
            )
        else:
            print(
                f"INFO: {previous_path.name} -> {new_path.name}: "
                f"{len(common_tickers)} common tickers merged successfully."
            )

        old_keep = current.loc[
            ~current[ticker_col].isin(restart_tickers)
        ]
        current = (
            pd.concat([old_keep, newer], ignore_index=True)
            .sort_values(keys)
            .drop_duplicates(keys, keep="last")
        )

    return current.sort_values(keys).reset_index(drop=True)


def save_result(
    result: pd.DataFrame,
    output: str | Path,
    data_root: str | Path | None,
) -> None:
    root = Path.cwd() if data_root is None else Path(data_root).expanduser().resolve()
    output_path = Path(output).expanduser()
    output_path = output_path if output_path.is_absolute() else root / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(output_path, index=False, date_format="%Y-%m-%d")


def consolidate_prices(
    files: FileInput,
    *,
    date_col: str = "date",
    data_root: str | Path | None = None,
    min_check_dates: int = 10,
    max_check_dates: int = 20,
    tolerance: float = 0.0,
    failure_log: list[dict] | None = None,
) -> pd.DataFrame:
    """Consolidate wide price CSV histories through a shared long form."""
    paths = _resolve_files(files, data_root=data_root)
    ticker_col, value_col = "ticker", "price"
    datasets = []

    for path in paths:
        frame = pd.read_csv(path, dtype={date_col: "string"})
        if date_col not in frame.columns:
            raise ValueError(
                f"price file is missing date column {date_col!r}: {path.name}"
            )
        frame = normalize_price_tickers(frame, date_col=date_col)
        if frame.columns.duplicated().any():
            raise ValueError(
                "price file has duplicate ticker columns after normalization: "
                f"{path.name}"
            )
        long = frame.melt(
            id_vars=[date_col],
            var_name=ticker_col,
            value_name=value_col,
        ).dropna(subset=[value_col])
        datasets.append((path, long))

    long_result = _consolidate_long(
        datasets,
        ticker_col=ticker_col,
        date_col=date_col,
        value_cols=[value_col],
        min_check_dates=min_check_dates,
        max_check_dates=max_check_dates,
        tolerance=tolerance,
        failure_log=failure_log,
    )
    result = (
        long_result.pivot(index=date_col, columns=ticker_col, values=value_col)
        .sort_index()
        .sort_index(axis=1)
        .reset_index()
    )
    result.columns.name = None
    return result
