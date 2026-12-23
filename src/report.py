"""Analysis report generation (HTML for the browser, PDF for submission)."""

from __future__ import annotations

import base64
import html
import io
from dataclasses import dataclass, field
from datetime import datetime

import pandas as pd

from src import config, export


@dataclass
class ReportContext:
    dataset_name: str
    shape: tuple[int, int]
    quality: object = None
    descriptive: pd.DataFrame | None = None
    missing: pd.DataFrame | None = None
    correlation: pd.DataFrame | None = None
    insights: list[str] = field(default_factory=list)
    cleaning_log: list[dict] = field(default_factory=list)
    prep_log: list[dict] = field(default_factory=list)
    figures: list[tuple[str, bytes]] = field(default_factory=list)  # (title, png)
    interactive_figures: list[tuple[str, object]] = field(default_factory=list)  # (title, Plotly figure)
    notes: list[str] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.now().strftime("%d %b %Y, %H:%M"))


def _table_html(frame: pd.DataFrame | None, max_rows: int = 40) -> str:
    if frame is None or frame.empty:
        return "<p class='muted'>No data for this section.</p>"
    subset = frame.head(max_rows)
    return subset.to_html(index=False, border=0, classes="data", na_rep="—")


def _figure_html(title: str, png: bytes) -> str:
    encoded = base64.b64encode(png).decode("ascii")
    return (
        f"<figure><img src='data:image/png;base64,{encoded}' alt='{html.escape(title)}'>"
        f"<figcaption>{html.escape(title)}</figcaption></figure>"
    )


CSS = """
:root { --ink:#1B2A33; --muted:#5C6F7B; --line:#DCE5EA; --accent:#2E6F95; --warn:#C0504D; }
* { box-sizing: border-box; }
body { font-family: -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
       color: var(--ink); margin: 0; padding: 40px 48px; line-height: 1.55; background: #fff; }
h1 { font-size: 28px; margin: 0 0 4px; }
h2 { font-size: 19px; margin: 34px 0 10px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }
h3 { font-size: 15px; margin: 20px 0 8px; }
.muted { color: var(--muted); }
.meta { color: var(--muted); font-size: 13px; margin-bottom: 18px; }
.kpis { display: flex; gap: 12px; flex-wrap: wrap; margin: 16px 0 4px; }
.kpi { border: 1px solid var(--line); border-radius: 8px; padding: 10px 14px; min-width: 120px; }
.kpi span { display: block; font-size: 12px; color: var(--muted); text-transform: uppercase;
            letter-spacing: .04em; }
.kpi strong { font-size: 20px; }
table.data { border-collapse: collapse; width: 100%; font-size: 12.5px; margin: 8px 0 4px; }
table.data th { background: #F4F8FA; text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--line); }
table.data td { padding: 5px 8px; border-bottom: 1px solid #EEF3F6; }
figure { margin: 14px 0 22px; }
figure img { width: 100%; border: 1px solid var(--line); border-radius: 8px; }
figcaption { font-size: 12.5px; color: var(--muted); margin-top: 6px; }
ul { margin: 6px 0 6px 18px; padding: 0; }
li { margin: 3px 0; }
.badge { display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px;
         background: #E8F1F6; color: var(--accent); }
footer { margin-top: 40px; font-size: 12px; color: var(--muted); border-top: 1px solid var(--line);
         padding-top: 10px; }
"""


