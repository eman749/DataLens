"""Visualization: build any of the seven chart types, then keep the good ones
in a gallery that feeds the report and the downloads."""

from __future__ import annotations

import streamlit as st

from src import charts, config, export, profiling, state, statistics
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
        "Visualization",
        "Choose a chart type, then the columns. Only combinations that make sense are offered.",
    )

    chart_type = st.selectbox("Chart type", config.CHART_TYPES, key="viz-type")
    figure, title, note = _build(df, profile, chart_type)

    if figure is not None:
        components.plot(figure, key=f"viz-{chart_type}")
        left, middle, right = st.columns([2, 1, 1])
        with left:
            custom = st.text_input("Chart title for the gallery", value=title, key="viz-title")
        with middle:
            if st.button("Add to gallery", key="viz-add"):
                with st.spinner("Rendering the chart image…"):
                    state.add_to_gallery(custom or title, figure, note)
                st.success("Chart added to the gallery. HTML always works; PNG is available when the image engine works.")
        with right:
            st.download_button(
                "Download chart (HTML)", data=export.figure_to_html(figure),
                file_name=export.safe_filename(custom or title, "html"),
                mime="text/html", key="viz-download",
            )

    st.markdown("---")
    _gallery(df, profile)

    st.markdown("---")
    components.section("Suggested charts", "Generated from the column kinds in this dataset.")
    suggestions = charts.suggested_charts(df, profile, limit=3)
    if suggestions:
        columns = st.columns(len(suggestions))
        for column, (suggestion_title, suggestion_figure, suggestion_note) in zip(columns, suggestions):
            with column:
                components.plot(suggestion_figure, key=f"viz-sug-{suggestion_title}",
                                caption=suggestion_note)
                if st.button("Add", key=f"viz-sug-add-{suggestion_title}"):
                    with st.spinner("Rendering the chart image…"):
                        state.add_to_gallery(suggestion_title, suggestion_figure, suggestion_note)
                    st.success("Added to the gallery.")


