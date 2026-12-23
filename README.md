# DataLens — Automated Data Analysis & Visualization Platform

A Streamlit web app that analyses supported tabular CSV and Excel files without dataset-specific source-code changes. Upload a dataset and the app detects the column
types itself, reports data-quality problems, cleans, explores, charts, prepares a
model-ready table and exports everything.

Built for the *Stack Overflow Developer Survey 2026 — Automated Data Analysis &
Visualization Platform* project.

---

## Quick start

```bash
python -m streamlit run app.py
```

Run the command from the extracted project folder in the Python environment that ran the original DataLens. On Windows, you can also double-click `run-windows.bat`. No extra mandatory packages were added.

The app opens at <http://localhost:8501>. Upload a file from the sidebar, or open one
of the two bundled samples (*Sample · retail orders*, *Sample · employee records*) to
see the whole flow without preparing a file first.

The project dataset is included as `data/stack-overflow-survey-2026.xlsx`
(sheets: *Student Dataset*, *Data Dictionary*, *Analysis Questions*,
*Preprocessing Notes*). Pick the *Student Dataset* sheet after uploading.

---

## The seven sections

| Section | What it does |
| --- | --- |
| **Dashboard** | Dataset dimensions, inferred column types, first and last rows, descriptive statistics, automatic quality score and suggested charts. |
| **Data Explorer** | Browse the table, search every text column, filter on numeric ranges, categories, dates and text, and inspect one column in detail. Filters carry through to the analysis pages. |
| **Data Cleaning** | Missing values (mean, median, mode, constant, forward/backward fill, interpolate, drop rows, drop column), duplicate removal, placeholder-to-missing conversion, text standardisation, type conversion, IQR outlier detection and handling. Custom validity rules flag or mark invalid values as missing. Every applied step is logged and can be undone. |
| **Exploratory Data Analysis** | Descriptive statistics (mean, median, mode, standard deviation, min, max, quartiles, skew), frequency distributions, group-by aggregation, correlation matrix and ranked pairs, and a two-column relationship test. |
| **Visualization** | Histogram, bar, pie, box, scatter, line and correlation heatmap, with column selection and per-chart options. Charts can be saved to a gallery that feeds the report and the downloads. |
| **Data Preprocessing** | Missing-data handling, label encoding, one-hot encoding, StandardScaler and MinMaxScaler, configurable per column, producing a separate prepared table with a full log. |
| **Export & Download** | Cleaned data as CSV or Excel, an HTML analysis report, an optional direct PDF analysis report, the data-quality report, every saved chart, and one ZIP with all of it. |

---

## Why it works on data it has never seen

The application uses uploaded column names and inferred types, not hard-coded survey column names. The separate survey case-study script intentionally refers to the supplied workbook schema. Here is how automatic analysis works:

**Type inference (`src/profiling.py`).** pandas dtypes are not enough: an `object`
column can hold categories, free text, dates written as strings, or numbers with
currency symbols. The profiler therefore:

- converts to numbers only when at least 85% of the values are *just* a number with
  decoration (`$1,234.50`, `< 1`, `12 years`). A range such as `25-34 years old` or
  `100 to 499 employees` stays categorical, because converting it would silently
  throw the band away;
- tries dates only on short, date-shaped strings, and only after a 200-value probe
  parses cleanly;
- treats a column as categorical when it has few distinct values, as text when it has
  many, and as a potential identifier when almost every value is unique;
- spots multi-select columns (`a;b;c`) and can count each option separately.

**Charts follow the types.** `config.CHART_REQUIREMENTS` says which column kinds each
chart accepts, so the UI only offers combinations that make sense: histograms and box
plots for numeric columns, bar and pie for categorical, scatter for two numeric
columns, line for a datetime or ordered axis.

**Preprocessing respects the types.** Encoding is applied to categorical columns only,
scaling to numeric columns only. A column that does not fit is skipped with a stated
reason instead of being pushed through the wrong transform.

**Statistics pick the right test.** Two numeric columns get Pearson and Spearman
correlation with a fitted slope; one categorical and one numeric column get a one-way
ANOVA with eta squared; two categorical columns get a chi-square test with Cramér's V.

---

## Deliverables in this folder

