"""DataLens — Automated Data Analysis & Visualization Platform.

Entry point. It owns the shell only: page configuration, the upload and sheet
picker in the sidebar, navigation, and one error boundary around the pages.
Each of the seven sections lives in ``src/ui/``.
"""

from __future__ import annotations

import io
import hashlib
from pathlib import Path

import pandas as pd
import streamlit as st

from src import config, loading, state
from src.ui import (
    cleaning_page,
    dashboard,
    eda_page,
    explorer,
    export_page,
    preprocessing_page,
    visualization,
)

PAGES = {
    "Dashboard": dashboard,
    "Data Explorer": explorer,
    "Data Cleaning": cleaning_page,
    "Exploratory Data Analysis": eda_page,
    "Visualization": visualization,
    "Data Preprocessing": preprocessing_page,
    "Export & Download": export_page,
}

SAMPLE_FILES = {
    "Sample · retail orders (CSV)": "data/sample-retail-orders.csv",
    "Sample · employee records (CSV)": "data/sample-employees.csv",
}

CSS = """
<style>
    .block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1250px; }
    [data-testid="stMetric"] {
        background: #F7FAFC; border: 1px solid #E3EBF0; border-radius: 10px;
        padding: 12px 14px;
    }
    [data-testid="stMetricLabel"] p { font-size: 0.78rem; color: #5C6F7B; }
    [data-testid="stMetricValue"] { font-size: 1.45rem; }
    .app-title { font-size: 1.05rem; font-weight: 700; letter-spacing: .01em; }
    .app-sub { font-size: .78rem; color: #5C6F7B; margin-bottom: .6rem; }
    footer { visibility: hidden; }
</style>
"""


def main() -> None:
    st.set_page_config(
        page_title=f"{config.APP_NAME} · {config.APP_TAGLINE}",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(CSS, unsafe_allow_html=True)
    state.init_session()

    page_name = _sidebar()
    if not state.is_loaded():
        _welcome()
        return

    module = PAGES[page_name]
    try:
        module.render()
    except Exception as exc:  # one boundary so a bad column cannot kill the app
        st.error(
            "This section hit an error while rendering. Your data and cleaning "
            "history are unchanged; try another section or reset the analysis."
        )
        with st.expander("Technical details"):
            st.exception(exc)
    _footer()


def _sidebar() -> str:
    with st.sidebar:
        st.markdown(f"<div class='app-title'>📊 {config.APP_NAME}</div>", unsafe_allow_html=True)
        st.markdown(f"<div class='app-sub'>{config.APP_TAGLINE}</div>", unsafe_allow_html=True)

        uploaded = st.file_uploader(
            "Upload a dataset", type=[ext.lstrip(".") for ext in config.SUPPORTED_EXTENSIONS],
            help=f"CSV, TSV or Excel up to {config.MAX_UPLOAD_MB} MB.",
        )
        if uploaded is not None:
            _load_upload(uploaded)

        with st.expander("Or open a bundled sample"):
            choice = st.selectbox("Sample dataset", ["(none)"] + list(SAMPLE_FILES), key="sample-choice")
            if choice != "(none)" and st.button("Load sample", key="sample-load"):
                path = Path(__file__).parent / SAMPLE_FILES[choice]
                try:
                    loaded = loading.load_path(str(path))
                    state.set_dataset(
                        loaded.df, loaded.name, loaded.sheet_names, loaded.active_sheet,
                        loaded.warnings, loaded.seconds,
                    )
                    st.session_state["_load_sig"] = ("sample", choice)
                    st.success(f"Loaded {loaded.name}.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not load the sample: {exc}")

        st.markdown("---")
        if state.is_loaded():
            page_name = st.radio("Sections", list(PAGES), key="nav")
        else:
            page_name = st.radio("Sections", list(PAGES), key="nav", disabled=True)

        st.markdown("---")
        if state.is_loaded():
            df = state.get_df()
            st.caption(
                f"**{st.session_state.dataset_name}**  \n"
                f"{len(df):,} rows · {df.shape[1]} columns"
            )
            if st.session_state.active_sheet:
                st.caption(f"Sheet: {st.session_state.active_sheet}")
            if st.button("Start over", key="sidebar-reset"):
                state.reset_analysis(keep_dataset=False)
                st.session_state["_load_sig"] = None
                st.rerun()
    return page_name


def _load_upload(uploaded) -> None:
    """Read the upload once per (file, sheet) pair and store it in the session."""
    data = uploaded.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    suffix = Path(uploaded.name).suffix.lower()
    sheet = None

    if suffix in (".xlsx", ".xlsm", ".xls"):
        try:
            sheet_names = pd.ExcelFile(io.BytesIO(data)).sheet_names
        except Exception:
            sheet_names = []
        if len(sheet_names) > 1:
            sheet = st.selectbox("Worksheet", sheet_names, key=f"sheet-{uploaded.name}-{digest}")

    signature = (uploaded.name, digest, sheet)
    if st.session_state.get("_load_sig") == signature:
        return
    try:
        loaded = loading.load_uploaded(uploaded.name, data, sheet)
    except loading.LoadError as exc:
        st.error(f"Could not read that file. {exc}")
        return
    except Exception as exc:  # unexpected parser failure
        st.error(f"Could not read that file: {exc}")
        return
    state.set_dataset(
        loaded.df, loaded.name, loaded.sheet_names, loaded.active_sheet,
        loaded.warnings, loaded.seconds,
    )
    st.session_state["_load_sig"] = signature
    st.success(f"Loaded {loaded.df.shape[0]:,} rows and {loaded.df.shape[1]} columns.")


def _welcome() -> None:
    st.title(f"{config.APP_NAME}")
    st.subheader(config.APP_TAGLINE)
    st.write(
        "Upload any CSV or Excel file and the platform inspects it on its own: "
        "it detects the column types, measures data quality, cleans, explores, "
        "charts, prepares a model-ready table and exports everything. "
        "Nothing here is written for one particular dataset, so a file it has never "
        "seen works exactly the same way."
    )
    columns = st.columns(3)
    sections = [
        ("Dashboard", "Shape, inferred column types, first and last rows, descriptive statistics."),
        ("Data Explorer", "Filter, search and inspect columns; the filtered view feeds the analysis."),
        ("Data Cleaning", "Missing values, duplicates, placeholders, text, types and IQR outliers."),
        ("Exploratory Data Analysis", "Statistics, frequencies, group-by, correlation, two-column tests."),
        ("Visualization", "Histogram, bar, pie, box, scatter, line and correlation heatmap."),
        ("Data Preprocessing", "Imputation, label/one-hot encoding, StandardScaler and MinMaxScaler."),
    ]
    for index, (title, description) in enumerate(sections):
        with columns[index % 3]:
            st.markdown(f"**{title}**")
            st.caption(description)
    st.info(
        "Start with **Upload a dataset** in the sidebar, or open one of the bundled "
        "samples to see the flow end to end."
    )


def _footer() -> None:
    df = state.get_df()
    st.markdown("---")
    st.caption(
        f"{config.APP_NAME} · {df.shape[0]:,} rows x {df.shape[1]} columns in the working "
        f"dataset · {len(st.session_state.cleaning_log)} cleaning step(s) applied"
    )


if __name__ == "__main__":
    main()
