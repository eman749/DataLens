"""Preprocessing, exports and the generated report."""

from __future__ import annotations

import pandas as pd
import pytest

from src import charts, export, preprocessing, quality, report, statistics


def test_label_encoding_uses_integer_codes(numeric_df):
    out, step, skipped = preprocessing.label_encode(numeric_df, ["kind"])
    assert out["kind"].dtype == "Int64"
    assert out["kind"].nunique() == 3
    assert step.columns == ["kind"]


def test_label_encoding_skips_numeric_columns(numeric_df):
    out, step, skipped = preprocessing.label_encode(numeric_df, ["x"])
    assert step.columns == []
    assert skipped and skipped[0][0] == "x"


def test_one_hot_expands_and_respects_the_limit(numeric_df):
    out, step, _ = preprocessing.one_hot_encode(numeric_df, ["kind"])
    assert "kind" not in out.columns
    assert sum(col.startswith("kind_") for col in out.columns) == 3

    out2, step2, skipped = preprocessing.one_hot_encode(numeric_df, ["kind"], max_cardinality=2)
    assert "kind" in out2.columns
    assert skipped


def test_standard_scaler_gives_zero_mean_unit_variance(numeric_df):
    out, _, _ = preprocessing.scale(numeric_df, ["x"], "StandardScaler")
    assert out["x"].mean() == pytest.approx(0, abs=1e-9)
    assert out["x"].std(ddof=0) == pytest.approx(1, abs=1e-9)


def test_minmax_scaler_maps_into_unit_interval(numeric_df):
    out, _, _ = preprocessing.scale(numeric_df, ["x"], "MinMaxScaler")
    assert out["x"].min() == pytest.approx(0)
    assert out["x"].max() == pytest.approx(1)


def test_scaling_skips_text_columns(messy_df):
    out, step, skipped = preprocessing.scale(messy_df, ["notes"], "StandardScaler")
    assert step.columns == []
    assert skipped[0][1] == "not numeric"


def test_build_prepared_runs_the_selected_techniques(messy_df):
    result = preprocessing.build_prepared(
        messy_df, "Mode", ["group"], ["group"], ["tags"], ["amount"], "StandardScaler"
    )
    assert result.df.shape[0] == messy_df.shape[0]
    assert result.df["amount"].mean() == pytest.approx(0, abs=1e-9)
    assert result.log_rows
    assert any(col.startswith("tags_") for col in result.df.columns)


def test_default_selection_is_type_aware(numeric_df):
    selection = preprocessing.default_selection(numeric_df)
    assert "kind" in selection["label"] + selection["onehot"]
    assert "x" in selection["scale"]


def test_csv_and_excel_exports_roundtrip(messy_df, tmp_path):
    csv_bytes = export.df_to_csv_bytes(messy_df)
    assert csv_bytes.startswith(b"\xef\xbb\xbf")  # BOM for Excel
    reread = pd.read_csv(pd.io.common.BytesIO(csv_bytes))
    assert reread.shape == messy_df.shape

    xlsx_bytes = export.df_to_excel_bytes({"cleaned": messy_df})
    path = tmp_path / "out.xlsx"
    path.write_bytes(xlsx_bytes)
    assert pd.read_excel(path).shape == messy_df.shape


def test_chart_export_prefers_png(numeric_df):
    figure = charts.histogram(numeric_df, "x")
    payload, extension = export.chart_bytes(figure)
    assert extension in ("png", "html")
    assert len(payload) > 1000


def test_html_report_contains_the_analysis(messy_df):
    context = report.ReportContext(
        dataset_name="messy.csv",
        shape=messy_df.shape,
        quality=quality.build_quality_report(messy_df),
        descriptive=statistics.descriptive_table(messy_df, ["amount"]),
        missing=pd.DataFrame({"Column": ["group"], "Missing": [1]}),
        correlation=statistics.correlation_matrix(messy_df),
        insights=["A finding"],
        cleaning_log=[{"Action": "trim"}],
    )
    html_text = report.build_html_report(context)
    assert "messy.csv" in html_text
    assert "A finding" in html_text
    assert "Quality score" in html_text


def test_pdf_report_is_a_real_pdf(messy_df):
    pytest.importorskip("reportlab")
    context = report.ReportContext(
        dataset_name="messy.csv",
        shape=messy_df.shape,
        quality=quality.build_quality_report(messy_df),
        descriptive=statistics.descriptive_table(messy_df, ["amount"]),
    )
    payload = report.build_pdf_report(context)
    assert payload.startswith(b"%PDF")
    assert len(payload) > 2000


def test_figures_from_gallery_returns_images_or_interactive_report(numeric_df, monkeypatch):
    figure = charts.histogram(numeric_df, "x")
    gallery = [{"title": "Histogram of x", "figure": figure, "note": ""}]
    monkeypatch.setattr(export, "figure_to_png_bytes", lambda *a, **kw: None)
    figures = report.figures_from_gallery(gallery)
    assert figures == []  # PNG conversion is optional
    context = report.ReportContext("test", numeric_df.shape, figures=figures,
                                   interactive_figures=[("Histogram of x", figure)])
    html = report.build_html_report(context)
    assert "Histogram of x" in html and "Plotly.newPlot" in html
    payload, extension = export.chart_bytes(figure)
    assert extension == "html" and b"Plotly.newPlot" in payload
    # Verify the actual PNG-success branch without requiring external Chromium.
    monkeypatch.setattr(export, "figure_to_png_bytes", lambda *a, **kw: b"test-png")
    assert report.figures_from_gallery(gallery) == [("Histogram of x", b"test-png")]