| Deliverable | Where |
| --- | --- |
| Source code | `app.py`, `src/` |
| Dataset | `data/stack-overflow-survey-2026.xlsx` |
| Project documentation | `docs/documentation.md` |
| Survey case study (all 22 questions + graphs) | `docs/survey-analysis.html`, `docs/survey-analysis.md` |
| Cleaned survey and cleaning record | `docs/survey-cleaned.csv`, `docs/survey-cleaning-log.csv` |
| Presentation slides | `docs/presentation-outline.md` and the revised editable presentation linked there |
| Testing evidence | `docs/verification.md` |
| GitHub repository | Upload this project to the team's GitHub repository; no remote repository was created or pushed. |
| Tests and verification scripts | `tests/`, `scripts/` |

**First run:** `python -m streamlit run app.py`. The original core dependencies are listed in `requirements.txt`; ReportLab, Kaleido, and xlrd are optional. Direct PDF/PNG/legacy XLS depend on those optional packages; HTML and modern XLSX do not.

## Project structure

```
app.py                      Streamlit shell: page config, upload, navigation, error boundary
src/
  config.py                 constants, palettes, chart/type rules
  state.py                  session state: dataset, cleaning log, gallery, prepared table
  loading.py                CSV/Excel reading, encoding and delimiter recovery, header detection
  profiling.py              column type inference and dataset profile
  cleaning.py               cleaning operations + replayable step log
  statistics.py             descriptive stats, frequencies, group-by, correlation, relationships
  charts.py                 plotly builders and automatic chart suggestions
  preprocessing.py          imputation, encoding, scaling
  quality.py                automatic data-quality report and score
  report.py                 HTML and PDF report generation
  export.py                 bytes for CSV, Excel, chart images and ZIP bundles
  ui/                       one module per section (dashboard, explorer, cleaning, eda,
                            visualization, preprocessing, export) + shared components
tests/                      pytest suite (loading, profiling, cleaning, statistics,
                            charts, quality, preprocessing, exports, report, app smoke)
scripts/                    development checks: browser walkthrough, fresh-dataset run
data/                       two sample datasets + the project survey workbook
```

The UI modules only describe *what* to show; the `src/` modules hold the logic. That
split is what makes the app testable without a browser and keeps `app.py` short.

---

## Data-quality score

The score is not a black box. It is a weighted average of five measurable things:

| Dimension | Weight | Measured as |
| --- | --- | --- |
| Completeness | 35% | share of cells that are not missing |
| Uniqueness | 20% | share of rows that are not exact duplicates |
| Consistency | 15% | share of text values with stray spaces or case variants |
| Validity | 20% | share of text values that are placeholders such as `unknown` or `N/A` |
| Relevance | 10% | share of columns that hold more than one value |

Each issue found is listed separately with a severity and a suggested fix.

---

## Verified on data it was not built against

The revised app was tested on the supplied workbook and three newly generated uploads:

| Dataset | Shape | Coverage |
| --- | --- | --- |
| Warehouse CSV | 125 × 5 | Numeric, text, dates, missing values |
| Two-sheet warehouse XLSX | 125 × 5 (Shipments sheet) | Spreadsheet upload and worksheet selection |
| Categorical-only CSV | 12 × 2 | No numeric columns |
| Supplied survey XLSX | 10,080 × 24 | Survey response types, large data and multiple worksheets |

All seven sections opened without exceptions in Streamlit AppTest for each upload. HTML, ZIP and direct PDF exports were checked in the test environment; automated unit and regression tests cover the transformations and export formats. See `docs/verification.md`.

Reproduce the checks:

```bash
python -m pytest -q
python scripts/verify_revised.py --survey
python scripts/analyze_survey.py
```

---

## Notes and limitations

- Cleaning changes the working copy in the session, never the uploaded file. *Start
  over* reloads the original.
- Filters in the Data Explorer apply to the analysis pages; they do not change the
  exported data.
- Only the seven assigned chart types are offered, with a conventional solid pie chart and correlation-only heatmap. Missingness uses a summary table and bar chart.
- Charts are exported as PNG when the image engine (`kaleido`) is installed and as
  interactive HTML otherwise, so a download never fails.
- The HTML report includes saved interactive charts and can be opened offline or printed to PDF. Direct PDF export uses ReportLab when available and includes chart images when Kaleido is available; otherwise the application falls back to HTML or notes unavailable chart images.
- Legacy .xls input requires xlrd if not already available. Ordinary .xlsx and .csv input use the core libraries. Header and type inference are heuristics; inspect inferred types, especially IDs and dates.
- The app reads files up to the Streamlit upload limit (set to 200 MB in
  `.streamlit/config.toml`).
