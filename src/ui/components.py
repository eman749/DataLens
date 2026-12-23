"""Small shared UI pieces: KPI cards, tables, chart containers, pickers.

Keeping these here means the page modules describe *what* to show and this
module decides *how*, including small differences between Streamlit versions.
"""

from __future__ import annotations

import inspect

import pandas as pd
import streamlit as st

from src import config, export


def _width_kwargs(func) -> dict:
    """Pick the container-width argument this Streamlit version understands."""
    try:
        params = inspect.signature(func).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins
        return {}
    if "width" in params:
        return {"width": "stretch"}
    if "use_container_width" in params:
        return {"use_container_width": True}
    return {}


_DF_WIDTH = _width_kwargs(st.dataframe)
_PLOT_WIDTH = _width_kwargs(st.plotly_chart)


def section(title: str, description: str | None = None) -> None:
    st.subheader(title)
    if description:
        st.caption(description)


def empty(message: str, icon: str = "🗂️") -> None:
    st.info(f"{icon} {message}")


def kpis(items: list[tuple[str, str, str | None]]) -> None:
    """Row of metric cards: (label, value, help)."""
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items):
        column.metric(label, value, help=help_text)


def dataframe(frame: pd.DataFrame, height: int | None = None, caption: str | None = None) -> None:
    if frame is None or frame.empty:
        st.caption("Nothing to display.")
        return
    kwargs = dict(_DF_WIDTH)
    kwargs["hide_index"] = True
    if height:
        kwargs["height"] = height
    st.dataframe(frame, **kwargs)
    if caption:
        st.caption(caption)


def plot(figure, key: str | None = None, caption: str | None = None) -> None:
    st.plotly_chart(figure, key=key, **dict(_PLOT_WIDTH, config={"displayModeBar": False}))
    if caption:
        st.caption(caption)


def download_row(items: list[tuple[str, bytes, str, str]]) -> None:
    """Row of download buttons: (label, payload, filename, mime)."""
    columns = st.columns(len(items))
    for column, (label, payload, filename, mime) in zip(columns, items):
        column.download_button(
            label, data=payload, file_name=filename, mime=mime,
            key=f"dl-{filename}-{label}", **dict(_DF_WIDTH),
        )


def csv_button(frame: pd.DataFrame, label: str, name: str) -> None:
    st.download_button(
        label, data=export.df_to_csv_bytes(frame),
        file_name=export.safe_filename(name, "csv"), mime="text/csv",
        key=f"csv-{label}-{name}",
    )


def excel_button(frame: pd.DataFrame, label: str, name: str) -> None:
    st.download_button(
        label, data=export.df_to_excel_bytes(frame),
        file_name=export.safe_filename(name, "xlsx"),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"xlsx-{label}-{name}",
    )


def columns_of_kind(profile, *kinds: str) -> list[str]:
    return [c.name for c in profile.columns if c.kind in kinds]


def pick_columns(
    label: str,
    options: list[str],
    default: list[str] | None = None,
    key: str | None = None,
    help_text: str | None = None,
    max_selections: int | None = None,
) -> list[str]:
    if not options:
        st.caption(f"{label}: no suitable columns in this dataset.")
        return []
    chosen = st.multiselect(
        label, options,
        default=[c for c in (default or []) if c in options][:max_selections] if max_selections else
                [c for c in (default or []) if c in options],
        key=key, help=help_text,
    )
    return chosen


def badge(text: str) -> str:
    return f"`{text}`"


def with_columns(items: list[str], limit: int = 6) -> str:
    shown = ", ".join(items[:limit])
    return shown + (" …" if len(items) > limit else "")


def filter_frame(
    df: pd.DataFrame, profile, key_prefix: str = "f"
) -> tuple[pd.DataFrame, dict]:
    """Advanced interactive filtering, built from the column kinds.

    Numeric columns get a range slider, categorical columns a multi-select,
    datetime columns a date range and text columns a substring search. Returns
    the filtered frame plus the filter description for the report.
    """
    applied: dict = {}
    filtered = df
    with st.expander("Advanced filters", expanded=False):
        st.caption(
            "Filters apply to the analysis views on every page until you reset them."
        )
        choices = st.multiselect(
            "Filter on columns", [c.name for c in profile.columns],
            key=f"{key_prefix}-filter-cols",
        )
        for column in choices:
            info = profile.by_name(column)
            series = filtered[column]
            if info.kind == "numeric":
                numeric = pd.to_numeric(series, errors="coerce").dropna()
                if numeric.empty:
                    continue
                low, high = float(numeric.min()), float(numeric.max())
                if low == high:
                    continue
                step = (high - low) / 100 or 1.0
                bounds = st.slider(
                    f"{column}", min_value=low, max_value=high,
                    value=(low, high), step=step, key=f"{key_prefix}-num-{column}",
                )
                filtered = filtered[
                    pd.to_numeric(filtered[column], errors="coerce").between(*bounds)
                ]
                applied[column] = f"{bounds[0]:,.2f} to {bounds[1]:,.2f}"
            elif info.kind == "datetime":
                parsed = pd.to_datetime(series, errors="coerce")
                valid = parsed.dropna()
                if valid.empty:
                    continue
                dates = st.date_input(
                    f"{column}", value=(valid.min().date(), valid.max().date()),
                    key=f"{key_prefix}-dt-{column}",
                )
                if isinstance(dates, tuple) and len(dates) == 2:
                    start, end = pd.Timestamp(dates[0]), pd.Timestamp(dates[1]) + pd.Timedelta(days=1)
                    filtered = filtered[(parsed >= start) & (parsed < end)]
                    applied[column] = f"{dates[0]} to {dates[1]}"
            elif info.kind in ("categorical", "boolean"):
                options = series.dropna().astype(str).value_counts().head(60).index.tolist()
                chosen = st.multiselect(
                    f"{column}", options, key=f"{key_prefix}-cat-{column}"
                )
                if chosen:
                    filtered = filtered[filtered[column].astype(str).isin(chosen)]
                    applied[column] = ", ".join(chosen[:5])
            else:
                query = st.text_input(
                    f"{column} contains", key=f"{key_prefix}-text-{column}"
                )
                if query:
                    filtered = filtered[
                        filtered[column].astype(str).str.contains(query, case=False, na=False, regex=False)
                    ]
                    applied[column] = f"contains '{query}'"

    if applied:
        st.caption(
            f"Filtered: {len(filtered):,} of {len(df):,} rows · "
            + " · ".join(f"{k} ({v})" for k, v in list(applied.items())[:4])
        )
    return filtered, applied
