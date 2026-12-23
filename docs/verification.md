# Revised DataLens — verification evidence

## Environment and scope

Tests were executed in the project development environment using Python 3.12 and Streamlit AppTest. The app has not been installed or run on the student's Windows machine by this review. There were no new mandatory dependencies.

## Automated tests

Command: `python -m pytest -q`

Final result: **61 passed, 1 dependency deprecation warning** (7.78 seconds).
Includes tests for loading and profiling, missing values, duplicate and outlier handling, type conversion, EDA, interactive chart builders, preprocessing, quality reporting, CSV/XLSX/HTML/PDF/ZIP export and app smoke tests.

Additional regression checks include all-categorical summaries and reports, aggregated bars, repeated multi-select tokens, replayable validation rules, replacement uploads of the same filename and byte length, stale report invalidation and literal text search.

## Independent dataset end-to-end checks

The verification script generated the following independent data in a temporary directory at runtime. None of these uploads requires a code change in the app.

| Input | Shape | Upload/worksheet | Seven pages | HTML/PDF/ZIP build |
| --- | --- | --- | --- | --- |
| fresh-warehouse.csv | 125 × 5 | PASS | PASS | PASS |
| fresh-workbook.xlsx (Shipments; also contains Notes) | 125 × 5 | PASS | PASS | PASS |
| fresh-categorical.csv | 12 × 2 | PASS | PASS | PASS |
| stack-overflow-survey-2026.xlsx (Student Dataset) | 10,080 × 24 | PASS | PASS | PASS |

All four inputs successfully traversed Dashboard, Data Explorer, Data Cleaning, Exploratory Data Analysis, Visualization, Data Preprocessing, and Export & Download. Direct PDF creation passed here because ReportLab is available in this environment. The regression suite and application also support HTML fallback if optional image/PDF libraries are unavailable. AppTest checks generated page state and runtime exceptions; it does not verify the student's browser's visual appearance or every possible input file.

Reproduce from the project root:

```bash
python -m pytest -q
python scripts/verify_revised.py --survey
```

## Survey case study

`python scripts/analyze_survey.py` produced the 22 answers, interactive HTML report, cleaned CSV, summary JSON and cleaning log from the included workbook. 10,080 rows became 10,000 rows with 24 columns; exact duplicate rows fell from 43 to 0. Missing responses remain missing rather than being globally imputed.

## Remaining submission action

The team must push its chosen final folder to GitHub and download the revised editable slides if a standalone PPTX is required. No external repository or public deployment was created.

## Follow-up: chart scope

The chart menu was reordered to the exact seven requested types (Bar Chart, Pie Chart, Scatter Plot, Correlation Heatmap, Line Chart, Box Plot, Histogram). Removed the non-correlation missing-value heatmap and donut variant; missing-value tables, percentage bar chart and cleaning controls are retained. Histogram no longer has an additional marginal box plot. The survey report was regenerated with the same numbers and a standalone histogram. A new AppTest opens each of the seven options on the retail-order sample, verifies figure generation and checks that the cleaning page no longer offers the extra heatmap.

Follow-up result: **62 passed, 1 dependency deprecation warning** (9.03 seconds). Earlier acceptance checks and the 61-test result above describe the preceding revision.

## Follow-up: Pandas compatibility (22 December 2026)

- Fixed an EDA group-by chart rendering error when one or more grouping values are missing. Grouping retains actual null values across Pandas versions; chart labels display them as `(Missing)`. This does not change the source or cleaned dataset.
- Prevented ambiguous short numeric ranges such as `1-10` from being inferred as dates in newer Pandas versions.
- Added an AppTest regression covering missing values in single- and multi-column group-by charts and verifying that the working dataset remains unchanged.
- Full automated suite: **63 passed with Pandas 3.1.2** (one upstream Excel deprecation warning), and **63 passed with Pandas 2.2.3**. The actual 10,000-row cleaned survey also rendered EDA successfully in AppTest, including Age/Country grouping.
- No new mandatory dependencies; Windows execution still needs to be confirmed by the team. The original 62-test presentation/documentation evidence records the preceding revision.
