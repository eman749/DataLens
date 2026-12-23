"""Reading CSV and Excel uploads into a clean pandas DataFrame.

The loader is deliberately defensive: encodings vary, Excel workbooks often
carry a title row above the real header, and CSVs are sometimes exported with
a different delimiter. Every recovery is recorded as a warning so the user can
see what happened instead of silently getting a wrong table.
"""

from __future__ import annotations

import csv
import io
import time
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from src import config


class LoadError(Exception):
    """Raised when a file cannot be turned into a dataframe at all."""


@dataclass
class LoadedDataset:
    df: pd.DataFrame
    name: str
    sheet_names: list[str] = field(default_factory=list)
    active_sheet: str | None = None
    warnings: list[str] = field(default_factory=list)
    seconds: float = 0.0


# --- public API -----------------------------------------------------------

def load_uploaded(filename: str, data: bytes, sheet: str | None = None) -> LoadedDataset:
    """Load an uploaded file from raw bytes."""
    suffix = Path(filename).suffix.lower()
    if suffix not in config.SUPPORTED_EXTENSIONS:
        raise LoadError(
            f"Unsupported file type '{suffix or 'unknown'}'. "
            f"Supported: {', '.join(config.SUPPORTED_EXTENSIONS)}."
        )
    started = time.perf_counter()
    if suffix in (".csv", ".tsv", ".txt"):
        df, warnings = read_delimited(data, suffix)
        loaded = LoadedDataset(df=df, name=filename, warnings=warnings)
    else:
        loaded = read_workbook(data, filename, sheet)
    loaded.seconds = time.perf_counter() - started
    return loaded


def load_path(path: str, sheet: str | None = None) -> LoadedDataset:
    p = Path(path)
    if not p.exists():
        raise LoadError(f"File not found: {path}")
    return load_uploaded(p.name, p.read_bytes(), sheet=sheet)


# --- delimited text -------------------------------------------------------

def sniff_delimiter(sample: str, suffix: str = ".csv") -> str:
    """Guess the delimiter from a text sample, falling back to a comma."""
    if suffix == ".tsv":
        return "\t"
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        pass
    # Fallback: whichever candidate appears most often on the first full line.
    first_line = sample.splitlines()[0] if sample.splitlines() else ""
    counts = {d: first_line.count(d) for d in ",;\t|"}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def read_delimited(data: bytes, suffix: str = ".csv") -> tuple[pd.DataFrame, list[str]]:
    warnings: list[str] = []
    text = None
    for encoding in config.CSV_ENCODINGS:
        try:
            text = data.decode(encoding)
            if encoding != config.CSV_ENCODINGS[0]:
                warnings.append(f"File decoded with '{encoding}' (not UTF-8).")
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise LoadError(
            "Could not decode the file as text. Tried "
            + ", ".join(config.CSV_ENCODINGS)
            + "."
        )
    if not text.strip():
        raise LoadError("The file is empty.")

    delimiter = sniff_delimiter(text[:65536], suffix)
    if delimiter != ",":
        warnings.append(f"Detected '{delimiter}' as the column delimiter.")

    try:
        df = pd.read_csv(
            io.StringIO(text),
            sep=delimiter,
            engine="python",
            skip_blank_lines=True,
            on_bad_lines="warn",
        )
    except Exception as exc:  # pragma: no cover - defensive
        raise LoadError(f"Could not parse the file as a table: {exc}") from exc

    # A single column usually means the delimiter guess was wrong.
    if df.shape[1] == 1 and delimiter == "," and ";" in text[:2000]:
        warnings.append("Retried with ';' because the first parse produced one column.")
        df = pd.read_csv(io.StringIO(text), sep=";", engine="python")

    df, header_warnings = promote_header(df)
    warnings.extend(header_warnings)
    return tidy(df, warnings), warnings


# --- Excel ----------------------------------------------------------------

