"""Run the whole app over a dataset it was not developed against.

For each file: load it, profile it, render every section through Streamlit's
AppTest, then run the export paths. Prints one line per section and exits
non-zero if anything raised.

    python scripts/fresh_dataset_check.py data/sample-retail-orders.csv
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest  # noqa: E402

from src import export, loading, preprocessing, profiling, quality, report, statistics  # noqa: E402

PAGES = [
    "Dashboard", "Data Explorer", "Data Cleaning", "Exploratory Data Analysis",
    "Visualization", "Data Preprocessing", "Export & Download",
]


def check(path: str) -> int:
    started = time.perf_counter()
    loaded = loading.load_path(path)
    df = loaded.df
    profile = profiling.profile_dataset(df)
    print(f"\n=== {Path(path).name} ===")
    print(f"loaded in {time.perf_counter() - started:.2f}s: {df.shape[0]:,} rows x {df.shape[1]} columns")
    print(f"inferred types: {profile.kind_counts}")
    print(f"missing {profile.missing_pct:.1f}% · duplicates {profile.duplicate_rows}")
    for column in profile.columns:
        flag = " id" if column.is_identifier else ""
        print(f"   {column.name[:34]:34s} {column.kind:12s}{flag}")

    failures = 0
    for page in PAGES:
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
        app.session_state["df"] = df
        app.session_state["raw_df"] = df
        app.session_state["dataset_name"] = loaded.name
        app.session_state["nav"] = page
        try:
            app.run()
        except Exception as exc:
            print(f"   {page:28s} CRASH {type(exc).__name__}: {exc}")
            failures += 1
            continue
        if app.exception:
            print(f"   {page:28s} EXCEPTION {app.exception}")
            failures += 1
        elif app.error:
            print(f"   {page:28s} ERROR {[e.value for e in app.error]}")
            failures += 1
        else:
            print(f"   {page:28s} ok")

    # analysis + export paths
    quality_report = quality.build_quality_report(df, profile)
    context = report.ReportContext(
        dataset_name=loaded.name, shape=df.shape, quality=quality_report,
        descriptive=statistics.descriptive_table(df, profile.numeric_columns),
        correlation=statistics.correlation_matrix(df, profile.numeric_columns),
        insights=statistics.top_insights(df),
    )
    html = report.build_html_report(context)
    pdf = report.build_pdf_report(context)
    csv_bytes = export.df_to_csv_bytes(df)
    xlsx_bytes = export.df_to_excel_bytes({"cleaned": df})
    selection = preprocessing.default_selection(df)
    prepared = preprocessing.build_prepared(
        df, "Mode", [c.name for c in profile.columns if c.n_missing][:5],
        selection["label"], selection["onehot"], selection["scale"],
    )
    print(
        f"   quality {quality_report.score} ({quality_report.grade}) · "
        f"report html {len(html) // 1024}kB pdf {len(pdf) // 1024}kB · "
        f"csv {len(csv_bytes) // 1024}kB xlsx {len(xlsx_bytes) // 1024}kB · "
        f"prepared {prepared.df.shape}"
    )
    if not pdf.startswith(b"%PDF"):
        failures += 1
        print("   PDF is not a PDF")
    return failures


if __name__ == "__main__":
    total = 0
    for argument in sys.argv[1:]:
        total += check(argument)
    print(f"\n{'FAILURES: ' + str(total) if total else 'All checks passed.'}")
    sys.exit(1 if total else 0)
