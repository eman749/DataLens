"""Export & Download: datasets, quality report, analysis report, charts."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src import (
    config, export, profiling, quality, report, state, statistics,
)
from src.ui import components


def render() -> None:
    df = state.get_df()
    if df is None:
        components.empty("Upload a dataset from the sidebar to begin.")
        return
    profile = state.get_profile()
    components.section(
        "Export & Download",
        "Cleaned data, the analysis report, the quality report and every saved chart.",
    )

    tabs = st.tabs(["Cleaned data", "Analysis report", "Quality report", "Charts", "Everything"])
    with tabs[0]:
        _data(df)
    with tabs[1]:
        _report(df, profile)
    with tabs[2]:
        _quality(df, profile)
    with tabs[3]:
        _charts()
    with tabs[4]:
        _bundle(df, profile)


def _data(df: pd.DataFrame) -> None:
    prepared = st.session_state.get("prepared_df")
    components.kpis(
        [
            ("Working rows", f"{len(df):,}", None),
            ("Working columns", f"{df.shape[1]}", None),
            ("Cleaning steps", f"{len(st.session_state.cleaning_log)}", None),
            ("Prepared table", "ready" if prepared is not None else "not built", None),
        ]
    )
    components.dataframe(df.head(20), caption="Preview of the data that will be exported.")
    sheets = {"cleaned_data": df}
    if prepared is not None:
        sheets["prepared_data"] = prepared
    components.download_row(
        [
            ("Download cleaned CSV", export.df_to_csv_bytes(df), "cleaned-data.csv", "text/csv"),
            ("Download cleaned Excel", export.df_to_excel_bytes(sheets), "cleaned-data.xlsx",
             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ]
    )
    st.caption(
        "CSV is UTF-8 with a byte-order mark so Excel opens accented text correctly. "
        "The Excel file keeps the prepared table on a second sheet when one exists."
    )


def _report(df: pd.DataFrame, profile) -> None:
    st.caption(
        "The report collects the dataset summary, quality findings, descriptive statistics, "
        "cleaning and preprocessing log, and the charts saved in the gallery."
    )
    gallery_count = len(st.session_state.gallery)
    st.write(f"Charts in the gallery: **{gallery_count}**")
    left, right = st.columns(2)
    with left:
        build_html = st.button("Build HTML report", type="primary", key="export-report-html")
    with right:
        build_pdf = st.button("Build PDF report", key="export-report-pdf")

    if build_html or build_pdf:
        context = _context(df, profile)
        with st.spinner("Rendering the report…"):
            if build_html:
                st.session_state["report_html"] = report.build_html_report(context)
            if build_pdf:
                try:
                    st.session_state["report_pdf"] = report.build_pdf_report(context)
                    st.session_state["report_pdf_error"] = None
                except Exception as exc:  # reportlab missing or a layout failure
                    st.session_state["report_pdf"] = None
                    st.session_state["report_pdf_error"] = str(exc)
                    # Always retain a usable report; it can be printed to PDF in a browser.
                    st.session_state["report_html"] = report.build_html_report(context)
        if build_pdf and st.session_state.get("report_pdf_error"):
            st.info("HTML report ready. Use the browser's Print > Save as PDF if needed.")
        else:
            st.success("Report ready.")

    html_payload = st.session_state.get("report_html")
    pdf_payload = st.session_state.get("report_pdf")
    buttons = []
    if html_payload:
        buttons.append(("Download HTML report", html_payload.encode("utf-8"),
                        "analysis-report.html", "text/html"))
    if pdf_payload:
        buttons.append(("Download PDF report", pdf_payload, "analysis-report.pdf",
                        "application/pdf"))
    if buttons:
        components.download_row(buttons)
    if st.session_state.get("report_pdf_error"):
        st.warning(
            "The PDF could not be built in this environment: "
            f"{st.session_state['report_pdf_error']}. The HTML report works and can be printed to PDF."
        )
    if html_payload:
        with st.expander("Preview the HTML report"):
            st.components.v1.html(html_payload, height=600, scrolling=True)


def _quality(df: pd.DataFrame, profile) -> None:
    report_obj = quality.build_quality_report(df, profile)
    components.kpis(
        [
            ("Score", f"{report_obj.score}", "Weighted 0-100"),
            ("Grade", report_obj.grade, None),
            ("High severity", str(report_obj.counts.get("high", 0)), None),
            ("Medium severity", str(report_obj.counts.get("medium", 0)), None),
            ("Low severity", str(report_obj.counts.get("low", 0)), None),
        ]
    )
    components.dataframe(pd.DataFrame(
        {"Dimension": list(report_obj.scores.keys()),
         "Score": list(report_obj.scores.values())}
    ))
    components.dataframe(report_obj.issue_table, height=360, caption="Every issue found, worst first.")
    components.download_row(
        [("Download quality report (CSV)", export.df_to_csv_bytes(report_obj.issue_table),
          "data-quality-report.csv", "text/csv")]
    )


def _charts() -> None:
    gallery = st.session_state.gallery
    if not gallery:
        components.empty("No charts saved yet. Build one in the Visualization section.")
        return
    files: dict[str, bytes] = {}
    for index, item in enumerate(gallery, start=1):
        payload, extension = export.gallery_bytes(item)
        files[f"chart-{index:02d}-{export.safe_filename(item['title'], extension)}"] = payload
    st.write(f"**{len(gallery)}** chart(s) ready.")
    components.download_row(
        [("Download all charts (ZIP)", export.build_zip(files), "charts.zip", "application/zip")]
    )
    for index, item in enumerate(gallery, start=1):
        payload, extension = export.gallery_bytes(item)
        st.download_button(
            f"{index}. {item['title']} ({extension.upper()})", data=payload,
            file_name=export.safe_filename(item["title"], extension),
            mime="image/png" if extension == "png" else "text/html",
            key=f"export-chart-{index}",
        )


def _bundle(df: pd.DataFrame, profile) -> None:
    st.caption(
        "One archive with the cleaned data, the prepared table, the reports and every chart. "
        "This is what to hand in alongside the code."
    )
    if st.button("Build the full package", type="primary", key="export-bundle"):
        with st.spinner("Packing files…"):
            context = _context(df, profile)
            files: dict[str, bytes] = {
                "cleaned-data.csv": export.df_to_csv_bytes(df),
                "cleaned-data.xlsx": export.df_to_excel_bytes({"cleaned_data": df}),
                "analysis-report.html": report.build_html_report(context).encode("utf-8"),
                "data-quality-report.csv": export.df_to_csv_bytes(context.quality.issue_table),
            }
            try:
                files["analysis-report.pdf"] = report.build_pdf_report(context)
            except Exception:
                pass
            if st.session_state.get("prepared_df") is not None:
                files["prepared-data.csv"] = export.df_to_csv_bytes(st.session_state.prepared_df)
            for index, item in enumerate(st.session_state.gallery, start=1):
                payload, extension = export.gallery_bytes(item)
                files[f"charts/chart-{index:02d}-{export.safe_filename(item['title'], extension)}"] = payload
            st.session_state["bundle"] = export.build_zip(files)
        st.success("Package ready.")
    if st.session_state.get("bundle"):
        components.download_row(
            [("Download the full package (ZIP)", st.session_state["bundle"],
              "analysis-package.zip", "application/zip")]
        )


def _context(df: pd.DataFrame, profile) -> report.ReportContext:
    gallery = st.session_state.gallery
    return report.ReportContext(
        dataset_name=st.session_state.dataset_name,
        shape=(len(df), df.shape[1]),
        quality=quality.build_quality_report(df, profile),
        descriptive=statistics.descriptive_table(df),
        missing=_missing_table(df),
        correlation=statistics.correlation_matrix(df, profile.numeric_columns),
        insights=statistics.top_insights(df),
        cleaning_log=[step.to_dict() for step in st.session_state.cleaning_log],
        prep_log=[step.to_dict() for step in st.session_state.prep_log],
        figures=report.figures_from_gallery(gallery),
        interactive_figures=[(item["title"], item["figure"]) for item in gallery],
        notes=list(st.session_state.get("load_warnings", [])) +
            (["Statistics and exported datasets use the full working data; gallery charts use the active Explorer filters: " + str(st.session_state.filters)]
             if st.session_state.get("filtered_df") is not None else []),
    )


def _missing_table(df: pd.DataFrame) -> pd.DataFrame:
    from src import cleaning

    return cleaning.missing_summary(df)
