"""Preprocessing: imputation, encoding and scaling.

The rules that keep this correct on unknown data: encoding applies to
categorical columns only, scaling applies to numeric columns only, and a column
that does not fit is skipped with a stated reason instead of being forced
through the wrong transform.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import cleaning, config, profiling


@dataclass
class PreprocessStep:
    method: str
    columns: list[str] = field(default_factory=list)
    detail: str = ""
    rows_before: int = 0
    rows_after: int = 0

    def to_dict(self) -> dict:
        return {
            "Method": self.method,
            "Column(s)": ", ".join(self.columns),
            "Detail": self.detail,
            "Shape": f"{self.rows_before} x ? -> {self.rows_after} rows",
        }


@dataclass
class PreparedResult:
    df: pd.DataFrame
    steps: list[PreprocessStep]
    skipped: list[tuple[str, str]]  # (column, reason)

    @property
    def log_rows(self) -> list[dict]:
        return [step.to_dict() for step in self.steps]


# --- individual techniques ------------------------------------------------

def impute(df: pd.DataFrame, columns: list[str], strategy: str) -> tuple[pd.DataFrame, PreprocessStep]:
    out, step = cleaning.fill_missing(df, columns, strategy)
    return out, PreprocessStep(
        "Missing data handling", columns,
        f"{strategy}; {step.cells_affected} cell(s) changed",
        len(df), len(out),
    )


def label_encode(df: pd.DataFrame, columns: list[str]) -> tuple[pd.DataFrame, PreprocessStep, list]:
    out = df.copy()
    encoded, skipped = [], []
    for col in columns:
        profile = profiling.profile_column(out[col])
        if profile.kind == profiling.NUMERIC and not profile.is_identifier:
            skipped.append((col, "already numeric"))
            continue
        categories = out[col].astype("string").fillna("<missing>")
        order = sorted(categories.dropna().unique())
        mapping = {value: index for index, value in enumerate(order)}
        out[col] = categories.map(mapping).astype("Int64")
        encoded.append(col)
    return out, PreprocessStep(
        "Label Encoding", encoded,
        f"{len(encoded)} column(s) mapped to integer codes (0 = first level in sorted order)",
        len(df), len(out),
    ), skipped


def one_hot_encode(
    df: pd.DataFrame,
    columns: list[str],
    max_cardinality: int = config.ONE_HOT_MAX_CARDINALITY,
    drop_first: bool = False,
) -> tuple[pd.DataFrame, PreprocessStep, list]:
    out = df.copy()
    encoded, skipped = [], []
    for col in columns:
        profile = profiling.profile_column(out[col])
        if profile.kind == profiling.NUMERIC and not profile.is_identifier:
            skipped.append((col, "numeric columns are not one-hot encoded"))
            continue
        if profile.n_unique > max_cardinality:
            skipped.append(
                (col, f"{profile.n_unique} categories exceeds the {max_cardinality} limit")
            )
            continue
        dummies = pd.get_dummies(
            out[col].astype("string").fillna("<missing>"),
            prefix=col, drop_first=drop_first, dtype=int,
        )
        out = pd.concat([out.drop(columns=[col]), dummies], axis=1)
        encoded.append(col)
    return out, PreprocessStep(
        "One-Hot Encoding", encoded,
        f"{len(encoded)} column(s) expanded into indicator columns",
        len(df), len(out),
    ), skipped


def scale(
    df: pd.DataFrame, columns: list[str], method: str
) -> tuple[pd.DataFrame, PreprocessStep, list]:
    out = df.copy()
    scaled, skipped = [], []
    for col in columns:
        numeric, rate = profiling.to_numeric(out[col])
        if rate < config.NUMERIC_PARSE_THRESHOLD:
            skipped.append((col, "not numeric"))
            continue
        series = numeric.astype("float64")
        if series.dropna().nunique() <= 1:
            skipped.append((col, "no variation to scale"))
            continue
        if method == "StandardScaler":
            mean, std = series.mean(), series.std(ddof=0)
            out[col] = (series - mean) / std if std else series - mean
            detail = f"mean-centred with unit variance (mean {mean:,.2f}, std {std:,.2f})"
        elif method == "MinMaxScaler":
            low, high = series.min(), series.max()
            span = high - low
            out[col] = (series - low) / span if span else series * 0
            detail = f"rescaled from [{low:,.2f}, {high:,.2f}] to [0, 1]"
        else:
            raise ValueError(f"Unknown scaler: {method}")
        scaled.append(col)
    return out, PreprocessStep(
        method, scaled, f"{len(scaled)} column(s); {detail if scaled else 'nothing scaled'}",
        len(df), len(out),
    ), skipped


# --- one call that runs the chosen configuration --------------------------

def build_prepared(
    df: pd.DataFrame,
    missing_strategy: str | None,
    missing_columns: list[str],
    label_columns: list[str],
    onehot_columns: list[str],
    scale_columns: list[str],
    scaler: str = "StandardScaler",
    drop_first: bool = False,
    max_cardinality: int = config.ONE_HOT_MAX_CARDINALITY,
) -> PreparedResult:
    """Run every selected technique in a safe order and collect the log."""
    steps: list[PreprocessStep] = []
    skipped: list[tuple[str, str]] = []
    work = df.copy()

    if missing_strategy and missing_columns:
        work, step = impute(work, missing_columns, missing_strategy)
        steps.append(step)

    # One-hot first: it removes the column, so it cannot clash with label
    # encoding on the same column.
    onehot_columns = [c for c in onehot_columns if c not in label_columns]
    if label_columns:
        work, step, reasons = label_encode(work, label_columns)
        steps.append(step)
        skipped.extend(reasons)
    if onehot_columns:
        work, step, reasons = one_hot_encode(work, onehot_columns, max_cardinality, drop_first)
        steps.append(step)
        skipped.extend(reasons)
    if scale_columns:
        work, step, reasons = scale(work, scale_columns, scaler)
        steps.append(step)
        skipped.extend(reasons)

    return PreparedResult(df=work, steps=steps, skipped=skipped)


def default_selection(df: pd.DataFrame) -> dict:
    """Sensible starting selection derived from the column kinds."""
    profile = profiling.profile_dataset(df)
    label = [
        c.name for c in profile.columns
        if c.kind in (profiling.CATEGORICAL, profiling.BOOLEAN)
        and 1 < c.n_unique <= config.ONE_HOT_MAX_CARDINALITY
        and not c.is_identifier
    ]
    onehot = [
        c.name for c in profile.columns
        if c.kind in (profiling.CATEGORICAL, profiling.BOOLEAN)
        and 1 < c.n_unique <= 8
        and not c.is_identifier
    ]
    numeric = [
        c.name for c in profile.columns
        if c.kind == profiling.NUMERIC and not c.is_identifier and not c.is_constant
    ]
    return {
        "label": [c for c in label if c not in onehot][:6],
        "onehot": onehot[:4],
        "scale": numeric[:6],
    }
