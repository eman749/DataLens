"""Automatic data-quality report.

Instead of a single opaque number, the score is a weighted average of five
things a reviewer can check: completeness, uniqueness, consistency, validity
and relevance. Each issue found carries its own severity and a suggested fix.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src import config, profiling


@dataclass
class QualityIssue:
    severity: str          # high | medium | low
    area: str              # completeness | uniqueness | consistency | validity | relevance
    column: str
    message: str
    suggestion: str

    def to_dict(self) -> dict:
        return {
            "Severity": self.severity,
            "Area": self.area,
            "Column": self.column,
            "Issue": self.message,
            "Suggested fix": self.suggestion,
        }


@dataclass
class QualityReport:
    issues: list[QualityIssue] = field(default_factory=list)
    scores: dict = field(default_factory=dict)
    score: float = 100.0
    grade: str = "A"

    @property
    def issue_table(self) -> pd.DataFrame:
        if not self.issues:
            return pd.DataFrame(
                [{"Severity": "none", "Area": "-", "Column": "-",
                  "Issue": "No quality issues detected.", "Suggested fix": "-"}]
            )
        order = {"high": 0, "medium": 1, "low": 2}
        rows = sorted(self.issues, key=lambda i: order.get(i.severity, 3))
        return pd.DataFrame([row.to_dict() for row in rows])

    @property
    def counts(self) -> dict:
        counts = {"high": 0, "medium": 0, "low": 0}
        for issue in self.issues:
            counts[issue.severity] = counts.get(issue.severity, 0) + 1
        return counts


def _grade(score: float) -> str:
    for threshold, letter in config.QUALITY_GRADE_BANDS:
        if score >= threshold:
            return letter
    return "E"


def build_quality_report(
    df: pd.DataFrame, profile: profiling.DatasetProfile | None = None
) -> QualityReport:
    profile = profile or profiling.profile_dataset(df)
    issues: list[QualityIssue] = []
    n_rows = max(len(df), 1)

    # --- completeness -----------------------------------------------------
    for column in profile.columns:
        if column.n_missing == 0:
            continue
        severity = "high" if column.missing_pct >= 50 else "medium" if column.missing_pct >= 15 else "low"
        issues.append(
            QualityIssue(
                severity, "completeness", column.name,
                f"{column.missing_pct:.1f}% of values are missing ({column.n_missing} of {n_rows}).",
                "Fill with mean/median/mode, or drop the column if the gap is structural.",
            )
        )

    # --- uniqueness -------------------------------------------------------
    if profile.duplicate_rows:
        share = profile.duplicate_rows / n_rows * 100
        issues.append(
            QualityIssue(
                "high" if share >= 2 else "medium", "uniqueness", "(all columns)",
                f"{profile.duplicate_rows} exact duplicate row(s) ({share:.1f}%).",
                "Remove duplicates in the Data Cleaning section.",
            )
        )
    identifiers = [c for c in profile.columns if c.is_identifier]
    if identifiers:
        issues.append(
            QualityIssue(
                "low", "uniqueness", ", ".join(c.name for c in identifiers[:3]),
                "Columns look like record identifiers (almost every value is unique).",
                "Exclude them from statistics and charts; keep them for traceability.",
            )
        )

    # --- consistency ------------------------------------------------------
    for column in profile.columns:
        series = df[column.name]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        text = series.dropna().astype(str)
        if text.empty:
            continue
        padded = int((text != text.str.strip()).sum())
        lowered = text.str.strip().str.lower()
        case_variants = int(text.str.strip().nunique() - lowered.nunique())
        if padded:
            issues.append(
                QualityIssue(
                    "medium" if padded / len(text) > 0.02 else "low", "consistency",
                    column.name, f"{padded} value(s) have leading or trailing spaces.",
                    "Standardise text (trim) so the same category is not split in two.",
                )
            )
        if case_variants:
            issues.append(
                QualityIssue(
                    "medium" if case_variants / len(text) > 0.02 else "low", "consistency",
                    column.name,
                    f"{case_variants} value(s) differ only by letter case.",
                    "Standardise text case before grouping or charting.",
                )
            )

    # --- validity ---------------------------------------------------------
    tokens = {t.lower() for t in config.MISSING_TOKENS if t}
    for column in profile.columns:
        series = df[column.name]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        text = series.dropna().astype(str).str.strip().str.lower()
        if text.empty:
            continue
        placeholders = int(text.isin(tokens).sum())
        if placeholders:
            issues.append(
                QualityIssue(
                    "medium" if placeholders / len(text) > 0.05 else "low", "validity",
                    column.name,
                    f"{placeholders} placeholder value(s) such as 'unknown' or 'N/A'.",
                    "Treat placeholders as missing, then impute or drop.",
                )
            )
        numeric_rate = profiling.numeric_parse_rate(series)
        if 0.2 <= numeric_rate < config.NUMERIC_PARSE_THRESHOLD:
            issues.append(
                QualityIssue(
                    "medium", "validity", column.name,
                    f"Mixed types: {numeric_rate:.0%} of values are numeric, the rest are text.",
                    "Convert to numeric and review the values that fail to parse.",
                )
            )

    numeric_columns = [c for c in profile.numeric_columns if not (profile.by_name(c) or profile.columns[0]).is_identifier]
    for name in numeric_columns:
        numeric = profiling.to_numeric(df[name])[0].dropna()
        if len(numeric) < 4:
            continue
        q1, q3 = numeric.quantile(0.25), numeric.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            continue
        outliers = int(((numeric < q1 - config.IQR_FACTOR * iqr) | (numeric > q3 + config.IQR_FACTOR * iqr)).sum())
        if outliers:
            share = outliers / len(numeric)
            issues.append(
                QualityIssue(
                    "medium" if share > 0.05 else "low", "validity", name,
                    f"{outliers} IQR outlier(s) ({share:.1%}) outside "
                    f"[{q1 - config.IQR_FACTOR * iqr:,.2f}, {q3 + config.IQR_FACTOR * iqr:,.2f}].",
                    "Check whether they are real extremes; clip, flag or remove them.",
                )
            )
        if (numeric < 0).any() and name not in ("lat", "lon", "longitude", "latitude"):
            negatives = int((numeric < 0).sum())
            issues.append(
                QualityIssue(
                    "low", "validity", name,
                    f"{negatives} negative value(s) in a column that may not allow them.",
                    "Confirm negative values are meaningful for this column.",
                )
            )

    # --- relevance --------------------------------------------------------
    for column in profile.columns:
        if column.is_constant:
            issues.append(
                QualityIssue(
                    "low", "relevance", column.name,
                    "Only one distinct value; the column carries no information.",
                    "Drop it before modelling.",
                )
            )
        elif column.kind == profiling.CATEGORICAL and column.n_unique > 50 and not column.is_identifier:
            issues.append(
                QualityIssue(
                    "low", "relevance", column.name,
                    f"{column.n_unique} categories; charts will group the tail into 'Other'.",
                    "Group rare levels together before plotting.",
                )
            )

    # --- score ------------------------------------------------------------
    cells = max(n_rows * max(profile.n_columns, 1), 1)
    completeness = 100 * (1 - profile.total_missing / cells)
    uniqueness = 100 * (1 - profile.duplicate_rows / n_rows)

    consistency_cells = 0
    text_cells = 0
    for column in profile.columns:
        series = df[column.name]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        text = series.dropna().astype(str)
        if text.empty:
            continue
        text_cells += len(text)
        consistency_cells += int((text != text.str.strip()).sum())
        lowered = text.str.strip().str.lower()
        consistency_cells += int(text.str.strip().nunique() - lowered.nunique())
    consistency = 100 * (1 - consistency_cells / text_cells) if text_cells else 100.0

    invalid_cells = 0
    for column in profile.columns:
        series = df[column.name]
        if not (pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series)):
            continue
        text = series.dropna().astype(str).str.strip().str.lower()
        invalid_cells += int(text.isin(tokens).sum())
    validity = 100 * (1 - invalid_cells / max(text_cells, 1)) if text_cells else 100.0

    informative = sum(1 for c in profile.columns if not c.is_constant)
    relevance = 100 * informative / max(profile.n_columns, 1)

    scores = {
        "Completeness": round(completeness, 1),
        "Uniqueness": round(uniqueness, 1),
        "Consistency": round(consistency, 1),
        "Validity": round(validity, 1),
        "Relevance": round(relevance, 1),
    }
    weights = {"Completeness": 0.35, "Uniqueness": 0.20, "Consistency": 0.15,
               "Validity": 0.20, "Relevance": 0.10}
    score = round(sum(scores[key] * weights[key] for key in weights), 1)
    return QualityReport(issues=issues, scores=scores, score=score, grade=_grade(score))