def build_html_report(context: ReportContext) -> str:
    rows, columns = context.shape
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>",
        f"<title>{html.escape(context.dataset_name)} — analysis report</title>",
        f"<style>{CSS}</style></head><body>",
        f"<h1>Automated Data Analysis Report</h1>",
        f"<div class='meta'>{html.escape(context.dataset_name)} · generated {context.generated_at}</div>",
        "<div class='kpis'>",
        f"<div class='kpi'><span>Rows</span><strong>{rows:,}</strong></div>",
        f"<div class='kpi'><span>Columns</span><strong>{columns}</strong></div>",
    ]
    if context.quality is not None:
        parts.append(
            f"<div class='kpi'><span>Quality score</span><strong>{context.quality.score}"
            f" ({context.quality.grade})</strong></div>"
        )
    if context.correlation is not None and not context.correlation.empty:
        parts.append(
            f"<div class='kpi'><span>Numeric columns</span>"
            f"<strong>{context.correlation.shape[1]}</strong></div>"
        )
    parts.append("</div>")

    if context.insights:
        parts.append("<h2>Key findings</h2><ul>")
        parts.extend(f"<li>{html.escape(str(item))}</li>" for item in context.insights)
        parts.append("</ul>")

    if context.quality is not None:
        parts.append("<h2>Data quality</h2>")
        parts.append(
            "<p>Score <strong>{0}</strong> / 100 (grade {1}). {2} high, {3} medium and "
            "{4} low severity issues.</p>".format(
                context.quality.score, context.quality.grade,
                context.quality.counts.get("high", 0),
                context.quality.counts.get("medium", 0),
                context.quality.counts.get("low", 0),
            )
        )
        scores = context.quality.scores
        if scores:
            parts.append("<ul>")
            parts.extend(
                f"<li>{html.escape(key)}: {value}%</li>" for key, value in scores.items()
            )
            parts.append("</ul>")
        parts.append(_table_html(context.quality.issue_table, max_rows=30))

    if context.missing is not None and not context.missing.empty:
        parts.append("<h2>Missing values</h2>")
        parts.append(_table_html(context.missing, max_rows=30))

    if context.descriptive is not None and not context.descriptive.empty:
        parts.append("<h2>Descriptive statistics</h2>")
        parts.append(_table_html(context.descriptive, max_rows=40))

    if context.correlation is not None and not context.correlation.empty:
        parts.append("<h2>Correlation matrix</h2>")
        parts.append(_table_html(context.correlation.reset_index().rename(columns={"index": ""}), 30))

    if context.cleaning_log:
        parts.append("<h2>Cleaning performed</h2>")
        parts.append(_table_html(pd.DataFrame(context.cleaning_log), 40))

    if context.prep_log:
        parts.append("<h2>Preprocessing performed</h2>")
        parts.append(_table_html(pd.DataFrame(context.prep_log), 20))

    if context.interactive_figures:
        parts.append("<h2>Charts</h2>")
        for i, (title, figure) in enumerate(context.interactive_figures):
            parts.append(f"<h3>{html.escape(title)}</h3>")
            parts.append(figure.to_html(full_html=False, include_plotlyjs=(i == 0)))
    elif context.figures:
        parts.append("<h2>Charts</h2>")
        parts.extend(_figure_html(title, png) for title, png in context.figures)

    if context.notes:
        parts.append("<h2>Notes</h2><ul>")
        parts.extend(f"<li>{html.escape(str(note))}</li>" for note in context.notes)
        parts.append("</ul>")

    parts.append(
        f"<footer>{config.APP_NAME} · {config.APP_TAGLINE} · report generated automatically "
        f"from the uploaded dataset.</footer></body></html>"
    )
    return "\n".join(parts)


