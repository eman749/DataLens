"""Column type inference.

pandas gives a dtype, but ``object`` says nothing about whether a column holds
categories, free text, dates written as strings, or numbers with currency
symbols. Everything downstream (charts, statistics, preprocessing) depends on
this module getting that distinction right, so it works from the values rather
than from the column names.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import config

NUMERIC = "numeric"
CATEGORICAL = "categorical"
DATETIME = "datetime"
BOOLEAN = "boolean"
TEXT = "text"

MONTH_HINT = re.compile(
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.IGNORECASE
)
ID_NAME_HINT = re.compile(
    r"(^id$|_id$|id$|identifier|code|key|uuid|guid|index|serial|number|no$)",
    re.IGNORECASE,
)
_CURRENCY = "$\u20ac\u00a3\u00a5\u20b9\u0631\u066b"
_LEADING_SYMBOLS = "<>~\u2264\u2265+"

# Words that may sit next to a number without making it a non-number. Kept
# deliberately small: a unit word is fine, prose or a second number is not.
_UNIT_WORDS = {
    "year", "years", "yr", "yrs", "month", "months", "day", "days",
    "hour", "hours", "hr", "hrs", "min", "mins", "minute", "minutes",
    "week", "weeks", "usd", "eur", "gbp", "egp", "sar", "aed",
    "less", "than", "more", "over", "under", "about", "approx",
    "approximately", "around", "plus", "up", "least", "most", "per",
}
_NUMBER_RE = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


# --- numeric coercion -----------------------------------------------------

def _clean_number_token(value: str) -> float | None:
    """Pull a number out of text such as '$1,234.50', '< 1' or '12 years'.

    Rejects anything that is not essentially one number with decoration: a
    range like '25-34' or prose like 'less than 20 employees' is a category,
    not a measurement, and converting it would silently drop the band.
    """
    text = str(value).strip().replace("\u00a0", " ")
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()").strip()
    text = text.lstrip(_LEADING_SYMBOLS).strip()
    cleaned = (
        text.replace(",", "")
        .replace("\u066c", "")
        .replace("\u066b", ".")
        .replace(" ", "")
    )
    for symbol in _CURRENCY:
        cleaned = cleaned.replace(symbol, "")
    if cleaned.endswith("%"):
        cleaned = cleaned[:-1]

    matches = _NUMBER_RE.findall(cleaned)
    if len(matches) != 1:
        return None  # no number, or a range such as '25-34'
    leftover = _NUMBER_RE.sub(" ", cleaned)
    words = [w for w in re.split(r"[^A-Za-z]+", leftover) if w]
    if any(w.lower() not in _UNIT_WORDS for w in words):
        return None
    try:
        number = float(matches[0])
    except ValueError:
        return None
    return -abs(number) if negative else number


def to_numeric(series: pd.Series) -> tuple[pd.Series, float]:
    """Convert to float, returning the series and the share that parsed."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype("float64"), 1.0
    non_null = series.dropna()
    if non_null.empty:
        return pd.Series(np.nan, index=series.index, dtype="float64"), 0.0
    probe = non_null.head(200).astype(str)
    if not probe.str.contains(r"\d").any():
        return pd.Series(np.nan, index=series.index, dtype="float64"), 0.0
    direct = pd.to_numeric(non_null, errors="coerce")
    if direct.notna().mean() >= config.NUMERIC_PARSE_THRESHOLD:
        converted = pd.to_numeric(series, errors="coerce")
        return converted.astype("float64"), float(direct.notna().mean())
    extracted = non_null.map(_clean_number_token)
    rate = float(extracted.notna().mean())
    if rate >= config.NUMERIC_PARSE_THRESHOLD:
        out = series.map(_clean_number_token)
        return out.astype("float64"), rate
    return pd.Series(np.nan, index=series.index, dtype="float64"), rate


def numeric_parse_rate(series: pd.Series) -> float:
    return to_numeric(series)[1]


# --- datetime coercion ----------------------------------------------------

def _looks_dateish(non_null: pd.Series) -> bool:
    sample = non_null.astype(str).head(100)
    if sample.empty:
        return False
    # Long values are descriptions, not dates; this keeps the check cheap.
    if sample.str.len().mean() > 32:
        return False
    # Short numeric ranges (e.g. 1-10, 11-20) are ambiguous, not reliable dates.
    # Newer Pandas can parse some of these as dates; keep them categorical.
    # Four-digit year/month strings are not covered by this range pattern.
    short_ranges = sample.str.fullmatch(r"\s*[+-]?\d{1,3}(?:\.\d+)?\s*[-–—]\s*[+-]?\d{1,3}(?:\.\d+)?\s*")
    if short_ranges.mean() >= 0.8:
        return False
    hits = sample.str.contains(r"[-/:T ]", regex=True).mean()
    month_hits = sample.str.contains(MONTH_HINT).mean()
    all_year_like = sample.str.fullmatch(r"\d{4}").mean()
    return (hits >= 0.6 or month_hits >= 0.3) and all_year_like < 0.8


