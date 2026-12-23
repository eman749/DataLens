"""Descriptive statistics, frequencies, groupings and relationship tests.

Everything works from values, never from column names, and returns plain
DataFrames or dicts so results can be rendered, exported or embedded in a
report without the UI being involved.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from src import config, profiling


def _numeric(series: pd.Series) -> pd.Series:
    return profiling.to_numeric(series)[0]


def numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if profiling.profile_column(df[c]).is_numeric]


# --- descriptive statistics ----------------------------------------------

def describe_series(series: pd.Series) -> dict:
    """Mean, median, mode, std, min, max and friends for one column."""
    clean = series.dropna()
    numeric = _numeric(series).dropna() if profiling.profile_column(series).is_numeric else pd.Series(dtype=float)
    modes = clean.mode(dropna=True)
    result = {
        "count": int(clean.shape[0]),
        "missing": int(series.isna().sum()),
        "missing_pct": float(series.isna().mean() * 100) if len(series) else 0.0,
        "unique": int(clean.nunique()),
        "mode": modes.iloc[0] if not modes.empty else None,
    }
    if not numeric.empty:
        q1, q3 = numeric.quantile(0.25), numeric.quantile(0.75)
        iqr = q3 - q1
        result.update(
            {
                "mean": float(numeric.mean()),
                "median": float(numeric.median()),
                "std": float(numeric.std(ddof=1)) if len(numeric) > 1 else 0.0,
                "min": float(numeric.min()),
                "max": float(numeric.max()),
                "q1": float(q1),
                "q3": float(q3),
                "iqr": float(iqr),
                "skew": float(numeric.skew()) if len(numeric) > 2 else 0.0,
                "outliers": int(
                    (
                        (numeric < q1 - config.IQR_FACTOR * iqr)
                        | (numeric > q3 + config.IQR_FACTOR * iqr)
                    ).sum()
                ),
            }
        )
    return result


def descriptive_table(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """One row per column with the statistics the spec asks for."""
    columns = columns if columns is not None else list(df.columns)
    rows = []
    for col in columns:
        s = describe_series(df[col])
        rows.append(
            {
                "Column": col,
                "Count": s["count"],
                "Missing": s["missing"],
                "Missing %": round(s["missing_pct"], 2),
                "Unique": s["unique"],
                "Mean": s.get("mean"),
                "Median": s.get("median"),
                "Mode": s["mode"],
                "Std": s.get("std"),
                "Min": s.get("min"),
                "Q1": s.get("q1"),
                "Q3": s.get("q3"),
                "Max": s.get("max"),
                "Skew": s.get("skew"),
                "Outliers (IQR)": s.get("outliers", 0),
            }
        )
    out = pd.DataFrame(rows, columns=["Column", "Count", "Missing", "Missing %", "Unique", "Mean", "Median", "Mode", "Std", "Min", "Q1", "Q3", "Max", "Skew", "Outliers (IQR)"])
    for col in ("Mean", "Median", "Std", "Min", "Q1", "Q3", "Max", "Skew"):
        out[col] = pd.to_numeric(out[col], errors="coerce").round(3)
    return out


def mode_of(series: pd.Series):
    modes = series.dropna().mode()
    return modes.iloc[0] if not modes.empty else None


# --- frequency tables -----------------------------------------------------

def frequency_table(
    series: pd.Series, top_n: int | None = None, dropna: bool = True
) -> pd.DataFrame:
    """Value counts with percentages, most common first."""
    counts = series.value_counts(dropna=dropna)
    total = int(counts.sum())
    if top_n:
        counts = counts.head(top_n)
    out = pd.DataFrame(
        {
            "Value": counts.index.astype(str),
            "Count": counts.values,
            "Percent": (counts.values / total * 100).round(2) if total else 0.0,
        }
    )
    out["Cumulative %"] = out["Percent"].cumsum().round(2)
    return out.reset_index(drop=True)


def multivalue_table(df: pd.DataFrame, column: str, delimiter: str = ";") -> pd.DataFrame:
    """Explode an 'a;b;c' column so each token can be counted separately."""
    responses = df[column].dropna().astype(str).reset_index(drop=True)
    tokens = responses.str.split(delimiter, regex=False).explode().str.strip()
    tokens = tokens[tokens.ne("")]
    # Count a selection once per original response, even if repeated within a cell.
    tokens = tokens.rename("Option").reset_index().drop_duplicates(["index", "Option"])["Option"]
    counts = tokens.value_counts()
    total = int(counts.sum())
    return pd.DataFrame(
        {
            "Value": counts.index,
            "Count": counts.values,
            "Percent": (counts.values / total * 100).round(2) if total else 0.0,
            "Percent of responses": (counts.values / len(responses) * 100).round(2) if len(responses) else 0.0,
        }
    ).reset_index(drop=True)


# --- grouping -------------------------------------------------------------

AGGREGATIONS = ("mean", "median", "sum", "count", "min", "max", "std", "nunique")


def groupby_table(
    df: pd.DataFrame, by: list[str], values: list[str], aggs: list[str]
) -> pd.DataFrame:
    """Group by one or more columns and aggregate the chosen columns."""
    if not by or not values or not aggs:
        return pd.DataFrame()
    work = df.copy()
    for col in values:
        work[col] = _numeric(work[col])
    for col in by:
        # Preserve missing groups consistently across Pandas versions.
        work[col] = work[col].astype("string")
    grouped = work.groupby(by, dropna=False)[values].agg(aggs)
    if isinstance(grouped.columns, pd.MultiIndex):
        grouped.columns = [f"{value} ({agg})" for value, agg in grouped.columns]
    grouped = grouped.reset_index()
    sort_col = grouped.columns[-1]
    return grouped.sort_values(sort_col, ascending=False).reset_index(drop=True)


def crosstab_table(
    df: pd.DataFrame, row: str, column: str, normalize: str | None = None
) -> pd.DataFrame:
    if row == column:
        return pd.DataFrame()
    rows = df[row].astype(str)
    columns = df[column].astype(str)
    if normalize:
        table = pd.crosstab(rows, columns, normalize=normalize) * 100
        return table.round(2)
    return pd.crosstab(rows, columns)


# --- correlation ----------------------------------------------------------

def correlation_matrix(
    df: pd.DataFrame, columns: list[str] | None = None, method: str = "pearson"
) -> pd.DataFrame:
    """Correlation over numeric columns, skipping constants."""
    columns = numeric_columns(df) if columns is None else columns
    if not columns:
        return pd.DataFrame()
    numeric = pd.DataFrame({col: _numeric(df[col]) for col in columns}, index=df.index)
    numeric = numeric.loc[:, numeric.nunique(dropna=True) > 1]
    if numeric.shape[1] < 2:
        return pd.DataFrame()
    return numeric.corr(method=method.lower()).round(3)


def strength_label(value: float) -> str:
    magnitude = abs(value)
    direction = "positive" if value >= 0 else "negative"
    if magnitude >= 0.7:
        return f"strong {direction}"
    if magnitude >= 0.4:
        return f"moderate {direction}"
    if magnitude >= 0.2:
        return f"weak {direction}"
    return "negligible"


def correlation_pairs(
    df: pd.DataFrame, method: str = "pearson", min_abs: float = 0.0
) -> pd.DataFrame:
    """Correlation matrix flattened into ranked pairs."""
    matrix = correlation_matrix(df, method=method)
    if matrix.empty:
        return pd.DataFrame()
    rows = []
    columns = list(matrix.columns)
    for i, first in enumerate(columns):
        for second in columns[i + 1:]:
            value = matrix.loc[first, second]
            if pd.isna(value) or abs(value) < min_abs:
                continue
            rows.append(
                {
                    "Column A": first,
                    "Column B": second,
                    "Correlation": round(float(value), 3),
                    "Strength": strength_label(float(value)),
                }
            )
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    order = out["Correlation"].abs().sort_values(ascending=False).index
    return out.reindex(order).reset_index(drop=True)


# --- relationships --------------------------------------------------------

def relationship_summary(df: pd.DataFrame, x: str, y: str) -> dict:
    """Pick the right test for the pair of column kinds and explain it."""
    profiles = {col: profiling.profile_column(df[col]) for col in (x, y)}
    kind_x, kind_y = profiles[x].kind, profiles[y].kind
    result: dict = {"x": x, "y": y, "kind_x": kind_x, "kind_y": kind_y, "n": 0}
    numeric_x = kind_x == profiling.NUMERIC or profiles[x].convertible_to_numeric
    numeric_y = kind_y == profiling.NUMERIC or profiles[y].convertible_to_numeric

    if numeric_x and numeric_y:
        pair = pd.DataFrame({"x": _numeric(df[x]), "y": _numeric(df[y])}).dropna()
        result["n"] = int(len(pair))
        if len(pair) < 3 or pair["x"].nunique() < 2 or pair["y"].nunique() < 2:
            result["summary"] = "Not enough varying, complete rows for a correlation."
            return result
        pearson_r, pearson_p = sps.pearsonr(pair["x"], pair["y"])
        spearman_r, spearman_p = sps.spearmanr(pair["x"], pair["y"])
        slope, intercept = np.polyfit(pair["x"], pair["y"], 1)
        result.update(
            {
                "test": "Pearson & Spearman correlation",
                "pearson_r": float(pearson_r),
                "pearson_p": float(pearson_p),
                "spearman_r": float(spearman_r),
                "spearman_p": float(spearman_p),
                "slope": float(slope),
                "intercept": float(intercept),
                "summary": (
                    f"{strength_label(float(pearson_r))} relationship "
                    f"(r = {pearson_r:.3f}, p = {pearson_p:.3g}) between {x} and {y}. "
                    f"On average {y} moves by {slope:,.3f} per unit of {x}."
                ),
            }
        )
        return result

    if numeric_x != numeric_y:
        numeric_col = y if numeric_y else x
        group_col = x if numeric_y else y
        pair = pd.DataFrame(
            {"group": df[group_col].astype("string"), "value": _numeric(df[numeric_col])}
        ).dropna()
        group_sizes = pair.groupby("group")["value"].transform("size")
        pair = pair[group_sizes >= 2]
        result["n"] = int(len(pair))
        groups = [g["value"].values for _, g in pair.groupby("group")]
        if len(groups) < 2:
            result["summary"] = "Not enough groups with data to compare."
            return result
        f_stat, p_value = sps.f_oneway(*groups)
        grand_mean = pair["value"].mean()
        ss_between = sum(len(g) * (g.mean() - grand_mean) ** 2 for g in groups)
        ss_total = float(((pair["value"] - grand_mean) ** 2).sum())
        eta_sq = float(ss_between / ss_total) if ss_total else 0.0
        means = pair.groupby("group")["value"].agg(["mean", "count"]).sort_values("mean")
        result.update(
            {
                "test": "One-way ANOVA",
                "f_stat": float(f_stat),
                "p_value": float(p_value),
                "eta_squared": eta_sq,
                "group_means": means,
                "summary": (
                    f"One-way ANOVA of {numeric_col} across {group_col}: "
                    f"F = {f_stat:.2f}, p = {p_value:.3g}, eta² = {eta_sq:.3f}. "
                    + (
                        f"{group_col} explains {eta_sq:.1%} of the variation in {numeric_col}. "
                        if eta_sq > 0
                        else ""
                    )
                    + (
                        f"Highest mean: {means.index[-1]} ({means['mean'].iloc[-1]:,.2f}); "
                        f"lowest: {means.index[0]} ({means['mean'].iloc[0]:,.2f})."
                        if len(means) >= 2
                        else ""
                    )
                ),
            }
        )
        return result

    # Both categorical: chi-square test of independence.
    complete = df[[x, y]].dropna()
    table = pd.crosstab(complete[x].astype(str), complete[y].astype(str))
    result["n"] = int(table.values.sum())
    if table.shape[0] < 2 or table.shape[1] < 2:
        result["summary"] = "Both columns are categorical but one has a single level."
        return result
    chi2, p_value, dof, expected = sps.chi2_contingency(table)
    n = table.values.sum()
    cramers_v = float(np.sqrt(chi2 / (n * (min(table.shape) - 1)))) if n else 0.0
    result.update(
        {
            "test": "Chi-square test of independence",
            "chi2": float(chi2),
            "p_value": float(p_value),
            "dof": int(dof),
            "cramers_v": cramers_v,
            "expected_below_5_pct": float((expected < 5).mean() * 100),
            "summary": (
                f"Chi-square test between {x} and {y}: chi² = {chi2:.2f}, "
                f"dof = {dof}, p = {p_value:.3g}, Cramér's V = {cramers_v:.3f}. "
                + (
                    "The two columns look associated."
                    if p_value < 0.05
                    else "No clear association at the 5% level."
                )
                + (" Many expected cells are below 5; interpret this exploratory p-value cautiously." if (expected < 5).mean() > .2 else "")
            ),
        }
    )
    return result


def skew_note(series: pd.Series) -> str:
    """Plain-language reading of a distribution's shape."""
    value = describe_series(series).get("skew")
    if value is None:
        return ""
    if value > 1:
        return "right-skewed: a few large values pull the mean above the median"
    if value < -1:
        return "left-skewed: a few small values pull the mean below the median"
    return "roughly symmetric"


