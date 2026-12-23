"""End-to-end smoke test: every section renders on a real dataset.

Streamlit's AppTest runs the actual app script, so this catches widget and
session-state errors that unit tests cannot see.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from streamlit.testing.v1 import AppTest

from src import loading

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    "Dashboard",
    "Data Explorer",
    "Data Cleaning",
    "Exploratory Data Analysis",
    "Visualization",
    "Data Preprocessing",
    "Export & Download",
]


@pytest.fixture(scope="module")
def sample_frame() -> pd.DataFrame:
    return loading.load_path(str(ROOT / "data" / "sample-retail-orders.csv")).df


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_exception(sample_frame, page):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    app.session_state["df"] = sample_frame
    app.session_state["raw_df"] = sample_frame
    app.session_state["dataset_name"] = "sample-retail-orders.csv"
    app.session_state["nav"] = page
    app.run()
    assert not app.exception, f"{page} raised: {app.exception}"
    assert not app.error, f"{page} showed an error: {[e.value for e in app.error]}"


def test_welcome_screen_without_a_dataset():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    app.run()
    assert not app.exception
    assert any("DataLens" in title.value for title in app.title)
    assert any("Automated Data Analysis" in item.value for item in app.subheader)


def test_cleaning_applies_and_undoes(sample_frame):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    app.session_state["df"] = sample_frame
    app.session_state["raw_df"] = sample_frame
    app.session_state["dataset_name"] = "sample-retail-orders.csv"
    app.session_state["nav"] = "Data Cleaning"
    app.run()

    before = app.session_state["df"].isna().sum().sum()
    app.button(key="clean-missing-apply").click().run()
    assert not app.exception
    assert len(app.session_state["cleaning_log"]) == 1
    assert app.session_state["df"].isna().sum().sum() <= before

    app.button(key="clean-undo").click().run()
    assert not app.exception
    assert app.session_state["cleaning_log"] == []


def test_report_builds_from_the_export_page(sample_frame):
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    app.session_state["df"] = sample_frame
    app.session_state["raw_df"] = sample_frame
    app.session_state["dataset_name"] = "sample-retail-orders.csv"
    app.session_state["nav"] = "Export & Download"
    app.run()
    app.button(key="export-report-html").click().run()
    assert not app.exception
    html = app.session_state["report_html"]
    assert "sample-retail-orders.csv" in html
    assert "Data quality" in html


def test_visualization_menu_is_limited_to_assignment_chart_types(sample_frame):
    expected = ["Bar Chart", "Pie Chart", "Scatter Plot", "Correlation Heatmap",
                "Line Chart", "Box Plot", "Histogram"]
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    app.session_state["df"] = sample_frame
    app.session_state["raw_df"] = sample_frame
    app.session_state["dataset_name"] = "sample-retail-orders.csv"
    app.session_state["nav"] = "Visualization"
    app.run()
    assert list(app.selectbox(key="viz-type").options) == expected
    for chart_type in expected:
        app.selectbox(key="viz-type").set_value(chart_type).run()
        assert not app.exception, f"{chart_type} raised: {app.exception}"
        assert not app.error, f"{chart_type} displayed an error"
        assert app.button(key="viz-add"), f"{chart_type} did not generate a figure"
    app.radio(key="nav").set_value("Data Cleaning").run()
    assert not app.exception
    assert all(expander.label != "Missing-value map" for expander in app.expander)


def test_eda_groupby_missing_labels():
    """Missing categorical values must not break single/multi-column chart labels."""
    df = pd.DataFrame({
        "Group": ["A", None, "B", "A", None, "B"],
        "Region": [None, "East", "West", "East", None, "West"],
        "Score": [10, 90, 30, 20, 80, 40],
    })
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120)
    app.session_state["df"] = df
    app.session_state["raw_df"] = df
    app.session_state["dataset_name"] = "missing-groups.csv"
    app.session_state["nav"] = "Exploratory Data Analysis"
    app.run()
    assert not app.exception and not app.error
    app.multiselect(key="eda-groupby").set_value(["Group", "Region"]).run()
    assert not app.exception and not app.error
    pd.testing.assert_frame_equal(app.session_state["df"], df)
