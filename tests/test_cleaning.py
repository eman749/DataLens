"""Cleaning operations: each one changes what it says it changes, and the log
is enough to reproduce the result."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src import cleaning


def test_mean_fill_only_touches_missing_cells(messy_df):
    out, step = cleaning.fill_missing(messy_df, ["amount"], "Mean")
    assert out["amount"].isna().sum() == 0
    assert step.cells_affected == 1
    assert step.rows_after == step.rows_before


def test_mode_fill_on_text_column(messy_df):
    out, _ = cleaning.fill_missing(messy_df, ["group"], "Mode")
    assert out["group"].isna().sum() == 0


def test_mean_strategy_falls_back_to_mode_for_text(messy_df):
    out, step = cleaning.fill_missing(messy_df, ["group"], "Mean")
    assert out["group"].isna().sum() == 0
    assert "not numeric" in step.detail


def test_drop_rows_and_drop_column(messy_df):
    out, step = cleaning.fill_missing(messy_df, ["amount"], "Drop rows")
    assert len(out) == len(messy_df) - 1
    assert step.rows_after == len(out)

    out2, _ = cleaning.fill_missing(messy_df, ["notes"], "Drop column")
    assert "notes" not in out2.columns


def test_duplicates_are_removed(messy_df):
    doubled = pd.concat([messy_df, messy_df.head(3)], ignore_index=True)
    out, step = cleaning.remove_duplicates(doubled)
    assert len(out) == len(messy_df)
    assert step.cells_affected == 3


def test_placeholder_tokens_become_missing(messy_df):
    out, step = cleaning.replace_missing_tokens(messy_df, ["notes"], ["unknown", "N/A", "-"])
    assert out["notes"].isna().sum() >= 3
    assert step.cells_affected >= 3


def test_standardize_text_collapses_case_and_space_variants(messy_df):
    before = messy_df["group"].nunique(dropna=True)
    out, _ = cleaning.standardize_text(messy_df, ["group"], case="lower case")
    assert out["group"].nunique(dropna=True) < before


def test_convert_column_to_numeric_and_datetime(messy_df):
    out, step = cleaning.convert_column(messy_df, "amount", "Numeric")
    assert pd.api.types.is_float_dtype(out["amount"])
    assert step.cells_affected == messy_df["amount"].notna().sum()

    out2, _ = cleaning.convert_column(messy_df, "when", "Datetime")
    assert pd.api.types.is_datetime64_any_dtype(out2["when"])


def test_outliers_detected_and_clipped(messy_df):
    detected = cleaning.detect_outliers(messy_df, ["amount"])
    assert detected["amount"]["count"] >= 1
    clipped, _ = cleaning.handle_outliers(messy_df, ["amount"], "Clip to bounds")
    assert clipped["amount"].max() < messy_df["amount"].max()

    removed, step = cleaning.handle_outliers(messy_df, ["amount"], "Remove rows")
    assert len(removed) < len(messy_df)
    assert step.cells_affected >= 1

    flagged, _ = cleaning.handle_outliers(messy_df, ["amount"], "Flag in new column")
    assert "amount_is_outlier" in flagged.columns


def test_replay_reproduces_the_same_frame(messy_df):
    first, step_one = cleaning.standardize_text(messy_df, ["group"], case="lower case")
    second, step_two = cleaning.fill_missing(first, ["amount"], "Median")
    replayed = cleaning.replay(cleaning.replay(messy_df, step_one), step_two)
    pd.testing.assert_frame_equal(second, replayed)


def test_missing_summary_sorts_worst_first(messy_df):
    summary = cleaning.missing_summary(messy_df)
    assert summary.iloc[0]["Missing"] >= summary.iloc[-1]["Missing"]