def build_pdf_report(context: ReportContext) -> bytes:
    """PDF via reportlab: text sections plus the same chart images."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title=f"{context.dataset_name} — analysis report",
    )
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13, alignment=TA_LEFT)
    cell = ParagraphStyle("cell", parent=body, fontSize=7.2, leading=9)
    heading = ParagraphStyle("h2x", parent=styles["Heading2"], fontSize=14, spaceBefore=14, spaceAfter=6,
                             textColor=colors.HexColor("#2E6F95"))
    title_style = ParagraphStyle(
        "t", parent=styles["Title"], fontSize=19, spaceAfter=4, alignment=TA_LEFT,
    )
    small = ParagraphStyle("small", parent=body, fontSize=8.5, textColor=colors.HexColor("#5C6F7B"))

    story = [
        Paragraph("Automated Data Analysis Report", title_style),
        Paragraph(f"{html.escape(context.dataset_name)} · generated {context.generated_at}", small),
        Spacer(1, 8),
    ]

    def add_table(frame: pd.DataFrame | None, max_rows: int = 22) -> None:
        """Render a dataframe as a PDF table that wraps text instead of overflowing."""
        if frame is None or frame.empty:
            return
        subset = frame.head(max_rows).copy()
        for column in subset.columns:
            if pd.api.types.is_float_dtype(subset[column]):
                subset[column] = subset[column].round(2)

        def wrap(value) -> Paragraph:
            return Paragraph(html.escape(str(value)), cell)

        data = [[wrap(column) for column in subset.columns]]
        data += [[wrap(value) for value in row] for row in subset.astype(str).values.tolist()]

        # Column widths follow the 90th percentile of each column's text length,
        # so one long "issue" column cannot push the table off the page.
        weights = []
        for column in subset.columns:
            lengths = [len(str(v)) for v in subset[column].astype(str).tolist()]
            lengths.append(len(str(column)))
            lengths.sort()
            typical = lengths[int(len(lengths) * 0.9)] if lengths else 6
            weights.append(max(7, min(45, typical)))
        total = sum(weights) or 1
        widths = [doc.width * weight / total for weight in weights]

        table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F4F8FA")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1B2A33")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#DCE5EA")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 6))

    summary = [
        ["Rows", f"{context.shape[0]:,}"],
        ["Columns", str(context.shape[1])],
    ]
    if context.quality is not None:
        summary.append(["Quality score", f"{context.quality.score} / 100 (grade {context.quality.grade})"])
    add_table(pd.DataFrame(summary, columns=["Measure", "Value"]))

    if context.insights:
        story.append(Paragraph("Key findings", heading))
        for item in context.insights:
            story.append(Paragraph(f"• {html.escape(str(item))}", body))

    if context.quality is not None:
        story.append(Paragraph("Data quality", heading))
        story.append(Paragraph(
            f"Score {context.quality.score}/100. Issues found: "
            f"{context.quality.counts.get('high', 0)} high, "
            f"{context.quality.counts.get('medium', 0)} medium, "
            f"{context.quality.counts.get('low', 0)} low.", body))
        issues = context.quality.issue_table.copy()
        if {"Severity", "Area"}.issubset(issues.columns):
            # One narrow column instead of two keeps the table readable on A4.
            issues = issues.assign(
                Severity=issues["Severity"] + " · " + issues["Area"]
            ).drop(columns=["Area"])
        add_table(issues, max_rows=18)

    if context.descriptive is not None and not context.descriptive.empty:
        story.append(Paragraph("Descriptive statistics", heading))
        keep = ["Column", "Count", "Missing %", "Mean", "Median", "Std", "Min", "Max"]
        table = context.descriptive
        columns = [c for c in keep if c in table.columns]
        add_table(table[columns] if columns else table, max_rows=25)

    if context.cleaning_log:
        story.append(Paragraph("Cleaning performed", heading))
        add_table(pd.DataFrame(context.cleaning_log), max_rows=20)

    if context.prep_log:
        story.append(Paragraph("Preprocessing performed", heading))
        add_table(pd.DataFrame(context.prep_log), max_rows=15)

    if context.figures:
        story.append(PageBreak())
        story.append(Paragraph("Charts", heading))
        for title, png in context.figures:
            try:
                image = Image(io.BytesIO(png))
                max_width = doc.width
                ratio = max_width / image.imageWidth
                image.drawWidth = max_width
                image.drawHeight = image.imageHeight * ratio
                story.append(Paragraph(html.escape(title), body))
                story.append(image)
                story.append(Spacer(1, 10))
            except Exception:
                story.append(Paragraph(f"(chart '{html.escape(title)}' could not be embedded)", small))

    if context.interactive_figures and len(context.figures) < len(context.interactive_figures):
        story.append(Paragraph("Some interactive charts have no PNG in this environment. Download the HTML report to view every chart.", small))
    story.append(Spacer(1, 12))
    story.append(Paragraph(
        f"{config.APP_NAME} · {config.APP_TAGLINE}. Generated automatically from the uploaded dataset.",
        small,
    ))
    doc.build(story)
    return buffer.getvalue()


def figures_from_gallery(gallery: list[dict], limit: int = 8) -> list[tuple[str, bytes]]:
    """Rasterise saved charts for embedding; silently skip failures."""
    figures: list[tuple[str, bytes]] = []
    for item in gallery[:limit]:
        # A cached None means PNG was attempted and unavailable; HTML is still retained.
        png = item["png"] if "png" in item else export.figure_to_png_bytes(item["figure"], scale=1.6)
        if png:
            figures.append((item["title"], png))
    return figures