def to_datetime(series: pd.Series) -> tuple[pd.Series, float]:
    """Convert to datetime, returning the series and the share that parsed."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series, 1.0
    non_null = series.dropna()
    if non_null.empty:
        return pd.Series(pd.NaT, index=series.index), 0.0
    if not _looks_dateish(non_null):
        return pd.Series(pd.NaT, index=series.index), 0.0
    # Probe a sample first: converting a large text column element by element
    # is the slowest thing in profiling, and most text columns are not dates.
    sample = non_null.head(200)
    sample_parsed = pd.to_datetime(sample, errors="coerce", format="mixed", dayfirst=False)
    rate = float(sample_parsed.notna().mean())
    if rate < config.DATETIME_PARSE_THRESHOLD:
        return pd.Series(pd.NaT, index=series.index), rate
    full = pd.to_datetime(series, errors="coerce", format="mixed", dayfirst=False)
    return full, float(full.notna().sum() / max(len(non_null), 1))


def datetime_parse_rate(series: pd.Series) -> float:
    return to_datetime(series)[1]


# --- multi-value detection ------------------------------------------------

def detect_delimiter(series: pd.Series) -> str | None:
    """Spot 'a;b;c' style multi-select columns (survey checkboxes, tags).

    Only ';' and '|' are considered: commas appear inside ordinary category
    labels ('Developer, full-stack'), so treating them as a separator would
    split real categories in half.
    """
    non_null = series.dropna().astype(str)
    if non_null.empty:
        return None
    sample = non_null.head(500)
    for delimiter in (";", "|"):
        hits = sample.str.contains(re.escape(delimiter), regex=True).mean()
        if hits >= 0.6:
            tokens = sample.str.count(re.escape(delimiter)) + 1
            if tokens.mean() >= 1.5:
                return delimiter
    return None


# --- profiles -------------------------------------------------------------

@dataclass
class ColumnProfile:
    name: str
    dtype: str
    kind: str
    n_missing: int
    missing_pct: float
    n_unique: int
    unique_pct: float
    samples: list
    is_identifier: bool = False
    is_constant: bool = False
    delimiter: str | None = None
    numeric_rate: float = 0.0
    datetime_rate: float = 0.0
    notes: list[str] = field(default_factory=list)

    @property
    def is_numeric(self) -> bool:
        return self.kind == NUMERIC

    @property
    def is_categorical(self) -> bool:
        return self.kind in (CATEGORICAL, BOOLEAN)

    @property
    def is_datetime(self) -> bool:
        return self.kind == DATETIME

    @property
    def convertible_to_numeric(self) -> bool:
        return self.kind != NUMERIC and self.numeric_rate >= config.NUMERIC_PARSE_THRESHOLD

    @property
    def convertible_to_datetime(self) -> bool:
        return self.kind != DATETIME and self.datetime_rate >= config.DATETIME_PARSE_THRESHOLD


@dataclass
class DatasetProfile:
    n_rows: int
    n_columns: int
    columns: list[ColumnProfile]
    duplicate_rows: int
    memory_mb: float

    def by_name(self, name: str) -> ColumnProfile | None:
        for column in self.columns:
            if column.name == name:
                return column
        return None

    def of_kind(self, *kinds: str) -> list[str]:
        return [c.name for c in self.columns if c.kind in kinds]

    @property
    def numeric_columns(self) -> list[str]:
        return self.of_kind(NUMERIC)

    @property
    def categorical_columns(self) -> list[str]:
        return self.of_kind(CATEGORICAL, BOOLEAN)

    @property
    def datetime_columns(self) -> list[str]:
        return self.of_kind(DATETIME)

    @property
    def text_columns(self) -> list[str]:
        return self.of_kind(TEXT)

    @property
    def kind_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for column in self.columns:
            counts[column.kind] = counts.get(column.kind, 0) + 1
        return counts

    @property
    def total_missing(self) -> int:
        return sum(c.n_missing for c in self.columns)

    @property
    def missing_pct(self) -> float:
        cells = self.n_rows * self.n_columns
        return (self.total_missing / cells * 100) if cells else 0.0


def infer_kind(series: pd.Series) -> tuple[str, float, float, str | None, list[str]]:
    """Return (kind, numeric_rate, datetime_rate, delimiter, notes)."""
    notes: list[str] = []
    if pd.api.types.is_bool_dtype(series):
        return BOOLEAN, 0.0, 0.0, None, notes
    if pd.api.types.is_numeric_dtype(series):
        return NUMERIC, 1.0, 0.0, None, notes
    if pd.api.types.is_datetime64_any_dtype(series):
        return DATETIME, 0.0, 1.0, None, notes

    non_null = series.dropna()
    if non_null.empty:
        return TEXT, 0.0, 0.0, None, ["Column is entirely empty."]

    numeric_rate = numeric_parse_rate(series)
    if numeric_rate >= config.NUMERIC_PARSE_THRESHOLD:
        if numeric_rate < 1.0:
            notes.append(
                f"{100 * (1 - numeric_rate):.0f}% of values are not plain numbers "
                "but can be converted."
            )
        return NUMERIC, numeric_rate, 0.0, None, notes

    datetime_rate = datetime_parse_rate(series)
    if datetime_rate >= config.DATETIME_PARSE_THRESHOLD:
        return DATETIME, numeric_rate, datetime_rate, None, notes

    delimiter = detect_delimiter(series)
    if delimiter:
        notes.append(f"Looks like multiple values separated by '{delimiter}'.")

    unique = non_null.nunique()
    ratio = unique / max(len(non_null), 1)
    if unique <= config.CATEGORICAL_MAX_UNIQUE or ratio <= config.CATEGORICAL_UNIQUE_RATIO:
        return CATEGORICAL, numeric_rate, datetime_rate, delimiter, notes

    if numeric_rate > 0.5:
        notes.append(
            f"{numeric_rate:.0%} of values look numeric; converting may help."
        )
    return TEXT, numeric_rate, datetime_rate, delimiter, notes


def _mean_length(non_null: pd.Series) -> float:
    if non_null.empty:
        return 0.0
    return float(non_null.astype(str).str.len().mean())


def profile_column(series: pd.Series) -> ColumnProfile:
    n_rows = len(series)
    n_missing = int(series.isna().sum())
    non_null = series.dropna()
    n_unique = int(non_null.nunique())
    kind, numeric_rate, datetime_rate, delimiter, notes = infer_kind(series)

    samples = [v for v in non_null.head(3).tolist()]
    samples = [str(v)[: config.TEXT_SAMPLE_CHARS] for v in samples]

    is_constant = n_unique <= 1 and n_rows > 0
    unique_ratio = n_unique / max(len(non_null), 1)
    name_hint = bool(ID_NAME_HINT.search(series.name if isinstance(series.name, str) else ""))
    # A short, fully unique text column behaves like a key; long prose does not,
    # even when every row happens to be different.
    short_text = kind == TEXT and _mean_length(non_null) <= 24
    is_identifier = bool(
        n_rows >= 10
        and unique_ratio >= config.IDENTIFIER_UNIQUE_RATIO
        and (name_hint or short_text)
        and n_missing == 0
    )
    if is_identifier:
        notes.append("Almost every value is unique; treated as an identifier.")

    return ColumnProfile(
        name=str(series.name),
        dtype=str(series.dtype),
        kind=kind,
        n_missing=n_missing,
        missing_pct=(n_missing / n_rows * 100) if n_rows else 0.0,
        n_unique=n_unique,
        unique_pct=unique_ratio * 100,
        samples=samples,
        is_identifier=is_identifier,
        is_constant=is_constant,
        delimiter=delimiter,
        numeric_rate=numeric_rate,
        datetime_rate=datetime_rate,
        notes=notes,
    )


def profile_dataset(df: pd.DataFrame) -> DatasetProfile:
    columns = [profile_column(df[col]) for col in df.columns]
    return DatasetProfile(
        n_rows=len(df),
        n_columns=df.shape[1],
        columns=columns,
        duplicate_rows=int(df.duplicated().sum()),
        memory_mb=float(df.memory_usage(deep=True).sum() / 1024 ** 2),
    )


# --- helpers used by charts and statistics --------------------------------

def numeric_frame(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    """Numeric view of the requested columns, converting where possible."""
    columns = columns if columns is not None else list(df.columns)
    out = {}
    for col in columns:
        series, _ = to_numeric(df[col])
        out[col] = series
    return pd.DataFrame(out, index=df.index)


def is_identifier_like(series: pd.Series) -> bool:
    return profile_column(series).is_identifier
