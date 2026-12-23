"""Turning results into downloadable bytes.

Streamlit download buttons take bytes, so every exporter here returns bytes
and never writes to disk. Charts go out as PNG when the image engine is
available and as interactive HTML otherwise, so a chart download never fails.
"""

from __future__ import annotations

import io
import zipfile
from datetime import datetime

import pandas as pd


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """UTF-8 with a BOM so Excel opens non-ASCII text correctly."""
    return df.to_csv(index=False).encode("utf-8-sig")


def df_to_excel_bytes(sheets: dict[str, pd.DataFrame] | pd.DataFrame) -> bytes:
    """One worksheet per dataframe, trimmed to Excel's row limit."""
    if isinstance(sheets, pd.DataFrame):
        sheets = {"data": sheets}
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
        for name, frame in sheets.items():
            safe = str(name)[:31] or "sheet"
            frame.head(1_048_575).to_excel(writer, sheet_name=safe, index=False)
    return buffer.getvalue()


def figure_to_png_bytes(figure, scale: float = 2.0) -> bytes | None:
    """Rasterise a plotly figure; None when no image engine is available."""
    try:
        return figure.to_image(format="png", scale=scale)
    except Exception:
        return None


def figure_to_html(figure) -> bytes:
    return figure.to_html(include_plotlyjs=True, full_html=True).encode("utf-8")


def gallery_bytes(item: dict) -> tuple[bytes, str]:
    """Cached image bytes for a saved chart, rasterising only if needed."""
    if item.get("png"):
        return item["png"], "png"
    if item.get("html"):
        return item["html"], "html"
    payload, extension = chart_bytes(item["figure"])
    item["png" if extension == "png" else "html"] = payload
    return payload, extension


def chart_bytes(figure) -> tuple[bytes, str]:
    """PNG when possible, self-contained HTML otherwise."""
    png = figure_to_png_bytes(figure)
    if png is not None:
        return png, "png"
    return figure_to_html(figure), "html"


def build_zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in files.items():
            archive.writestr(name, payload)
    return buffer.getvalue()


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M")


def safe_filename(name: str, suffix: str) -> str:
    stem = str(name).rsplit(".", 1)[0] if "." in str(name) else str(name)
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in stem).strip("-")
    return f"{cleaned or 'dataset'}-{timestamp()}.{suffix}"
