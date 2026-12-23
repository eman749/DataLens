"""Session-state helpers.

Streamlit re-runs the whole script on every interaction, so every object that
must survive between steps lives in ``st.session_state`` behind these helpers.
Nothing else in the app touches the raw session keys.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import profiling

_DEFAULTS = {
    "raw_df": None,
    "df": None,
    "dataset_name": "",
    "sheet_names": [],
    "active_sheet": None,
    "load_warnings": [],
    "load_seconds": 0.0,
    "cleaning_log": [],
    "gallery": [],
    "prepared_df": None,
    "prep_log": [],
    "profile": None,
    "_profile_dirty": True,
    "filters": {},
    "filtered_df": None,
    "revision": 0,
    "report_html": None,
    "report_pdf": None,
    "report_pdf_error": None,
    "bundle": None,
}


def init_session() -> None:
    """Create any missing session keys. Safe to call on every rerun."""
    for key, value in _DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = value


def is_loaded() -> bool:
    return st.session_state.get("df") is not None


# --- dataset --------------------------------------------------------------

def set_dataset(
    df: pd.DataFrame,
    name: str,
    sheet_names: list[str] | None = None,
    active_sheet: str | None = None,
    warnings: list[str] | None = None,
    load_seconds: float = 0.0,
) -> None:
    """Load a fresh dataset and clear everything derived from the old one."""
    st.session_state.raw_df = df.copy()
    st.session_state.df = df.copy()
    st.session_state.dataset_name = name
    st.session_state.sheet_names = list(sheet_names or [])
    st.session_state.active_sheet = active_sheet
    st.session_state.load_warnings = list(warnings or [])
    st.session_state.load_seconds = load_seconds
    reset_analysis(keep_dataset=True)


def invalidate_reports() -> None:
    """Invalidate outputs immediately when their input data or gallery changes."""
    for key in ("report_html", "report_pdf", "report_pdf_error", "bundle"):
        st.session_state[key] = None


def set_filtered_frame(frame: pd.DataFrame | None, filters: dict) -> None:
    previous = st.session_state.get("filtered_df")
    changed = (previous is None) != (frame is None)
    if previous is not None and frame is not None:
        changed = not previous.equals(frame)
    st.session_state.filtered_df = frame
    st.session_state.filters = filters
    if changed:
        st.session_state.gallery = []
        invalidate_reports()


def reset_analysis(keep_dataset: bool = True) -> None:
    """Clear the working copy, cleaning log, charts and preprocessing."""
    invalidate_reports()
    st.session_state.cleaning_log = []
    st.session_state.gallery = []
    st.session_state.prepared_df = None
    st.session_state.prep_log = []
    st.session_state.filters = {}
    st.session_state.filtered_df = None
    st.session_state._profile_dirty = True
    if keep_dataset and st.session_state.raw_df is not None:
        st.session_state.df = st.session_state.raw_df.copy()
    elif not keep_dataset:
        st.session_state.raw_df = None
        st.session_state.df = None
        st.session_state.dataset_name = ""
    st.session_state.revision += 1


def get_df() -> pd.DataFrame | None:
    return st.session_state.get("df")


def set_df(df: pd.DataFrame) -> None:
    """Replace the working dataframe (after a cleaning step)."""
    invalidate_reports()
    st.session_state.gallery = []
    st.session_state.df = df
    st.session_state._profile_dirty = True
    st.session_state.prepared_df = None
    st.session_state.prep_log = []
    st.session_state.filtered_df = None
    st.session_state.filters = {}
    st.session_state.revision += 1


def undo_last_step() -> bool:
    """Restore the previous state by replaying the cleaning log without the
    last entry. Returns False when there is nothing to undo."""
    log = st.session_state.cleaning_log
    if not log:
        return False
    from src import cleaning

    log.pop()
    df = st.session_state.raw_df.copy()
    for step in log:
        df = cleaning.replay(df, step)
    set_df(df)
    return True


def add_log_entry(step) -> None:
    st.session_state.cleaning_log.append(step)


# --- derived data ---------------------------------------------------------

def get_profile() -> profiling.DatasetProfile:
    """Column profile for the working dataframe, recomputed only when dirty."""
    df = get_df()
    if df is None:
        raise RuntimeError("No dataset loaded")
    if st.session_state.profile is None or st.session_state._profile_dirty:
        st.session_state.profile = profiling.profile_dataset(df)
        st.session_state._profile_dirty = False
    return st.session_state.profile


def profile_for(df: pd.DataFrame) -> profiling.DatasetProfile:
    return profiling.profile_dataset(df)


def working_frame() -> pd.DataFrame:
    """Dataframe that analysis pages should use: filtered when filters are on."""
    filtered = st.session_state.get("filtered_df")
    return filtered if filtered is not None else get_df()


# --- chart gallery --------------------------------------------------------

def add_to_gallery(title: str, figure, note: str = "") -> None:
    """Save a chart and rasterise it once, so downloads and reports stay fast."""
    from src import export

    invalidate_reports()
    png = export.figure_to_png_bytes(figure)
    st.session_state.gallery.append(
        {
            "title": title,
            "figure": figure,
            "note": note,
            "png": png,
            "html": export.figure_to_html(figure),
        }
    )


def clear_gallery() -> None:
    st.session_state.gallery = []
    invalidate_reports()


# --- one-shot feedback messages ------------------------------------------

def set_flash(message: str, kind: str = "success") -> None:
    """Queue a message that survives the rerun triggered by an action."""
    st.session_state["flash"] = {"message": message, "kind": kind}


def show_flash() -> None:
    flash = st.session_state.pop("flash", None)
    if not flash:
        return
    {"success": st.success, "info": st.info, "warning": st.warning}.get(
        flash.get("kind", "success"), st.success
    )(flash["message"])


# --- preprocessing --------------------------------------------------------

def set_prepared(df: pd.DataFrame, log: list) -> None:
    st.session_state.prepared_df = df
    st.session_state.prep_log = log
    invalidate_reports()