def _build(df, profile, chart_type: str):
    numeric = [c for c in profile.numeric_columns
               if not (profile.by_name(c) or profile.columns[0]).is_identifier]
    categorical = [c for c in profile.categorical_columns]
    datetime_cols = profile.datetime_columns

    if chart_type == "Histogram":
        options = numeric + datetime_cols
        if not options:
            components.empty("A histogram needs a numeric or datetime column.")
            return None, "", ""
        column = st.selectbox("Column", options, key="viz-hist-col")
        left, middle, right = st.columns(3)
        with left:
            bins = st.slider("Bins", 5, 100, 30, key="viz-hist-bins")
        with middle:
            log_y = st.checkbox("Log count axis", key="viz-hist-log")
        with right:
            clip = st.checkbox("Clip extremes (1-99%)", value=True, key="viz-hist-clip",
                               help="Keeps one extreme value from flattening the rest of the chart.")
        return (charts.histogram(df, column, bins=bins, log_y=log_y, clip=clip),
                f"Distribution of {column}", f"Histogram of {column} with {bins} bins.")

    if chart_type == "Bar Chart":
        options = list(dict.fromkeys(categorical + [c.name for c in profile.columns if c.delimiter]))
        if not options:
            components.empty("A bar chart needs a categorical or multi-select column.")
            return None, "", ""
        column = st.selectbox("Column", options, key="viz-bar-col")
        left, right = st.columns(2)
        with left:
            top_n = st.slider("Categories shown", 3, 40, config.DEFAULT_TOP_N, key="viz-bar-top")
        with right:
            horizontal = st.checkbox("Horizontal bars", value=True, key="viz-bar-horiz")
        return (charts.frequency_bar(df, column, top_n=top_n, horizontal=horizontal),
                f"Counts by {column}", f"Frequency of the top {top_n} values of {column}.")

    if chart_type == "Pie Chart":
        if not categorical:
            components.empty("A pie chart needs a categorical column.")
            return None, "", ""
        column = st.selectbox("Column", categorical, key="viz-pie-col")
        top_n = st.slider("Slices", 2, 15, 6, key="viz-pie-top")
        return (charts.pie_chart(df[column], top_n=top_n),
                f"Share of {column}", f"Share of each {column} level; the tail is grouped as 'Other'.")

    if chart_type == "Box Plot":
        if not numeric:
            components.empty("A box plot needs a numeric column.")
            return None, "", ""
        column = st.selectbox("Numeric column", numeric, key="viz-box-y")
        group = st.selectbox("Group by (optional)", ["(none)"] + categorical, key="viz-box-by")
        top_n = st.slider("Groups shown", 3, 25, 10, key="viz-box-top")
        by = None if group == "(none)" else group
        title = f"{column} by {by}" if by else f"Box plot of {column}"
        return (charts.box_plot(df, column, by=by, top_n=top_n), title,
                f"Quartiles and outliers of {column}" + (f" across {by}." if by else "."))

    if chart_type == "Scatter Plot":
        if len(numeric) < 2:
            components.empty("A scatter plot needs two numeric columns.")
            return None, "", ""
        left, middle, right = st.columns(3)
        with left:
            x = st.selectbox("X axis", numeric, index=0, key="viz-sc-x")
        with middle:
            y = st.selectbox("Y axis", numeric, index=min(1, len(numeric) - 1), key="viz-sc-y")
        with right:
            color = st.selectbox("Colour by (optional)", ["(none)"] + categorical, key="viz-sc-color")
        trend = st.checkbox("Show trend line", value=True, key="viz-sc-trend")
        if x == y:
            st.warning("Choose two different columns for the axes.")
            return None, "", ""
        colour = None if color == "(none)" else color
        return (charts.scatter(df, x, y, color=colour, trend=trend),
                f"{y} vs {x}", f"Scatter of {y} against {x}" + (f", coloured by {colour}." if colour else "."))

    if chart_type == "Line Chart":
        x_options = datetime_cols + numeric + categorical
        if not numeric or not x_options:
            components.empty("A line chart needs a numeric column plus an x axis column.")
            return None, "", ""
        left, middle, right = st.columns(3)
        with left:
            x = st.selectbox("X axis", x_options, key="viz-line-x")
        with middle:
            y = st.selectbox("Y axis", numeric, key="viz-line-y")
        with right:
            agg = st.selectbox("Aggregate duplicates by", ["mean", "sum", "median", "count"], key="viz-line-agg")
        color = st.selectbox("Colour by (optional)", ["(none)"] + categorical, key="viz-line-color")
        colour = None if color == "(none)" else color
        return (charts.line_chart(df, x, y, agg=agg, color=colour),
                f"{agg.title()} of {y} by {x}", f"Line chart of {y} aggregated by {x}.")

    if chart_type == "Correlation Heatmap":
        candidates = [c for c in numeric]
        if len(candidates) < 2:
            components.empty("A correlation heatmap needs at least two numeric columns.")
            return None, "", ""
        left, right = st.columns([3, 1])
        with left:
            selected = st.multiselect(
                "Columns", candidates,
                default=candidates[: min(10, len(candidates))], key="viz-heat-cols",
            )
        with right:
            method = st.selectbox("Method", ["pearson", "spearman", "kendall"], key="viz-heat-method")
        matrix = statistics.correlation_matrix(df, selected or candidates, method)
        return (charts.correlation_heatmap(matrix, title=f"{method.title()} correlation"),
                f"Correlation heatmap ({method})", "Diverging scale from -1 to +1.")

    return None, "", ""


def _gallery(df, profile) -> None:
    gallery = st.session_state.gallery
    components.section("Chart gallery", f"{len(gallery)} chart(s) saved for the report.")
    if not gallery:
        components.empty("Nothing saved yet. Build a chart and press 'Add to gallery'.")
        return
    for index, item in enumerate(gallery):
        left, right = st.columns([4, 1])
        with left:
            components.plot(item["figure"], key=f"gallery-{index}")
            if item.get("note"):
                st.caption(item["note"])
        with right:
            payload, extension = export.gallery_bytes(item)
            st.download_button(
                "PNG" if extension == "png" else "HTML", data=payload,
                file_name=export.safe_filename(item["title"], extension),
                mime="image/png" if extension == "png" else "text/html",
                key=f"gallery-dl-{index}",
            )
            if st.button("Remove", key=f"gallery-rm-{index}"):
                st.session_state.gallery.pop(index)
                state.invalidate_reports()
                st.rerun()
    if st.button("Clear gallery", key="gallery-clear"):
        state.clear_gallery()
        st.rerun()
