"""Data-cleaning operations.

Every function takes a dataframe and returns ``(new_df, CleaningStep)``. Steps
are recorded in a log, shown in the UI and replayed by ``replay`` when the user
undoes a change, so the history is honest about what was done.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import config, profiling

MISSING_STRATEGIES = (
    "Mean",
    "Median",
    "Mode",
    "Constant value",
    "Forward fill",
    "Backward fill",
    "Interpolate",
    "Drop rows",
    "Drop column",
)
TEXT_CASES = ("Keep as is", "lower case", "UPPER CASE", "Title Case")
OUTLIER_ACTIONS = ("Remove rows", "Clip to bounds", "Flag in new column")


@dataclass
class CleaningStep:
    """One recorded cleaning action."""

    action: str
    label: str
    columns: list[str] = field(default_factory=list)
    params: dict = field(default_factory=dict)
    rows_before: int = 0
    rows_after: int = 0
    cells_affected: int = 0
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "Action": self.action,
            "Column(s)": ", ".join(self.columns),
            "Rows before": self.rows_before,
            "Rows after": self.rows_after,
            "Cells changed": self.cells_affected,
            "Detail": self.detail,
        }


def _step(
    action: str,
    label: str,
    columns: list[str],
    params: dict,
    before: pd.DataFrame,
    after: pd.DataFrame,
    cells: int,
    detail: str = "",
) -> CleaningStep:
    return CleaningStep(
        action=action,
        label=label,
        columns=list(columns),
        params=dict(params),
        rows_before=len(before),
        rows_after=len(after),
        cells_affected=int(cells),
        detail=detail,
    )


# --- inspection -----------------------------------------------------------

def missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Missing counts per column, worst first."""
    total = len(df)
    rows = []
    for col in df.columns:
        missing = int(df[col].isna().sum())
        rows.append(
            {
                "Column": col,
                "Dtype": str(df[col].dtype),
                "Missing": missing,
                "Missing %": round(missing / total * 100, 2) if total else 0.0,
                "Unique": int(df[col].nunique(dropna=True)),
            }
        )
    out = pd.DataFrame(rows)
    return out.sort_values("Missing %", ascending=False).reset_index(drop=True)


