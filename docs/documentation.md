# DataLens — Project documentation
## Stack Overflow Developer Survey 2026: Automated Data Analysis & Visualization Platform

### 1. Scope and objective

DataLens is the original modular Streamlit application, revised to satisfy the assignment's dynamic data-analysis workflow. It reads tabular CSV and Excel files, profiles and cleans them, supports exploratory statistics and interactive charts, applies user-selected preprocessing, and exports results. The reusable app is independent of the survey schema. The separate survey case study reproduces the answers to the workbook's 22 analysis questions.

### 2. Running the application

Extract the full project to a new folder. Open a terminal in the folder containing `app.py` and run:

```bash
python -m streamlit run app.py
```

On Windows, `run-windows.bat` runs the same command. Use the environment that already ran the original app; no additional mandatory packages were added. The core technologies are Python, Pandas, NumPy, SciPy, Plotly, Streamlit, openpyxl and XlsxWriter. ReportLab (direct PDF), Kaleido (PNG) and xlrd (legacy XLS) are optional. If they are missing, use HTML reports/visualizations and modern XLSX files. Existing core packages must be present.

### 3. User workflow and requirements traceability

| Assignment requirement | Implementation |
|---|---|
| CSV and Excel upload | Sidebar uploader, worksheet selection, delimiter/encoding/header recovery; dimensions, types and load warnings |
| Dataset overview | Dashboard: dimensions, data types, first/last five rows, numeric/categorical columns, descriptive statistics and quality score |
| Data cleaning | Missing-value detection and configurable imputation/drop/fill; exact duplicate removal; conversion; IQR detection and optional treatment; trim/case/placeholder cleaning; custom validity rules; undo and replay |
| EDA | Descriptive statistics, mean/median/mode/standard deviation/min/max, frequency counts, multi-select analysis, group-by and aggregation, Pearson/Spearman correlations; relationships between two selected columns |
| Interactive visualization | Bar Chart, Pie Chart, Scatter Plot, Correlation Heatmap, Line Chart, Box Plot, Histogram only; plain pie chart, correlation-only heatmap, selectable columns and saved chart gallery; missingness uses a table and bar chart |
| Preprocessing | Missing-data strategies, label and one-hot encoding, StandardScaler and MinMaxScaler, separate prepared data and operation log |
| Seven dynamic sections | Dashboard, Data Explorer, Data Cleaning, Exploratory Data Analysis, Visualization, Data Preprocessing, Export & Download |
| Exports | Cleaned CSV/XLSX, prepared data, analysis HTML report, quality CSV, saved interactive HTML charts, optional PDF and PNG, ZIP bundle |
| Independent dataset test | New warehouse CSV, two-sheet XLSX and categorical-only CSV plus supplied survey workbook; see verification.md |
| Bonus features | Automatic data-quality report; configurable filters; modular design; heuristic type inference; guarded error handling; optional direct PDF report |

### 4. Architecture

```
Uploaded file -> loading.py -> profiling.py -> state.py (original + working copy)
                                          -> quality.py
Working copy -> cleaning.py -> statistics.py / charts.py
                           -> preprocessing.py (separate prepared copy)
                           -> report.py + export.py
app.py + src/ui/ -> user controls, pages and feedback
```

Session state stores the uploaded file identity (content digest and worksheet), original data, working data, filters, cleaning log, chart gallery and prepared data. When relevant state changes, old report/download bytes are invalidated. Cleaning steps apply to the working copy; filters affect exploration without destroying rows. Preprocessing produces another table, preserving the cleaned data. The UI and reusable data operations are kept in separate modules.

### 5. Statistical approach

- Numerical summaries are computed on nonmissing usable values. All-categorical uploads show an informative empty view for numerical-only sections.
- Frequency counts distinguish individual categories and multi-select options. Multi-select counts count a given option at most once per response; an option's percentage uses valid responses for that question, so totals may exceed 100%.
- Group-by plots render aggregated values rather than counting the already aggregated records.
- Pearson and Spearman quantify linear and rank association; category–numeric pairs use one-way ANOVA and eta squared; category–category pairs use chi-square and Cramér's V. Complete pairs are used; sparse groups and low expected counts make inference less reliable. These associations are not causal.
- IQR identifies potential outliers below Q1−1.5×IQR or above Q3+1.5×IQR. Valid but unusual values should not automatically be deleted.
- Label encoding maps observed categories to integers; one-hot encoding produces indicator columns. Standard scaling centers and scales numeric values; min-max scaling maps nonconstant numeric values to 0–1. The app uses Pandas/NumPy operations; this is not a trained machine-learning pipeline.

### 6. Survey case study

Source: the workbook included in `data/stack-overflow-survey-2026.xlsx` with the sheets Student Dataset, Data Dictionary, Analysis Questions and Preprocessing Notes. The supplied workbook is the source of these findings; its provenance as an official survey has not been independently verified.

| Measure | Original | Cleaned |
|---|---:|---:|
| Rows | 10,080 | 10,000 |
| Columns | 24 | 24 |
| Exact duplicate rows | 43 | 0 |
| Missing cells | 103,176 | 102,708 |

Remove 43 exact duplicates, 30 explicitly marked copies with a matching base ID, and 7 remaining repeated respondent IDs (keep the most complete response; original order breaks ties). Normalize text, mark clear placeholders and invalid values as missing, and convert numeric fields. The declared plausibility bounds are case-study assumptions, not universal rules: age 13–100 when numeric, work experience 0–70, coding years 0–80, annual converted compensation 1–10,000,000 USD. Preserve substantive choices (including opt-outs) and structural/nonresponse missingness. Missing answers are not invented and outliers are not deleted by default.

| Finding | Result |
|---|---|
| Most common age band | 25–34 years; 2,952 (30.77% of valid age responses) |
| Most common reported programming language | JavaScript; 2,702 (62.14% of valid responses to that multi-select question) |
| Leading AI trust response | Trust when output can easily be verified; 2,039 (47.68% of valid trust responses) |
| Annual converted compensation | Median $79,610; mean $100,208.05 (4,082 valid responses) |

These are descriptive sample statistics. The respondents answering each question differ; percentages across different questions are not directly comparable. Compensation is based on available answers, not the income of all respondents. The 22 question answers, supporting tables and interactive visuals are in `survey-analysis.html`; `survey-analysis.md` is the readable text version. Cleaned data and an operation audit trail are included. Reproduce with `python scripts/analyze_survey.py`.

### 7. Quality report and limits

The generic quality report combines completeness (35%), uniqueness (20%), consistency (15%), validity (20%) and relevance (10%) using heuristics; inspect the issue list and configure domain-specific rules before interpreting scores as correctness. In a survey, missing cells can be legitimate nonresponses. Header/type inference can be wrong; manually verify ambiguous values. Legacy XLS, direct PDF and static chart images are conditional on optional existing dependencies. Modern XLSX, CSV, interactive HTML report and HTML visuals are the normal path. The app is intended for ordinary tabular files, not arbitrary corrupted files or giant datasets; the configured upload limit is 200 MB.

### 8. Verification and delivery

See `verification.md` for executed checks and `presentation-outline.md` for the presentation. The source code, supplied workbook, revised local web application, documentation, separate survey analysis, cleaned data, tests and presentation are supplied. The team must push the project into its own GitHub repository; no GitHub remote has been created or modified here.
