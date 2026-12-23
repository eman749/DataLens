"""Data Cleaning: every operation is chosen by the user, applied on demand,
recorded in a log and reversible."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import charts, cleaning, config, profiling, state
from src.ui import components


def render() -> None:
    df = state.get_df()
    if df is None:
        components.empty("Upload a dataset from the sidebar to begin.")
        return

    profile = state.get_profile()
    state.show_flash()
    components.section(
        "Data Cleaning",
        "Pick an operation, choose the columns, apply. Every change is logged and can be undone.",
    )
    components.kpis(
        [
            ("Rows", f"{len(df):,}", None),
            ("Columns", f"{df.shape[1]}", None),
            ("Missing cells", f"{int(df.isna().sum().sum()):,}", "Across all columns"),
            ("Duplicate rows", f"{int(df.duplicated().sum()):,}", None),
            ("Steps applied", f"{len(st.session_state.cleaning_log)}", "Undo removes the last one"),
        ]
    )

    tabs = st.tabs(
        ["Missing values", "Duplicates", "Placeholders", "Text", "Data types", "Outliers (IQR)", "Custom validation"]
    )
    with tabs[0]:
        _missing_tab(df, profile)
    with tabs[1]:
        _duplicates_tab(df, profile)
    with tabs[2]:
        _placeholders_tab(df, profile)
    with tabs[3]:
        _text_tab(df, profile)
    with tabs[4]:
        _types_tab(df, profile)
    with tabs[5]:
        _outliers_tab(df, profile)
    with tabs[6]:
        _validation_tab(df)

    st.markdown("---")
    _history()


# --- tabs -----------------------------------------------------------------

def _missing_tab(df: pd.DataFrame, profile) -> None:
    summary = cleaning.missing_summary(df)
    with_missing = summary[summary["Missing"] > 0]
    left, right = st.columns([3, 2])
    with left:
        components.dataframe(summary, height=300, caption="Missing values per column, worst first.")
    with right:
        components.plot(charts.missing_bar(df), key="clean-missing-bar")

    st.markdown("##### Handle missing values")
    columns = st.multiselect(
        "Columns to treat",
        [c for c in with_missing["Column"].tolist()] or list(df.columns),
        default=[c for c in with_missing["Column"].tolist()][:8],
        key="clean-missing-cols",
    )
    strategy = st.selectbox("Strategy", cleaning.MISSING_STRATEGIES, index=2, key="clean-missing-strategy")
    value = None
    if strategy == "Constant value":
        value = st.text_input("Constant value", value="Unknown", key="clean-missing-value")
    st.caption(
        "Mean, median and interpolation only apply to numeric columns; on text columns "
        "they fall back to the mode. Dropping rows or columns is permanent for this session."
    )
    if st.button("Apply missing-value handling", type="primary", key="clean-missing-apply"):
        if not columns:
            st.warning("Choose at least one column.")
        else:
            new_df, step = cleaning.fill_missing(df, columns, strategy, value)
            _commit(new_df, step)
            st.rerun()


def _duplicates_tab(df: pd.DataFrame, profile) -> None:
    duplicates = int(df.duplicated().sum())
    st.write(
        f"**{duplicates:,}** exact duplicate rows found "
        f"({duplicates / max(len(df), 1):.2%} of the dataset)."
    )
    if duplicates:
        components.dataframe(
            df[df.duplicated(keep=False)].sort_values(list(df.columns)[:2]).head(20),
            caption="Rows that repeat, shown together.",
        )
    st.markdown("##### Remove duplicates")
    subset = st.multiselect(
        "Compare only these columns (empty = every column)",
        list(df.columns), key="clean-dup-subset",
    )
    keep = st.selectbox("Which copy to keep", ["first", "last"], key="clean-dup-keep")
    if st.button("Remove duplicate rows", type="primary", key="clean-dup-apply"):
        new_df, step = cleaning.remove_duplicates(df, subset or None, keep)
        if step.cells_affected == 0:
            st.info("No duplicates matched that definition; nothing changed.")
        else:
            _commit(new_df, step)
            st.rerun()


def _placeholders_tab(df: pd.DataFrame, profile) -> None:
    st.caption(
        "Values such as 'unknown', 'N/A' or '-' look like data but mean missing. "
        "Converting them to real missing values makes the statistics honest."
    )
    text_columns = [c.name for c in profile.columns
                    if c.kind in (profiling.CATEGORICAL, profiling.TEXT, profiling.BOOLEAN)]
    columns = st.multiselect(
        "Columns to scan", text_columns,
        default=[c for c in text_columns][:8], key="clean-ph-cols",
    )
    tokens = st.multiselect(
        "Treat these as missing", list(config.MISSING_TOKENS),
        default=["unknown", "n/a", "nan", "null", "none", "-", "not specified", "?"],
        key="clean-ph-tokens",
    )
    if st.button("Convert placeholders to missing", type="primary", key="clean-ph-apply"):
        if not columns or not tokens:
            st.warning("Choose at least one column and one token.")
        else:
            new_df, step = cleaning.replace_missing_tokens(df, columns, tokens)
            _commit(new_df, step)
            st.rerun()


def _text_tab(df: pd.DataFrame, profile) -> None:
    report = cleaning.whitespace_report(df)
    if report.empty:
        st.success("No stray spaces, empty strings or case variants found in text columns.")
    else:
        components.dataframe(report, caption="Text inconsistencies that would split one category into several.")

    text_columns = [c.name for c in profile.columns
                    if c.kind in (profiling.CATEGORICAL, profiling.TEXT, profiling.BOOLEAN)]
    columns = st.multiselect("Columns to standardise", text_columns,
                             default=[c for c in text_columns][:8], key="clean-text-cols")
    left, middle, right = st.columns(3)
    with left:
        trim = st.checkbox("Trim spaces", value=True, key="clean-text-trim")
    with middle:
        collapse = st.checkbox("Collapse inner spaces", value=True, key="clean-text-collapse")
    with right:
        case = st.selectbox("Letter case", cleaning.TEXT_CASES, key="clean-text-case")
    if st.button("Standardise text", type="primary", key="clean-text-apply"):
        if not columns:
            st.warning("Choose at least one column.")
        else:
            new_df, step = cleaning.standardize_text(df, columns, trim, case, collapse)
            _commit(new_df, step)
            st.rerun()


def _types_tab(df: pd.DataFrame, profile) -> None:
    st.caption(
        "Convert a column to the type it should have. Values that cannot be parsed "
        "become missing, and the number is reported so nothing disappears silently."
    )
    column = st.selectbox("Column", list(df.columns), key="clean-type-col")
    info = profile.by_name(column)
    if info is not None:
        st.caption(
            f"Current dtype **{info.dtype}**, inferred type **{info.kind}**, "
            f"numeric parse rate **{info.numeric_rate:.0%}**, "
            f"date parse rate **{info.datetime_rate:.0%}**."
        )
        if info.notes:
            for note in info.notes:
                st.caption(f"• {note}")
    target = st.selectbox("Convert to", cleaning.TYPE_TARGETS, key="clean-type-target")
    if st.button("Convert column", type="primary", key="clean-type-apply"):
        new_df, step = cleaning.convert_column(df, column, target)
        _commit(new_df, step)
        st.rerun()


def _outliers_tab(df: pd.DataFrame, profile) -> None:
    numeric = profile.numeric_columns
    if not numeric:
        components.empty("No numeric columns to check for outliers.")
        return
    factor = st.radio("IQR multiplier", config.IQR_FACTORS, horizontal=True,
                      format_func=lambda k: f"{k} x IQR", key="clean-out-k")
    detected = cleaning.detect_outliers(df, numeric, factor)
    if detected:
        table = pd.DataFrame(
            [
                {
                    "Column": name,
                    "Lower bound": round(data["lower"], 3),
                    "Upper bound": round(data["upper"], 3),
                    "Outliers": data["count"],
                    "Outlier %": round(data["pct"], 2),
                    "Min": round(data["min"], 3),
                    "Max": round(data["max"], 3),
                }
                for name, data in detected.items()
            ]
        ).sort_values("Outliers", ascending=False)
        components.dataframe(table, caption="Q1 - k·IQR and Q3 + k·IQR bounds per numeric column.")
    else:
        components.empty("No numeric column has enough variation to compute IQR bounds.")

    columns = st.multiselect(
        "Columns to treat", list(detected.keys()),
        default=[name for name, data in detected.items() if data["count"] > 0][:5],
        key="clean-out-cols",
    )
    action = st.radio("Action", cleaning.OUTLIER_ACTIONS, horizontal=True, key="clean-out-action")
    if st.button("Handle outliers", type="primary", key="clean-out-apply"):
        if not columns:
            st.warning("Choose at least one column.")
        else:
            new_df, step = cleaning.handle_outliers(df, columns, action, factor)
            _commit(new_df, step)
            st.rerun()


def _validation_tab(df: pd.DataFrame) -> None:
    st.caption("Set domain-specific validity rules. IQR outliers are not necessarily errors.")
    column = st.selectbox("Validate column", list(df.columns), key="clean-rule-column")
    rule = st.radio("Rule", ["Numeric range", "Allowed categories"], horizontal=True, key="clean-rule-type")
    lower = upper = allowed = None
    if rule == "Numeric range":
        left, right = st.columns(2)
        with left:
            use_low = st.checkbox("Set minimum", value=True, key="clean-rule-use-min")
            if use_low:
                lower = st.number_input("Minimum", value=0.0, key="clean-rule-min")
        with right:
            use_high = st.checkbox("Set maximum", value=True, key="clean-rule-use-max")
            if use_high:
                upper = st.number_input("Maximum", value=100.0, key="clean-rule-max")
        if lower is None and upper is None:
            st.info("Enable a bound to validate numerical values.")
            return
        if lower is not None and upper is not None and lower > upper:
            st.warning("Minimum cannot exceed maximum.")
            return
    else:
        options = sorted(df[column].dropna().astype(str).unique())
        allowed = st.multiselect("Allowed categories", options, key="clean-rule-allowed")
        if not allowed:
            st.info("Choose one or more valid categories.")
            return
    mask = cleaning.validation_mask(df, column, lower, upper, allowed)
    st.metric("Invalid values", int(mask.sum()))
    components.dataframe(df.loc[mask, [column]].head(20))
    action = st.radio("Handle invalid values", ["Mark invalid as missing", "Flag in new column"], key="clean-rule-action")
    if st.button("Apply validation", type="primary", key="clean-rule-apply"):
        result, step = cleaning.validate_column(df, column, lower, upper, allowed, action)
        _commit(result, step)
        st.rerun()


# --- history --------------------------------------------------------------

def _history() -> None:
    components.section("Cleaning history")
    log = st.session_state.cleaning_log
    if not log:
        components.empty("No cleaning steps applied yet. The original file is untouched.")
        return
    components.dataframe(pd.DataFrame([step.to_dict() for step in log]))
    left, middle, right = st.columns([1, 1, 3])
    with left:
        if st.button("Undo last step", key="clean-undo"):
            if state.undo_last_step():
                state.set_flash("Last step undone. The data is back to the previous state.")
                st.rerun()
    with middle:
        if st.button("Reset all cleaning", key="clean-reset"):
            state.reset_analysis(keep_dataset=True)
            state.set_flash("Working data restored to the uploaded file.")
            st.rerun()
    with right:
        st.caption(
            f"Working data: {len(state.get_df()):,} rows, "
            f"{state.get_df().shape[1]} columns. "
            f"Original: {len(st.session_state.raw_df):,} rows."
        )


def _commit(new_df: pd.DataFrame, step) -> None:
    """Apply a step and queue its confirmation for the next render."""
    if new_df.empty or new_df.shape[1] == 0:
        state.set_flash("This change would remove all rows or columns; nothing was changed.", "warning")
        return
    state.set_df(new_df)
    state.add_log_entry(step)
    state.set_flash(f"{step.label}: {step.detail}")