def read_workbook(data: bytes, filename: str, sheet: str | None = None) -> LoadedDataset:
    warnings: list[str] = []
    buffer = io.BytesIO(data)
    try:
        workbook = pd.ExcelFile(buffer)
    except ImportError as exc:  # missing engine, e.g. xlrd for legacy .xls
        raise LoadError(
            "This workbook needs an extra reader library that is not installed. "
            "Re-save it as .xlsx and upload again."
        ) from exc
    except Exception as exc:
        raise LoadError(f"Could not open the workbook: {exc}") from exc

    sheet_names = list(workbook.sheet_names)
    if sheet is not None and sheet not in sheet_names:
        raise LoadError(f"Sheet '{sheet}' is not in this workbook.")
    active = sheet or sheet_names[0]
    try:
        df = workbook.parse(active, header=0)
    except Exception as exc:
        raise LoadError(f"Could not read sheet '{active}': {exc}") from exc

    df, header_warnings = promote_header(df, workbook=workbook, sheet=active)
    warnings.extend(header_warnings)
    warnings.append(
        f"Read sheet '{active}' of {len(sheet_names)} in the workbook."
    )
    return LoadedDataset(
        df=tidy(df, warnings),
        name=filename,
        sheet_names=sheet_names,
        active_sheet=active,
        warnings=warnings,
    )


# --- header and table tidy-up --------------------------------------------

def _looks_like_header_row(row: pd.Series) -> bool:
    values = [v for v in row.tolist() if pd.notna(v) and str(v).strip() != ""]
    if len(values) < 2:
        return False
    strings = sum(1 for v in values if isinstance(v, str))
    return strings / len(values) >= 0.8


def promote_header(
    df: pd.DataFrame,
    workbook: pd.ExcelFile | None = None,
    sheet: str | None = None,
) -> tuple[pd.DataFrame, list[str]]:
    """Handle files whose real header sits below a title or blank row.

    Only triggered when the default read produced mostly ``Unnamed`` columns,
    so ordinary files are never re-interpreted.
    """
    warnings: list[str] = []
    if df.shape[1] == 0:
        return df, warnings
    unnamed = sum(1 for c in df.columns if str(c).startswith("Unnamed:"))
    if unnamed / df.shape[1] < 0.4:
        return df, warnings

    try:
        raw = (
            workbook.parse(sheet, header=None)
            if workbook is not None and sheet is not None
            else df
        )
    except Exception:
        return df, warnings

    for i in range(min(15, len(raw))):
        row = raw.iloc[i]
        if _looks_like_header_row(row):
            header = [str(v).strip() if pd.notna(v) else f"column_{j + 1}"
                      for j, v in enumerate(row.tolist())]
            body = raw.iloc[i + 1:].copy()
            body.columns = header
            warnings.append(
                f"Header found on row {i + 1}; the rows above it were dropped."
            )
            return body, warnings
    return df, warnings


def tidy(df: pd.DataFrame, warnings: list[str]) -> pd.DataFrame:
    """Strip column names, drop empty rows/columns and duplicate headers."""
    if df is None or df.empty:
        raise LoadError("The file contains no rows to analyse.")

    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    # Duplicate column names get a suffix so later selections stay unambiguous.
    seen: dict[str, int] = {}
    new_columns = []
    for col in df.columns:
        if col in seen:
            seen[col] += 1
            new_columns.append(f"{col}.{seen[col]}")
            warnings.append(f"Duplicate column name '{col}' renamed.")
        else:
            seen[col] = 0
            new_columns.append(col)
    df.columns = new_columns

    df = df.dropna(axis=0, how="all").dropna(axis=1, how="all")
    df = df.loc[:, [c for c in df.columns if not c.startswith("Unnamed:")]]
    if df.empty or df.shape[1] == 0:
        raise LoadError("Every row or column was empty after cleaning up the file.")
    return df.reset_index(drop=True)