def analysis_columns(df: pd.DataFrame) -> list[str]:
    """Numeric columns worth analysing: no identifiers, no constants."""
    profile = profiling.profile_dataset(df)
    return [
        c.name for c in profile.columns
        if c.kind == profiling.NUMERIC and not c.is_identifier and not c.is_constant
    ]


def top_insights(df: pd.DataFrame, limit: int = 5) -> list[str]:
    """Cheap automatic findings for the dashboard and the report."""
    insights: list[str] = []
    profile = profiling.profile_dataset(df)
    if profile.duplicate_rows:
        insights.append(
            f"{profile.duplicate_rows} duplicate row(s) are still in the data "
            f"({profile.duplicate_rows / max(profile.n_rows, 1):.1%})."
        )
    worst = sorted(profile.columns, key=lambda c: c.n_missing, reverse=True)[:2]
    for column in worst:
        if column.n_missing:
            insights.append(
                f"'{column.name}' is missing {column.missing_pct:.1f}% of its values."
            )
    for column in profile.columns:
        if column.is_constant:
            insights.append(f"'{column.name}' holds a single value for every row.")
    numeric_for_pairs = analysis_columns(df)
    pairs = correlation_pairs(df[numeric_for_pairs]) if len(numeric_for_pairs) > 1 else pd.DataFrame()
    if not pairs.empty:
        best = pairs.iloc[0]
        if abs(best["Correlation"]) >= 0.3:
            insights.append(
                f"Strongest link: {best['Column A']} and {best['Column B']} "
                f"(r = {best['Correlation']}, {best['Strength']})."
            )
    for column in numeric_for_pairs[:3]:
        insights.append(
            f"{column}: median {describe_series(df[column]).get('median', 0):,.2f}, "
            f"{skew_note(df[column])}."
        )
    return insights[:limit]
