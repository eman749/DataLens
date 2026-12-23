"""Statistics, charts and the quality report."""

from __future__ import annotations

import pandas as pd
import pytest

from src import charts, quality, statistics


def test_descriptive_table_has_the_required_statistics(numeric_df):
    table = statistics.descriptive_table(numeric_df, ["x", "y"])
    for column in ("Mean", "Median", "Mode", "Std", "Min", "Max"):
        assert column in table.columns
    assert table.loc[table["Column"] == "x", "Mean"].iloc[0] == pytest.approx(numeric_df["x"].mean(), rel=1e-3)


def test_frequency_table_percentages(messy_df):
    table = statistics.frequency_table(messy_df["group"])
    assert table["Percent"].sum() == pytest.approx(100, abs=0.2)
    assert table["Count"].sum() == messy_df["group"].notna().sum()


def test_multivalue_table_explodes_tokens(messy_df):
    table = statistics.multivalue_table(messy_df, "tags", ";")
    assert "a" in set(table["Value"])
    assert table["Count"].sum() > len(messy_df["tags"].dropna())


def test_groupby_and_crosstab(numeric_df):
    grouped = statistics.groupby_table(numeric_df, ["kind"], ["x"], ["mean", "count"])
    assert len(grouped) == 3
    assert "x (mean)" in grouped.columns
    numeric_df = numeric_df.assign(bucket=pd.cut(numeric_df["x"], 3).astype(str))
    table = statistics.crosstab_table(numeric_df, "kind", "bucket")
    assert table.shape == (3, 3)


def test_correlation_pairs_are_ranked(numeric_df):
    numeric_df = numeric_df.assign(z=numeric_df["x"] * 2)
    pairs = statistics.correlation_pairs(numeric_df)
    assert pairs.iloc[0]["Correlation"] == pytest.approx(1.0, abs=0.01)


def test_relationship_summary_covers_three_kind_pairs(numeric_df, messy_df):
    numeric_pair = statistics.relationship_summary(numeric_df, "x", "y")
    assert "pearson_r" in numeric_pair
    mixed_pair = statistics.relationship_summary(numeric_df, "kind", "x")
    assert "f_stat" in mixed_pair
    categorical_pair = statistics.relationship_summary(messy_df, "group", "band")
    assert "chi2" in categorical_pair


def test_every_chart_type_builds(numeric_df, messy_df):
    figures = [
        charts.histogram(numeric_df, "x"),
        charts.bar_chart(numeric_df["kind"]),
        charts.pie_chart(numeric_df["kind"]),
        charts.box_plot(numeric_df, "x", by="kind"),
        charts.scatter(numeric_df, "x", "y"),
        charts.line_chart(messy_df, "when", "amount"),
        charts.correlation_heatmap(statistics.correlation_matrix(numeric_df)),
        charts.missing_bar(messy_df),
    ]
    expected_types = ["histogram", "bar", "pie", "box", "scatter", "scatter", "heatmap", "bar"]
    for figure, expected in zip(figures, expected_types):
        assert figure is not None and figure.data
        assert figure.data[0].type == expected
    assert {trace.type for trace in figures[0].data} == {"histogram"}
    assert figures[2].data[0].hole == 0
    assert figures[4].data[0].mode == "markers"
    assert figures[5].data[0].mode == "lines+markers"
    assert figures[6].data[0].zmin == -1
    assert figures[6].data[0].zmax == 1


def test_chart_on_unusable_column_returns_a_message_not_an_error(messy_df):
    figure = charts.histogram(messy_df, "notes")
    assert len(figure.data) == 0
    assert figure.layout.annotations


def test_quality_report_flags_the_planted_problems(messy_df):
    report = quality.build_quality_report(messy_df)
    areas = {issue.area for issue in report.issues}
    assert "completeness" in areas
    assert 0 <= report.score <= 100
    assert report.grade in "ABCDE"
    assert report.issue_table.shape[0] >= 1


def test_clean_data_scores_higher_than_messy_data(messy_df, numeric_df):
    messy_score = quality.build_quality_report(messy_df).score
    clean_score = quality.build_quality_report(numeric_df).score
    assert clean_score >= messy_score


def test_top_insights_are_plain_sentences(numeric_df):
    insights = statistics.top_insights(numeric_df, limit=3)
    assert isinstance(insights, list)
    assert all(isinstance(item, str) and item for item in insights)
