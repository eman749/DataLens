"""Data Preprocessing: imputation, encoding and scaling, configured by the user.

The prepared table is a separate artefact: the working dataset is never
overwritten, so the cleaning history stays truthful.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import cleaning, config, export, preprocessing, profiling, state
from src.ui import components


def render() -> None:
    df = state.get_df()
    if df is None:
        components.empty("Upload a dataset from the sidebar to begin.")
        return
    profile = state.get_profile()
    defaults = preprocessing.default_selection(df)

    components.section(
        "Data Preprocessing",
        "Build a machine-learning-ready table. The working dataset is left untouched.",
    )
    st.caption(
        "Encoding applies to categorical columns, scaling applies to numeric columns. "
        "Anything that does not fit is skipped and the reason is shown."
    )

    with_missing = [c.name for c in profile.columns if c.n_missing > 0]

    st.markdown("##### 1 · Missing data handling")
    left, middle = st.columns([2, 3])
    with left:
        strategy = st.selectbox(
            "Strategy", ["(leave as is)"] + [s for s in cleaning.MISSING_STRATEGIES
                                            if s not in ("Drop column",)],
            key="prep-missing-strategy",
        )
    with middle:
        missing_columns = st.multiselect(
            "Columns", with_missing, default=with_missing[:10], key="prep-missing-cols"
        )

    st.markdown("##### 2 · Categorical encoding")
    left, right = st.columns(2)
    with left:
        label_columns = st.multiselect(
            "Label Encoding", profile.categorical_columns,
            default=defaults["label"], key="prep-label",
            help="Each level becomes an integer code. Use for ordinal data or tree models.",
        )
    with right:
        onehot_columns = st.multiselect(
            "One-Hot Encoding", profile.categorical_columns,
            default=defaults["onehot"], key="prep-onehot",
            help="Each level becomes its own 0/1 column. Use for linear models and distance-based methods.",
        )
    max_cardinality = st.slider(
        "Maximum categories for one-hot encoding", 2, 100,
        config.ONE_HOT_MAX_CARDINALITY, key="prep-onehot-max",
    )
    drop_first = st.checkbox(
        "Drop the first level of each one-hot block (avoids collinearity)",
        value=False, key="prep-onehot-drop",
    )

    st.markdown("##### 3 · Feature scaling")
    left, right = st.columns([3, 1])
    with left:
        scale_columns = st.multiselect(
            "Numeric columns to scale", profile.numeric_columns,
            default=defaults["scale"], key="prep-scale",
            help="Scaling changes magnitudes only; it never changes the shape of a distribution.",
        )
    with right:
        scaler = st.selectbox("Scaler", list(config.SCALE_METHODS), key="prep-scaler")
    st.caption(
        "StandardScaler gives mean 0 and standard deviation 1 (good for most models). "
        "MinMaxScaler maps values into [0, 1] (good for bounded inputs and neural networks)."
    )

    if st.button("Run preprocessing", type="primary", key="prep-run"):
        result = preprocessing.build_prepared(
            df,
            None if strategy == "(leave as is)" else strategy,
            missing_columns,
            label_columns,
            onehot_columns,
            scale_columns,
            scaler,
            drop_first,
            max_cardinality,
        )
        state.set_prepared(result.df, result.steps)
        st.session_state["prep-skipped"] = result.skipped
        st.success(
            f"Prepared table built: {result.df.shape[0]:,} rows x {result.df.shape[1]} columns."
        )

    prepared = st.session_state.get("prepared_df")
    st.markdown("---")
    if prepared is None:
        components.empty("Run preprocessing to build the prepared table.")
        return

    components.section("Prepared dataset")
    components.kpis(
        [
            ("Rows", f"{prepared.shape[0]:,}", None),
            ("Columns", f"{prepared.shape[1]}", f"from {df.shape[1]}"),
            ("Missing cells", f"{int(prepared.isna().sum().sum()):,}", None),
            ("Steps", f"{len(st.session_state.prep_log)}", None),
        ]
    )
    components.dataframe(prepared.head(50), height=340, caption="First 50 rows of the prepared table.")

    steps = st.session_state.prep_log
    if steps:
        components.dataframe(pd.DataFrame([step.to_dict() for step in steps]),
                             caption="Preprocessing applied, in order.")
    skipped = st.session_state.get("prep-skipped", [])
    if skipped:
        components.dataframe(
            pd.DataFrame(skipped, columns=["Column", "Why it was skipped"]),
            caption="Columns that were left alone.",
        )

    components.download_row(
        [
            ("Prepared data (CSV)", export.df_to_csv_bytes(prepared), "prepared-data.csv", "text/csv"),
            ("Prepared data (Excel)", export.df_to_excel_bytes(prepared), "prepared-data.xlsx",
             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ]
    )
