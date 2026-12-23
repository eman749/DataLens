"""Dashboard: the one-screen answer to "what did I just upload?"."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import charts, config, quality, state, statistics
from src.ui import components


def render() -> None:
    df = state.get_df()
    if df is None:
        components.empty("Upload a dataset from the sidebar to begin.")
        return

    profile = state.get_profile()
    quality_report = quality.build_quality_report(df, profile)

    components.section(
        "Dashboard",
        f"{st.session_state.dataset_name} · loaded in {st.session_state.load_seconds:.2f}s",
    )
    for warning in st.session_state.get("load_warnings", []):
        st.caption(f"• {warning}")

    components.kpis(
        [
            ("Rows", f"{profile.n_rows:,}", "Number of records in the working dataset"),
            ("Columns", f"{profile.n_columns}", "Number of columns"),
            ("Missing cells", f"{profile.missing_pct:.1f}%", "Share of all cells that are empty"),
            ("Duplicate rows", f"{profile.duplicate_rows:,}", "Rows that repeat an earlier row exactly"),
            ("Quality score", f"{quality_report.score} ({quality_report.grade})", "0-100 weighted data-quality score"),
        ]
    )

    st.markdown("---")
    components.section(
        "Column overview",
        "Types are inferred from the values, not from the column names.",
    )
    components.dataframe(
        _column_table(profile), height=min(430, 46 + 35 * len(profile.columns))
    )

    st.markdown("---")
    components.section("First and last rows")
    left, right = st.columns(2)
    with left:
        st.caption("First 5 rows")
        components.dataframe(df.head(5))
    with right:
        st.caption("Last 5 rows")
        components.dataframe(df.tail(5))

    st.markdown("---")
    components.section("Descriptive statistics")
    numeric = profile.numeric_columns
    if numeric:
        components.dataframe(statistics.descriptive_table(df, numeric), height=320)
        st.caption(
            "Count, mean, median, mode, standard deviation, quartiles and IQR outliers "
            "for every numeric column."
        )
    else:
        components.empty("This dataset has no numeric columns, so there are no numeric statistics.")

    categorical = profile.categorical_columns
    if categorical:
        with st.expander("Categorical columns at a glance"):
            rows = []
            for column in categorical[:20]:
                table = statistics.frequency_table(df[column], top_n=1)
                rows.append(
                    {
                        "Column": column,
                        "Levels": df[column].nunique(dropna=True),
                        "Most common": table["Value"].iloc[0] if not table.empty else "—",
                        "Count": int(table["Count"].iloc[0]) if not table.empty else 0,
                    }
                )
            components.dataframe(pd.DataFrame(rows))

    st.markdown("---")
    components.section("Suggested charts", "Picked automatically from the column kinds.")
    suggestions = charts.suggested_charts(df, profile, limit=3)
    if suggestions:
        columns = st.columns(len(suggestions))
        for column, (title, figure, note) in zip(columns, suggestions):
            with column:
                components.plot(figure, key=f"dash-{title}", caption=note)
    else:
        components.empty("Not enough suitable columns for an automatic chart yet.")

    st.markdown("---")
    components.section("Data quality summary")
    counts = quality_report.counts
    components.kpis(
        [
            ("High severity", str(counts.get("high", 0)), "Issues that change analysis results"),
            ("Medium severity", str(counts.get("medium", 0)), "Issues worth fixing before presenting"),
            ("Low severity", str(counts.get("low", 0)), "Housekeeping"),
        ]
    )
    components.dataframe(quality_report.issue_table.head(10), caption="Top 10 issues, worst first. Full list in the Export section.")


def _column_table(profile) -> pd.DataFrame:
    rows = []
    for column in profile.columns:
        rows.append(
            {
                "Column": column.name,
                "Pandas dtype": column.dtype,
                "Inferred type": column.kind,
                "Missing %": round(column.missing_pct, 1),
                "Unique": column.n_unique,
                "Identifier": "yes" if column.is_identifier else "",
                "Sample values": " · ".join(column.samples[:2]),
            }
        )
    return pd.DataFrame(rows)
