"""Data Explorer: browse, filter and inspect the working dataset."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import charts, config, state, statistics
from src.ui import components


def render() -> None:
    df = state.get_df()
    if df is None:
        components.empty("Upload a dataset from the sidebar to begin.")
        return

    profile = state.get_profile()
    components.section(
        "Data Explorer",
        "Filter, search and inspect columns. Filters carry over to the analysis pages.",
    )

    filtered, applied = components.filter_frame(df, profile, key_prefix="explorer")
    view = filtered

    st.markdown("---")
    left, middle, right = st.columns([2, 2, 1])
    with left:
        visible = st.multiselect(
            "Columns to show",
            [c.name for c in profile.columns],
            default=[c.name for c in profile.columns][:12],
            key="explorer-visible",
        )
    with middle:
        search = st.text_input("Search all text columns", key="explorer-search",
                               placeholder="type to filter rows")
    with right:
        rows_to_show = st.selectbox("Rows", [25, 50, 100, 250, 1000], index=1, key="explorer-rows")

    if search:
        mask = pd.Series(False, index=view.index)
        for column in view.columns:
            if view[column].dtype == object or pd.api.types.is_string_dtype(view[column]):
                mask |= view[column].astype(str).str.contains(search, case=False, na=False, regex=False)
        view = view[mask]
        applied["Search all text columns"] = search
    state.set_filtered_frame(view if applied else None, applied)

    shown = view[visible] if visible else view
    components.dataframe(
        shown.head(rows_to_show),
        caption=f"Showing {min(len(shown), rows_to_show):,} of {len(shown):,} rows · "
                f"{len(visible)} of {len(profile.columns)} columns",
    )
    from src import export

    components.download_row(
        [
            ("Download this view (CSV)", _csv(shown),
             export.safe_filename(f"{st.session_state.dataset_name}-view", "csv"), "text/csv"),
        ]
    )

    st.markdown("---")
    components.section("Column inspector")
    column = st.selectbox("Pick a column", [c.name for c in profile.columns], key="explorer-column")
    if column:
        _column_card(view, profile.by_name(column))

    st.markdown("---")
    components.section("Column lists")
    left, right = st.columns(2)
    with left:
        st.caption(f"Numeric columns ({len(profile.numeric_columns)})")
        st.write(", ".join(profile.numeric_columns) or "—")
        st.caption(f"Datetime columns ({len(profile.datetime_columns)})")
        st.write(", ".join(profile.datetime_columns) or "—")
    with right:
        st.caption(f"Categorical columns ({len(profile.categorical_columns)})")
        st.write(", ".join(profile.categorical_columns) or "—")
        st.caption(f"Free-text columns ({len(profile.text_columns)})")
        st.write(", ".join(profile.text_columns) or "—")


def _csv(frame: pd.DataFrame) -> bytes:
    from src import export

    return export.df_to_csv_bytes(frame)


def _column_card(frame: pd.DataFrame, info) -> None:
    if info is None:
        return
    components.kpis(
        [
            ("Inferred type", info.kind, "Detected from the values"),
            ("Missing", f"{info.missing_pct:.1f}%", f"{info.n_missing:,} cells"),
            ("Unique", f"{info.n_unique:,}", f"{info.unique_pct:.1f}% of values"),
            ("Pandas dtype", info.dtype, None),
        ]
    )
    for note in info.notes:
        st.caption(f"• {note}")

    if info.is_numeric:
        stats = statistics.describe_series(frame[info.name])
        left, right = st.columns(2)
        with left:
            components.dataframe(
                pd.DataFrame(
                    {
                        "Statistic": ["Count", "Mean", "Median", "Mode", "Std", "Min", "Q1", "Q3", "Max", "Skew", "IQR outliers"],
                        "Value": [
                            stats["count"], stats.get("mean"), stats.get("median"), stats["mode"],
                            stats.get("std"), stats.get("min"), stats.get("q1"), stats.get("q3"),
                            stats.get("max"), stats.get("skew"), stats.get("outliers", 0),
                        ],
                    }
                )
            )
        with right:
            components.plot(charts.histogram(frame, info.name), key=f"insp-hist-{info.name}")
    else:
        table = statistics.multivalue_table(frame, info.name, info.delimiter) if info.delimiter \
            else statistics.frequency_table(frame[info.name], top_n=config.DEFAULT_TOP_N)
        left, right = st.columns(2)
        with left:
            components.dataframe(table, height=380)
        with right:
            components.plot(charts.frequency_bar(frame, info.name), key=f"insp-bar-{info.name}")