def whitespace_report(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """Count values with stray spaces, mixed case or empty strings.

    Text inconsistencies are the most common reason a category looks like two
    categories, so the app measures them instead of guessing.
    """
    columns = columns if columns is not None else list(df.columns)
    rows = []
    for col in columns:
        series = df[col]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        text = series.dropna().astype(str)
        if text.empty:
            continue
        padded = int((text != text.str.strip()).sum())
        empty = int((text.str.strip() == "").sum())
        # Mixed case = more than one casing of the same trimmed value.
        lowered = text.str.strip().str.lower()
        mixed = int(lowered.nunique() < text.str.strip().nunique())
        if padded or empty or mixed:
            rows.append(
                {
                    "Column": col,
                    "Leading/trailing spaces": padded,
                    "Empty strings": empty,
                    "Mixed case variants": mixed,
                }
            )
    return pd.DataFrame(rows)


# --- missing values -------------------------------------------------------

def fill_missing(
    df: pd.DataFrame,
    columns: list[str],
    strategy: str,
    value: str | float | None = None,
) -> tuple[pd.DataFrame, CleaningStep]:
    """Fill, interpolate, drop rows or drop columns for the chosen columns."""
    out = df.copy()
    cells = 0
    notes: list[str] = []

    if strategy == "Drop rows":
        return drop_missing_rows(df, columns, how="any")
    if strategy == "Drop column":
        present = [c for c in columns if c in out.columns]
        out = out.drop(columns=present)
        return out, _step(
            "drop_column", "Drop column(s)", present, {"strategy": strategy},
            df, out, 0, f"Dropped {len(present)} column(s).",
        )

    for col in columns:
        if col not in out.columns:
            continue
        series = out[col]
        missing_before = int(series.isna().sum())
        if missing_before == 0:
            continue
        numeric = profiling.to_numeric(series)[0]
        is_numeric = profiling.to_numeric(series)[1] >= config.NUMERIC_PARSE_THRESHOLD

        if strategy in ("Mean", "Median") and is_numeric:
            fill = numeric.mean() if strategy == "Mean" else numeric.median()
            out[col] = numeric.fillna(fill)
            notes.append(f"{col}: {strategy.lower()} = {fill:,.2f}")
        elif strategy == "Interpolate" and is_numeric:
            out[col] = numeric.interpolate(limit_direction="both")
        elif strategy in ("Mean", "Median", "Interpolate"):
            mode = series.mode(dropna=True)
            fill = mode.iloc[0] if not mode.empty else "Unknown"
            out[col] = series.fillna(fill)
            notes.append(f"{col}: not numeric, filled with mode '{fill}'")
        elif strategy == "Mode":
            mode = series.mode(dropna=True)
            fill = mode.iloc[0] if not mode.empty else "Unknown"
            out[col] = series.fillna(fill)
            notes.append(f"{col}: mode '{fill}'")
        elif strategy == "Constant value":
            out[col] = series.fillna(value if value is not None else "Unknown")
        elif strategy == "Forward fill":
            out[col] = series.ffill()
        elif strategy == "Backward fill":
            out[col] = series.bfill()
        else:
            raise ValueError(f"Unknown missing-value strategy: {strategy}")

        cells += missing_before - int(out[col].isna().sum())

    detail = "; ".join(notes) if notes else f"{cells} cells filled."
    return out, _step(
        "fill_missing", f"Fill missing values ({strategy})", columns,
        {"strategy": strategy, "value": value}, df, out, cells, detail,
    )


def drop_missing_rows(
    df: pd.DataFrame, columns: list[str], how: str = "any"
) -> tuple[pd.DataFrame, CleaningStep]:
    out = df.dropna(subset=[c for c in columns if c in df.columns], how=how)
    out = out.reset_index(drop=True)
    return out, _step(
        "drop_missing_rows", f"Drop rows with missing values ({how})", columns,
        {"how": how}, df, out, len(df) - len(out),
        f"Removed {len(df) - len(out)} row(s).",
    )


def replace_missing_tokens(
    df: pd.DataFrame, columns: list[str], tokens: list[str]
) -> tuple[pd.DataFrame, CleaningStep]:
    """Treat markers such as 'unknown' or 'N/A' as real missing values."""
    out = df.copy()
    tokens = [t for t in tokens if t.strip() != ""]
    lowered = {t.strip().lower() for t in tokens}
    cells = 0
    for col in columns:
        if col not in out.columns:
            continue
        series = out[col]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        stripped = series.astype("string").str.strip().str.lower()
        mask = stripped.isin(lowered).fillna(False)
        cells += int(mask.sum())
        out[col] = series.mask(mask, np.nan)
    return out, _step(
        "replace_missing_tokens", "Treat placeholder values as missing", columns,
        {"tokens": tokens}, df, out, cells,
        f"Converted {cells} cell(s) to missing. Tokens: {', '.join(tokens[:6])}",
    )


# --- duplicates -----------------------------------------------------------

def remove_duplicates(
    df: pd.DataFrame, subset: list[str] | None = None, keep: str = "first"
) -> tuple[pd.DataFrame, CleaningStep]:
    keep_value = keep if keep in ("first", "last") else False
    subset = subset or None
    out = df.drop_duplicates(subset=subset, keep=keep_value).reset_index(drop=True)
    scope = "all columns" if not subset else ", ".join(subset)
    return out, _step(
        "remove_duplicates", "Remove duplicate rows", subset or ["(all columns)"],
        {"subset": subset, "keep": keep}, df, out, len(df) - len(out),
        f"Removed {len(df) - len(out)} duplicate row(s) using {scope}.",
    )


# --- type conversion ------------------------------------------------------

TYPE_TARGETS = ("Numeric", "Datetime", "Category", "Text", "Boolean")


def convert_column(
    df: pd.DataFrame, column: str, target: str
) -> tuple[pd.DataFrame, CleaningStep]:
    """Convert one column to a target type, reporting what failed to parse."""
    out = df.copy()
    series = out[column]
    non_null = int(series.notna().sum())
    detail = ""

    if target == "Numeric":
        converted, rate = profiling.to_numeric(series)
        failed = int(non_null - converted.notna().sum())
        out[column] = converted
        detail = f"{rate:.1%} of values parsed as numbers"
        if failed:
            detail += f"; {failed} value(s) became missing"
    elif target == "Datetime":
        converted, rate = profiling.to_datetime(series)
        failed = int(non_null - converted.notna().sum())
        out[column] = converted
        detail = f"{rate:.1%} of values parsed as dates"
        if failed:
            detail += f"; {failed} value(s) became missing"
    elif target == "Category":
        out[column] = series.astype("category")
        detail = f"{series.nunique(dropna=True)} categories"
    elif target == "Text":
        out[column] = series.astype("string")
        detail = "Converted to text"
    elif target == "Boolean":
        truthy = {"true", "yes", "y", "1", "t", "1.0"}
        falsy = {"false", "no", "n", "0", "f", "0.0"}
        mapping = {**{t: True for t in truthy}, **{f: False for f in falsy}}
        mapped = series.astype("string").str.strip().str.lower().map(mapping)
        out[column] = mapped.astype("boolean")
        detail = f"{int(mapped.notna().sum())} value(s) recognised as true/false"
    else:
        raise ValueError(f"Unknown conversion target: {target}")

    return out, _step(
        "convert_type", f"Convert {column} to {target}", [column],
        {"target": target}, df, out, non_null, detail,
    )


# --- text standardisation -------------------------------------------------

def standardize_text(
    df: pd.DataFrame,
    columns: list[str],
    trim: bool = True,
    case: str = "Keep as is",
    collapse_spaces: bool = True,
) -> tuple[pd.DataFrame, CleaningStep]:
    """Fix ' bachelor'S  degree ' style inconsistencies that split categories."""
    out = df.copy()
    cells = 0
    for col in columns:
        if col not in out.columns:
            continue
        series = out[col]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        original = series.astype("string")
        text = original
        if trim:
            text = text.str.strip()
        if collapse_spaces:
            text = text.str.replace(r"\s+", " ", regex=True)
        if case == "lower case":
            text = text.str.lower()
        elif case == "UPPER CASE":
            text = text.str.upper()
        elif case == "Title Case":
            text = text.str.title()
        changed = (text.fillna("") != original.fillna("")).sum()
        cells += int(changed)
        out[col] = text
    detail = f"{cells} cell(s) normalised ({case.lower()}, spaces {'collapsed' if collapse_spaces else 'kept'})"
    return out, _step(
        "standardize_text", "Standardise text", columns,
        {"trim": trim, "case": case, "collapse_spaces": collapse_spaces},
        df, out, cells, detail,
    )


# --- outliers -------------------------------------------------------------

def iqr_bounds(series: pd.Series, k: float = config.IQR_FACTOR) -> tuple[float, float]:
    numeric = profiling.to_numeric(series)[0].dropna()
    if numeric.empty:
        return (np.nan, np.nan)
    q1, q3 = numeric.quantile(0.25), numeric.quantile(0.75)
    iqr = q3 - q1
    return (float(q1 - k * iqr), float(q3 + k * iqr))


def detect_outliers(
    df: pd.DataFrame, columns: list[str], k: float = config.IQR_FACTOR
) -> dict[str, dict]:
    """IQR outlier summary for each numeric column."""
    result: dict[str, dict] = {}
    for col in columns:
        series = df[col]
        numeric = profiling.to_numeric(series)[0]
        if numeric.notna().sum() < 4:
            continue
        lower, upper = iqr_bounds(series, k)
        if np.isnan(lower) or np.isnan(upper):
            continue
        mask = (numeric < lower) | (numeric > upper)
        result[col] = {
            "lower": lower,
            "upper": upper,
            "count": int(mask.sum()),
            "pct": float(mask.sum() / max(numeric.notna().sum(), 1) * 100),
            "min": float(numeric.min()),
            "max": float(numeric.max()),
            "mask": mask.fillna(False),
        }
    return result


def handle_outliers(
    df: pd.DataFrame,
    columns: list[str],
    action: str,
    k: float = config.IQR_FACTOR,
) -> tuple[pd.DataFrame, CleaningStep]:
    """Remove, clip or flag IQR outliers in numeric columns."""
    out = df.copy()
    cells = 0
    notes: list[str] = []
    for col in columns:
        if col not in out.columns:
            continue
        numeric = profiling.to_numeric(out[col])[0]
        if numeric.notna().sum() < 4:
            continue
        lower, upper = iqr_bounds(out[col], k)
        if np.isnan(lower) or np.isnan(upper):
            continue
        mask = (numeric < lower) | (numeric > upper)
        count = int(mask.sum())
        cells += count
        if action == "Remove rows":
            out = out.loc[~mask.fillna(False)].reset_index(drop=True)
            notes.append(f"{col}: removed {count}")
        elif action == "Clip to bounds":
            out[col] = numeric.clip(lower=lower, upper=upper)
            notes.append(f"{col}: clipped {count} to [{lower:,.2f}, {upper:,.2f}]")
        elif action == "Flag in new column":
            flag_col = f"{col}_is_outlier"
            out[flag_col] = mask.fillna(False)
            notes.append(f"{col}: flagged {count} in '{flag_col}'")
        else:
            raise ValueError(f"Unknown outlier action: {action}")
    detail = "; ".join(notes) if notes else "No outliers found."
    return out, _step(
        "handle_outliers", f"Outliers: {action}", columns,
        {"action": action, "k": k}, df, out, cells, detail,
    )


# --- custom validation ----------------------------------------------------

def validation_mask(df: pd.DataFrame, column: str, lower: float | None = None,
                    upper: float | None = None, allowed: list[str] | None = None) -> pd.Series:
    """Flag invalid non-missing observations using user-supplied domain rules."""
    if lower is not None and upper is not None and lower > upper:
        raise ValueError("Minimum must not exceed maximum.")
    series = df[column]
    mask = pd.Series(False, index=df.index)
    if lower is not None or upper is not None:
        numeric = pd.to_numeric(series, errors="coerce")
        parsed = series.map(profiling._clean_number_token) if not pd.api.types.is_numeric_dtype(series) else numeric
        numeric = numeric.fillna(pd.to_numeric(parsed, errors="coerce"))
        mask |= series.notna() & numeric.isna()
        if lower is not None:
            mask |= numeric.lt(lower).fillna(False)
        if upper is not None:
            mask |= numeric.gt(upper).fillna(False)
    if allowed is not None:
        mask |= series.notna() & ~series.astype(str).isin(allowed)
    return mask.fillna(False)


def validate_column(df: pd.DataFrame, column: str, lower: float | None = None,
                    upper: float | None = None, allowed: list[str] | None = None,
                    action: str = "Mark invalid as missing") -> tuple[pd.DataFrame, CleaningStep]:
    out = df.copy()
    mask = validation_mask(df, column, lower, upper, allowed)
    if action == "Flag in new column":
        flag = f"{column}_invalid"
        i = 2
        while flag in out:
            flag = f"{column}_invalid_{i}"; i += 1
        out[flag] = mask
    elif action == "Mark invalid as missing":
        out[column] = out[column].mask(mask)
    else:
        raise ValueError("Unknown validation action")
    return out, _step("validate_column", f"Custom validation: {column}", [column],
                      {"lower": lower, "upper": upper, "allowed": allowed, "action": action},
                      df, out, int(mask.sum()), f"{int(mask.sum())} invalid values; {action}")


# --- replay ---------------------------------------------------------------

def replay(df: pd.DataFrame, step: CleaningStep | dict) -> pd.DataFrame:
    """Re-apply one recorded step to a dataframe (used by undo)."""
    if isinstance(step, dict):
        action, params, columns = step["action"], step["params"], step["columns"]
    else:
        action, params, columns = step.action, step.params, step.columns
    params = dict(params or {})
    columns = [c for c in (columns or []) if c in df.columns]

    if action == "fill_missing":
        if not columns:
            return df
        return fill_missing(df, columns, params["strategy"], params.get("value"))[0]
    if action == "drop_missing_rows":
        return drop_missing_rows(df, columns, params.get("how", "any"))[0]
    if action == "replace_missing_tokens":
        return replace_missing_tokens(df, columns, params.get("tokens", []))[0]
    if action == "remove_duplicates":
        return remove_duplicates(
            df, params.get("subset"), params.get("keep", "first")
        )[0]
    if action == "convert_type":
        return convert_column(df, columns[0], params["target"])[0] if columns else df
    if action == "standardize_text":
        return standardize_text(
            df, columns, params.get("trim", True), params.get("case", "Keep as is"),
            params.get("collapse_spaces", True),
        )[0]
    if action == "handle_outliers":
        return handle_outliers(
            df, columns, params["action"], params.get("k", config.IQR_FACTOR)
        )[0]
    if action == "validate_column":
        return validate_column(df, columns[0], params.get("lower"), params.get("upper"), params.get("allowed"), params.get("action", "Mark invalid as missing"))[0] if columns else df
    if action == "drop_column":
        return df.drop(columns=columns, errors="ignore")
    return df
