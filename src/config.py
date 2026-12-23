"""Global constants and defaults for the analysis platform.

Everything tunable lives here so the UI modules stay free of magic numbers.
"""

from __future__ import annotations

APP_NAME = "DataLens"
APP_TAGLINE = "Automated Data Analysis & Visualization Platform"

SUPPORTED_EXTENSIONS = (".csv", ".tsv", ".txt", ".xlsx", ".xlsm", ".xls")
CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
MAX_UPLOAD_MB = 200

# Rows shown in previews. Keeps the UI fast on large files.
PREVIEW_ROWS = 10
TABLE_ROWS = 100

# --- type inference -------------------------------------------------------
NUMERIC_PARSE_THRESHOLD = 0.85   # share of values that must parse as numbers
DATETIME_PARSE_THRESHOLD = 0.80  # share of values that must parse as dates
CATEGORICAL_MAX_UNIQUE = 60      # absolute ceiling for a low-cardinality column
CATEGORICAL_UNIQUE_RATIO = 0.30  # or this share of the rows
IDENTIFIER_UNIQUE_RATIO = 0.98   # a column this unique is treated as an id
TEXT_SAMPLE_CHARS = 40

# --- cleaning -------------------------------------------------------------
IQR_FACTOR = 1.5
IQR_FACTORS = (1.5, 3.0)
MISSING_TOKENS = (
    "", "na", "n/a", "n.a.", "nan", "null", "none", "nil", "-", "--", "?",
    "#n/a", "#value!", "unknown", "not specified", "not available", "undefined",
)
DUPLICATE_KEEP = ("first", "last", False)

# --- analysis / charts ----------------------------------------------------
DEFAULT_TOP_N = 15
MAX_CATEGORY_LEVELS = 40        # above this a bar chart groups the tail
MAX_HEATMAP_COLUMNS = 20
PALETTE = (
    "#2E6F95", "#3FA796", "#E8A33D", "#C0504D", "#7B6BA8",
    "#5FA8D3", "#8FBF6A", "#D98E73", "#6C8EA4", "#B589B0",
)
SEQUENTIAL_SCALE = ["#F2F7FA", "#BBD8E8", "#7FB6D2", "#2E6F95", "#163A50"]
DIVERGING_SCALE = ["#C0504D", "#F2F2F2", "#2E6F95"]
PLOTLY_TEMPLATE = "plotly_white"
CHART_HEIGHT = 420

CHART_TYPES = (
    "Bar Chart",
    "Pie Chart",
    "Scatter Plot",
    "Correlation Heatmap",
    "Line Chart",
    "Box Plot",
    "Histogram",
)

# Which column kinds each chart can consume. Used to disable impossible
# selections before they are made instead of failing after.
CHART_REQUIREMENTS = {
    "Histogram": {"x": ("numeric", "datetime")},
    "Bar Chart": {"x": ("categorical", "boolean", "datetime", "numeric")},
    "Pie Chart": {"x": ("categorical", "boolean")},
    "Box Plot": {"y": ("numeric",), "x": ("categorical", "boolean", "numeric")},
    "Scatter Plot": {"x": ("numeric",), "y": ("numeric",)},
    "Line Chart": {"x": ("datetime", "numeric", "categorical"), "y": ("numeric",)},
    "Correlation Heatmap": {},
}

# --- preprocessing --------------------------------------------------------
ONE_HOT_MAX_CARDINALITY = 25
SCALE_METHODS = ("StandardScaler", "MinMaxScaler")
ENCODING_METHODS = ("Label Encoding", "One-Hot Encoding")

# --- quality report -------------------------------------------------------
SEVERITY_WEIGHTS = {"high": 3.0, "medium": 1.5, "low": 0.5}
QUALITY_GRADE_BANDS = ((90, "A"), (80, "B"), (70, "C"), (60, "D"), (0, "E"))
