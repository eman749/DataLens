"""Plotly chart builders.

Each function takes data plus explicit columns and returns a figure. Type
compatibility lives in ``config.CHART_REQUIREMENTS`` and is checked by the UI
before a figure is built, so an impossible chart is never attempted.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src import config, profiling, statistics


# --- shared styling -------------------------------------------------------

def apply_theme(
    fig: go.Figure,
    title: str = "",
    x_title: str | None = None,
    y_title: str | None = None,
    height: int = config.CHART_HEIGHT,
) -> go.Figure:
    fig.update_layout(
        template=config.PLOTLY_TEMPLATE,
        title={"text": title, "x": 0.01, "xanchor": "left", "font": {"size": 16}},
        height=height,
        margin={"l": 10, "r": 20, "t": 60, "b": 10},
        colorway=list(config.PALETTE),
        hovermode="closest",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.0, "x": 0},
        font={"family": "Segoe UI, Roboto, Helvetica, Arial, sans-serif", "size": 13},
    )
    if x_title is not None:
        fig.update_xaxes(title_text=x_title, automargin=True)
    if y_title is not None:
        fig.update_yaxes(title_text=y_title, automargin=True)
    return fig


def _numeric(df: pd.DataFrame, column: str) -> pd.Series:
    return profiling.to_numeric(df[column])[0]


def _collapse_tail(counts: pd.Series, top_n: int) -> pd.Series:
    """Keep the top categories and fold the rest into 'Other'."""
    if len(counts) <= top_n:
        return counts
    head = counts.head(top_n)
    tail_total = counts.iloc[top_n:].sum()
    return pd.concat([head, pd.Series({"Other": tail_total})])


def _empty(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message, showarrow=False, font={"size": 14, "color": "#666"},
        xref="paper", yref="paper", x=0.5, y=0.5,
    )
    fig.update_layout(
        template=config.PLOTLY_TEMPLATE, height=config.CHART_HEIGHT,
        xaxis={"visible": False}, yaxis={"visible": False},
        margin={"l": 10, "r": 10, "t": 30, "b": 10},
    )
    return fig


# --- charts ---------------------------------------------------------------

def histogram(
    df: pd.DataFrame,
    column: str,
    bins: int = 30,
    log_y: bool = False,
    clip: bool = False,
) -> go.Figure:
    """Distribution of one numeric column.

    ``clip`` trims the view to the 1st-99th percentile so a single extreme value
    cannot flatten the shape; the title says so when it is on.
    """
    values = _numeric(df, column).dropna()
    if values.empty:
        return _empty(f"'{column}' has no numeric values to plot.")
    clipped_note = ""
    if clip and len(values) >= 20:
        low, high = values.quantile(0.01), values.quantile(0.99)
        inside = values[(values >= low) & (values <= high)]
        if len(inside) > 5:
            clipped_note = f" (view clipped to the 1st-99th percentile: {low:,.2f} to {high:,.2f})"
            values = inside
    fig = px.histogram(
        values, nbins=bins, color_discrete_sequence=[config.PALETTE[0]],
    )
    fig.update_traces(marker_line_width=0.5, marker_line_color="white")
    fig.update_layout(bargap=0.04, showlegend=False)
    if log_y:
        fig.update_yaxes(type="log")
    return apply_theme(fig, f"Distribution of {column}{clipped_note}", column, "Frequency")


def bar_chart(
    series: pd.Series,
    top_n: int = config.DEFAULT_TOP_N,
    horizontal: bool = False,
    title: str | None = None,
) -> go.Figure:
    counts = series.value_counts(dropna=True)
    if counts.empty:
        return _empty("This column has no values to count.")
    counts = _collapse_tail(counts, top_n)
    counts = counts.iloc[::-1] if horizontal else counts
    fig = go.Figure(
        go.Bar(
            x=counts.values if horizontal else counts.index.astype(str),
            y=counts.index.astype(str) if horizontal else counts.values,
            orientation="h" if horizontal else "v",
            marker_color=config.PALETTE[1],
            text=counts.values,
            textposition="auto",
            hovertemplate="%{x}: %{y}<extra></extra>" if horizontal else "%{x}: %{y}<extra></extra>",
        )
    )
    label = title or f"Counts by {series.name}"
    x_title = None if horizontal else str(series.name)
    y_title = str(series.name) if horizontal else "Count"
    return apply_theme(fig, label, x_title, y_title)


def values_bar(values: pd.Series, *, horizontal: bool = True, title: str = "", value_label: str = "Value", category_label: str = "Category", top_n: int | None = None) -> go.Figure:
    """Plot already aggregated figures directly: never count their frequencies again."""
    values = values.dropna()
    if top_n is not None:
        values = values.head(top_n)
    if values.empty:
        return _empty("No values to plot.")
    if horizontal:
        values = values.iloc[::-1]
    labels = values.index.astype(str)
    fig = go.Figure(go.Bar(x=values.values if horizontal else labels, y=labels if horizontal else values.values,
                           orientation="h" if horizontal else "v", marker_color=config.PALETTE[1],
                           text=values.values, textposition="auto"))
    return apply_theme(fig, title, value_label if horizontal else category_label, category_label if horizontal else value_label)


def pie_chart(
    series: pd.Series, top_n: int = 8, title: str | None = None
) -> go.Figure:
    counts = series.value_counts(dropna=True)
    if counts.empty:
        return _empty("This column has no values to count.")
    counts = _collapse_tail(counts, top_n)
    fig = go.Figure(
        go.Pie(
            labels=counts.index.astype(str),
            values=counts.values,
            hole=0,
            marker={"colors": list(config.PALETTE)},
            textinfo="percent+label",
            hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
        )
    )
    return apply_theme(fig, title or f"Share of {series.name}", None, None)


def box_plot(
    df: pd.DataFrame,
    y: str,
    by: str | None = None,
    top_n: int = config.DEFAULT_TOP_N,
    points: str = "outliers",
) -> go.Figure:
    values = _numeric(df, y)
    if values.dropna().empty:
        return _empty(f"'{y}' has no numeric values to plot.")
    if by:
        frame = pd.DataFrame({"group": df[by].astype(str), "value": values}).dropna()
        frame = frame[frame["group"] != "nan"]
        if frame.empty:
            return _empty("No overlapping values for the chosen columns.")
        keep = frame["group"].value_counts().head(top_n).index
        frame = frame[frame["group"].isin(keep)]
        fig = px.box(
            frame, x="group", y="value", color="group", points=points,
            color_discrete_sequence=list(config.PALETTE),
        )
        fig.update_layout(showlegend=False)
        return apply_theme(fig, f"{y} by {by}", by, y)
    fig = px.box(
        values.dropna(), points=points, color_discrete_sequence=[config.PALETTE[3]]
    )
    return apply_theme(fig, f"Box plot of {y}", y, "Value")


def scatter(
    df: pd.DataFrame,
    x: str,
    y: str,
    color: str | None = None,
    opacity: float = 0.65,
    trend: bool = True,
    sample: int = 5000,
) -> go.Figure:
    frame = pd.DataFrame({"x": _numeric(df, x), "y": _numeric(df, y)})
    if color:
        frame["color"] = df[color].astype(str)
    frame = frame.dropna(subset=["x", "y"])
    if frame.empty:
        return _empty("No complete numeric pairs for these columns.")
    if len(frame) > sample:
        frame = frame.sample(sample, random_state=42)

    fig = px.scatter(
        frame, x="x", y="y", color="color" if color else None,
        opacity=opacity, color_discrete_sequence=list(config.PALETTE),
    )
    fig.update_traces(marker={"size": 7, "line": {"width": 0.3, "color": "white"}})

    if trend and frame["x"].nunique() > 1:
        slope, intercept = np.polyfit(frame["x"], frame["y"], 1)
        line_x = np.linspace(frame["x"].min(), frame["x"].max(), 50)
        fig.add_trace(
            go.Scatter(
                x=line_x, y=slope * line_x + intercept, mode="lines",
                name=f"Trend (slope {slope:,.3g})",
                line={"color": "#444", "dash": "dash", "width": 2},
            )
        )
        r = frame["x"].corr(frame["y"])
        subtitle = f"r = {r:.3f}"
    else:
        subtitle = ""
    return apply_theme(fig, f"{y} vs {x} {subtitle}".strip(), x, y)


def line_chart(
    df: pd.DataFrame,
    x: str,
    y: str,
    agg: str = "mean",
    color: str | None = None,
) -> go.Figure:
    frame = pd.DataFrame({"x": df[x], "y": _numeric(df, y)})
    if color:
        frame["color"] = df[color].astype(str)
    frame = frame.dropna(subset=["x", "y"])
    if frame.empty:
        return _empty("No complete rows for the chosen columns.")

    x_profile = profiling.profile_column(df[x])
    if x_profile.kind == profiling.DATETIME:
        frame["x"] = profiling.to_datetime(df[x])[0].reindex(frame.index)
        frame = frame.dropna(subset=["x"]).sort_values("x")
    elif not x_profile.is_numeric:
        frame["x"] = frame["x"].astype(str)

    group_cols = ["x"] + (["color"] if color else [])
    grouped = frame.groupby(group_cols, as_index=False)["y"].agg(agg)
    grouped = grouped.sort_values("x")
    fig = px.line(
        grouped, x="x", y="y", color="color" if color else None, markers=True,
        color_discrete_sequence=list(config.PALETTE),
    )
    return apply_theme(fig, f"{agg.title()} of {y} by {x}", x, f"{y} ({agg})")


def correlation_heatmap(
    corr: pd.DataFrame, title: str = "Correlation heatmap", mask_upper: bool = False
) -> go.Figure:
    if corr.empty or corr.shape[1] < 2:
        return _empty("Need at least two numeric columns with variation.")
    values = corr.copy()
    if mask_upper:
        values = values.where(
            np.tril(np.ones(values.shape)).astype(bool)
        )
    fig = go.Figure(
        go.Heatmap(
            z=values.values,
            x=list(values.columns),
            y=list(values.index),
            colorscale=config.DIVERGING_SCALE,
            zmin=-1, zmax=1,
            text=np.round(values.values, 2),
            texttemplate="%{text}",
            hovertemplate="%{y} / %{x}: %{z:.3f}<extra></extra>",
            colorbar={"title": "r"},
        )
    )
    return apply_theme(fig, title, None, None, height=max(360, 26 * len(values.columns) + 160))


def missing_bar(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    missing = df.isna().mean().mul(100).sort_values(ascending=True)
    missing = missing[missing > 0].tail(top_n)
    if missing.empty:
        return _empty("No missing values in the current data.")
    fig = go.Figure(
        go.Bar(
            x=missing.values, y=missing.index.astype(str), orientation="h",
            marker_color=config.PALETTE[3],
            text=[f"{v:.1f}%" for v in missing.values], textposition="auto",
        )
    )
    return apply_theme(fig, "Missing values by column (%)", "Missing %", None,
                       height=max(300, 22 * len(missing) + 120))


def frequency_bar(df: pd.DataFrame, column: str, delimiter: str | None = None,
                  top_n: int = 15, horizontal: bool = True) -> go.Figure:
    """Bar chart of counts, exploding multi-select columns when detected."""
    profile = profiling.profile_column(df[column])
    if delimiter or profile.delimiter:
        table = statistics.multivalue_table(df, column, delimiter or profile.delimiter or ";")
        counts = pd.Series(table.set_index("Value")["Count"])
        return values_bar(counts, top_n=top_n, horizontal=horizontal,
                          title=f"Most common values in {column} (multi-select)",
                          value_label="Respondents selecting option", category_label=column)
    return bar_chart(df[column], top_n=top_n, horizontal=horizontal)


# --- suggestions ----------------------------------------------------------

def suggested_charts(df: pd.DataFrame, profile: profiling.DatasetProfile,
                     limit: int = 3) -> list[tuple[str, go.Figure, str]]:
    """Pick a few charts that make sense for this dataset, without guessing names."""
    charts: list[tuple[str, go.Figure, str]] = []
    numeric = [c for c in profile.numeric_columns
               if not (profile.by_name(c) or profile.columns[0]).is_identifier]
    categorical = [c for c in profile.categorical_columns
                   if (profile.by_name(c) or profile.columns[0]).n_unique > 1]
    categorical.sort(key=lambda c: (profile.by_name(c).n_unique, c))

    if categorical:
        column = categorical[0]
        charts.append((
            f"Top values of {column}",
            bar_chart(df[column], top_n=10, horizontal=True),
            f"Most frequent categories in {column}.",
        ))
    if numeric:
        column = numeric[0]
        charts.append((
            f"Distribution of {column}",
            histogram(df, column),
            f"{statistics.skew_note(df[column]) or 'distribution'} of {column}.",
        ))
    if numeric and categorical:
        charts.append((
            f"{numeric[0]} by {categorical[0]}",
            box_plot(df, numeric[0], by=categorical[0], top_n=8),
            f"Spread of {numeric[0]} across the most common groups of {categorical[0]}.",
        ))
    elif len(numeric) >= 2:
        charts.append((
            f"{numeric[1]} vs {numeric[0]}",
            scatter(df, numeric[0], numeric[1]),
            "Scatter of the first two numeric columns with a fitted trend line.",
        ))
    return charts[:limit]
