"""Exploratory Data Analysis: statistics, frequencies, grouping, correlation
and the relationship between two chosen columns."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import charts, config, profiling, state, statistics
from src.ui import components


def render() -> None:
    df = state.working_frame()
    if df is None:
        components.empty("Upload a dataset from the sidebar to begin.")
        return
    if df.empty:
        components.empty("No rows match the current filters. Adjust them in Data Explorer.")
        return
    profile = profiling.profile_dataset(df)
    components.section(
        "Exploratory Data Analysis",
        "Descriptive statistics, frequency distributions, group-by aggregation and correlations.",
    )
    if state.st.session_state.get("filtered_df") is not None:
        st.caption("Filters from the Data Explorer are active on this page.")

    tabs = st.tabs(["Descriptive statistics", "One column", "Group by", "Correlation", "Two columns"])
    with tabs[0]:
        _descriptive(df, profile)
    with tabs[1]:
        _single_column(df, profile)
    with tabs[2]:
        _group_by(df, profile)
    with tabs[3]:
        _correlation(df, profile)
    with tabs[4]:
        _relationship(df, profile)


def _descriptive(df: pd.DataFrame, profile) -> None:
    scope = st.radio(
        "Columns", ["Numeric only", "Categorical only", "Everything"],
        horizontal=True, key="eda-scope",
    )
    if scope == "Numeric only":
        columns = profile.numeric_columns
    elif scope == "Categorical only":
        columns = profile.categorical_columns
    else:
        columns = [c.name for c in profile.columns]
    if not columns:
        components.empty("No columns match that scope.")
        return
    table = statistics.descriptive_table(df, columns)
    components.dataframe(table, height=360)
    components.download_row(
        [("Download statistics (CSV)", _csv(table), "descriptive-statistics.csv", "text/csv")]
    )
    st.caption(
        "Mean, median, mode, standard deviation, minimum, maximum and quartiles. "
        "For text columns only count, missing, unique and mode are meaningful."
    )


def _single_column(df: pd.DataFrame, profile) -> None:
    column = st.selectbox("Column", [c.name for c in profile.columns], key="eda-col")
    info = profile.by_name(column)
    stats = statistics.describe_series(df[column])
    components.kpis(
        [
            ("Count", f"{stats['count']:,}", None),
            ("Missing", f"{stats['missing_pct']:.1f}%", f"{stats['missing']:,} cells"),
            ("Unique", f"{stats['unique']:,}", None),
            ("Mode", str(stats["mode"])[:24], "Most frequent value"),
        ]
    )
    frequency_download = statistics.multivalue_table(df, column, info.delimiter) if info and info.delimiter else statistics.frequency_table(df[column])
    if info and info.is_numeric:
        components.kpis(
            [
                ("Mean", f"{stats.get('mean', 0):,.2f}", None),
                ("Median", f"{stats.get('median', 0):,.2f}", None),
                ("Std", f"{stats.get('std', 0):,.2f}", None),
                ("Min / Max", f"{stats.get('min', 0):,.1f} / {stats.get('max', 0):,.1f}", None),
            ]
        )
        st.caption(f"Shape: {statistics.skew_note(df[column])}.")
        left, right = st.columns([2, 3])
        with left:
            bins = st.slider("Histogram bins", 5, 100, 30, key="eda-bins")
            log_y = st.checkbox("Log scale on the count axis", key="eda-log")
            clip = st.checkbox("Clip extremes (1-99%)", value=True, key="eda-clip")
        with right:
            components.plot(
                charts.histogram(df, column, bins=bins, log_y=log_y, clip=clip),
                key="eda-hist",
            )
    else:
        delimiter = info.delimiter if info else None
        top_n = st.slider("How many values to show", 5, 40, config.DEFAULT_TOP_N, key="eda-topn")
        if delimiter:
            st.caption(
                f"This column holds several values per row, separated by '{delimiter}'. "
                "Each option is counted once per response. Percent is the share of selections; Percent of responses may sum above 100%."
            )
            table = statistics.multivalue_table(df, column, delimiter).head(top_n)
        else:
            table = statistics.frequency_table(df[column], top_n=top_n)
        left, right = st.columns([2, 3])
        with left:
            components.dataframe(table, height=340)
        with right:
            components.plot(charts.frequency_bar(df, column, top_n=top_n), key="eda-freq")
    components.download_row(
        [("Download this table (CSV)",
          _csv(frequency_download),
          f"frequency-{column}.csv", "text/csv")]
    )


def _group_by(df: pd.DataFrame, profile) -> None:
    categorical = profile.categorical_columns
    numeric = profile.numeric_columns
    if not categorical or not numeric:
        components.empty("Group-by needs at least one categorical column and one numeric column.")
        return
    left, middle, right = st.columns(3)
    with left:
        by = st.multiselect("Group by", categorical, default=categorical[:1], key="eda-groupby")
    with middle:
        values = st.multiselect("Aggregate", numeric, default=numeric[:2], key="eda-values")
    with right:
        aggs = st.multiselect(
            "Aggregations", list(statistics.AGGREGATIONS), default=["mean", "count"],
            key="eda-aggs",
        )
    if not (by and values and aggs):
        st.caption("Choose a grouping column, at least one value column and one aggregation.")
        return
    table = statistics.groupby_table(df, by, values, aggs)
    components.dataframe(table, height=340)
    components.download_row(
        [("Download grouped table (CSV)", _csv(table), "groupby.csv", "text/csv")]
    )
    if not table.empty:
        chart_column = st.selectbox("Plot aggregation", [c for c in table.columns if c not in by], key="eda-group-chart-value")
        top = table.sort_values(chart_column, ascending=False).head(15)
        # Pandas string dtypes may preserve missing values as NA, even after conversion.
        labels = top[by].astype("string").fillna("(Missing)").agg(" | ".join, axis=1)
        values_to_plot = pd.Series(top[chart_column].to_numpy(), index=labels)
        components.plot(
            charts.values_bar(values_to_plot, title=f"{chart_column} by {', '.join(by)}",
                              value_label=chart_column, category_label=" | ".join(by)),
            key="eda-groupby-chart",
        )


def _correlation(df: pd.DataFrame, profile) -> None:
    numeric = profile.numeric_columns
    identifiers = {c.name for c in profile.columns if c.is_identifier}
    candidates = [c for c in numeric if c not in identifiers]
    if len(candidates) < 2:
        components.empty("Need at least two numeric columns that are not identifiers.")
        return
    left, right = st.columns([1, 3])
    with left:
        method = st.selectbox("Method", ["pearson", "spearman", "kendall"], key="eda-corr-method")
        selected = st.multiselect(
            "Columns", candidates, default=candidates[: min(8, len(candidates))],
            key="eda-corr-cols",
        )
        threshold = st.slider("Show pairs stronger than |r|", 0.0, 1.0, 0.3, 0.05, key="eda-corr-thr")
    with right:
        matrix = statistics.correlation_matrix(df, selected or candidates, method)
        if matrix.empty:
            components.empty("Not enough variation across the chosen columns to correlate.")
            return
        components.plot(charts.correlation_heatmap(matrix), key="eda-corr-heat")
    pairs = statistics.correlation_pairs(df[selected or candidates], method, threshold)
    if pairs.empty:
        st.caption("No pair passes the strength threshold.")
    else:
        components.dataframe(pairs, caption="Pairs ranked by absolute correlation.")
        best = pairs.iloc[0]
        st.info(
            f"Strongest link: **{best['Column A']}** and **{best['Column B']}** "
            f"({best['Correlation']}, {best['Strength']}). Correlation is not causation: "
            "check the scatter plot before drawing conclusions."
        )
        components.download_row(
            [("Download correlation pairs (CSV)", _csv(pairs), "correlation-pairs.csv", "text/csv")]
        )


def _relationship(df: pd.DataFrame, profile) -> None:
    columns = [c.name for c in profile.columns]
    left, right = st.columns(2)
    with left:
        x = st.selectbox("First column", columns, index=0, key="eda-x")
    with right:
        default_y = columns[1] if len(columns) > 1 else columns[0]
        y = st.selectbox("Second column", columns, index=min(1, len(columns) - 1), key="eda-y")
    if x == y:
        st.caption("Pick two different columns.")
        return
    result = statistics.relationship_summary(df, x, y)
    st.write(result.get("summary", "No summary available."))
    detail_rows = {k: v for k, v in result.items() if k in
                   ("test", "n", "pearson_r", "pearson_p", "spearman_r", "spearman_p",
                    "f_stat", "p_value", "eta_squared", "chi2", "dof", "cramers_v", "slope")}
    if detail_rows:
        components.dataframe(
            pd.DataFrame(
                {
                    "Measure": list(detail_rows.keys()),
                    "Value": [
                        f"{v:,.4f}" if isinstance(v, float) else str(v)
                        for v in detail_rows.values()
                    ],
                }
            )
        )
    kind_x, kind_y = result["kind_x"], result["kind_y"]
    if kind_x == "numeric" and kind_y == "numeric":
        components.plot(charts.scatter(df, x, y), key="eda-rel-scatter")
    elif "numeric" in (kind_x, kind_y):
        numeric_col = y if kind_y == "numeric" else x
        group_col = x if kind_y == "numeric" else y
        components.plot(charts.box_plot(df, numeric_col, by=group_col, top_n=10), key="eda-rel-box")
        means = result.get("group_means")
        if isinstance(means, pd.DataFrame):
            components.dataframe(means.reset_index().rename(columns={"group": group_col}))
    else:
        table = statistics.crosstab_table(df, x, y)
        components.dataframe(table.reset_index(), caption="Counts per combination of the two columns.")
        components.plot(
            charts.bar_chart(df[y], top_n=12, horizontal=True, title=f"Distribution of {y}"),
            key="eda-rel-bar",
        )


def _csv(frame: pd.DataFrame) -> bytes:
    from src import export

    return export.df_to_csv_bytes(frame)
